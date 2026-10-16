# Copyright (C) 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
#
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Download HPS files using the authenticated data-transfer client."""

import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import tempfile

from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client.jms import ProjectApi
import anyio
from fastmcp.server import Context

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import get_client

logger = get_logger(__name__)


def _validate_filename(filename: str) -> str:
    """Require a single safe filename on Windows and Unix hosts."""
    if (
        not filename
        or filename in {".", ".."}
        or PureWindowsPath(filename).is_absolute()
        or PurePosixPath(filename).is_absolute()
        or any(character in filename for character in '/\\:*?"<>|')
        or any(ord(character) < 32 for character in filename)
        or filename.endswith((".", " "))
        or filename.split(".")[0].upper()
        in {
            "CON",
            "PRN",
            "AUX",
            "NUL",
            *(f"COM{number}" for number in range(1, 10)),
            *(f"LPT{number}" for number in range(1, 10)),
        }
    ):
        raise ValueError(
            "Provide a single filename without directories, wildcards, or unsafe characters."
        )
    return filename


@app.tool(tags={"files"})
async def download_hps_file(
    ctx: Context,
    project_id: str,
    file_id: str,
    target_directory: str,
    filename: str | None = None,
    overwrite: bool = False,
) -> dict:
    """Download one HPS file to the machine running the MCP server.

    Parameters
    ----------
    ctx : Context
        MCP context for authentication and optional progress notifications.
    project_id : str
        Project containing the file record.
    file_id : str
        File record ID, including a task output-file ID when downloading results.
    target_directory : str
        Destination directory on the MCP server machine; created if necessary.
    filename : str, optional
        Safe single filename override. Defaults to the file's evaluation path.
        Supply an override if that path contains directories or wildcards.
    overwrite : bool
        Replace an existing destination only when explicitly requested.

    Returns
    -------
    dict
        Success, file ID, local path, and downloaded size, or an error message.

    """
    client = get_client(ctx)
    if client is None:
        return {
            "success": False,
            "error": "HPS client not connected. Check configuration and credentials.",
        }

    def transfer() -> dict:
        project_api = ProjectApi(client, project_id)
        records = project_api.get_files(id=file_id, content=False)
        if len(records) != 1 or records[0].id != file_id:
            raise ValueError(f"File {file_id!r} was not found uniquely in project {project_id!r}.")
        resource = records[0]
        if not resource.hash or not resource.storage_id:
            raise ValueError("The file record has no downloadable stored content.")
        local_name = _validate_filename(
            filename if filename is not None else resource.evaluation_path
        )
        if not target_directory.strip():
            raise ValueError("A destination directory is required.")
        directory = Path(target_directory).expanduser().resolve()
        directory.mkdir(parents=True, exist_ok=True)
        destination = directory / local_name
        if not overwrite and (destination.exists() or destination.is_symlink()):
            raise FileExistsError(f"Destination already exists: {destination}")
        total = resource.size if isinstance(resource.size, int) and resource.size >= 0 else None
        previous = -1
        progress_available = True

        def report_progress(downloaded: int) -> None:
            nonlocal previous, progress_available
            if not progress_available or downloaded <= previous:
                return
            previous = downloaded
            try:
                anyio.from_thread.run(ctx.report_progress, downloaded, total)
            except Exception:
                progress_available = False
                logger.warning(
                    "Download progress notifications are unavailable; continuing transfer."
                )

        report_progress(0)
        with tempfile.TemporaryDirectory(prefix=".hps-download-", dir=directory) as staging:
            downloaded_path = project_api.download_file(
                resource,
                target_path=staging,
                file_name=local_name,
                progress_handler=report_progress if total is not None else None,
            )
            expected = Path(staging) / local_name
            if not downloaded_path or Path(downloaded_path).resolve() != expected.resolve():
                raise RuntimeError("HPS did not return the expected downloaded file.")
            if not expected.is_file() or expected.is_symlink():
                raise RuntimeError("The downloaded file is missing or invalid.")
            size = expected.stat().st_size
            if total is not None and size != total:
                raise RuntimeError(f"Downloaded size {size} does not match expected size {total}.")
            if overwrite:
                expected.replace(destination)
            else:
                os.link(expected, destination)
            report_progress(size)
        return {"success": True, "file_id": file_id, "path": str(destination), "size": size}

    try:
        return await anyio.to_thread.run_sync(transfer)
    except Exception as error:
        return {"success": False, "file_id": file_id, "error": str(error)}
