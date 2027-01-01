# Copyright (C) 2026 - 2027, 2027 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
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

"""HPS file downloads using the authenticated data-transfer client."""

from collections.abc import Callable
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import shutil
import tempfile

from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client.jms import ProjectApi
import anyio
from fastmcp.server import Context

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import get_client

logger = get_logger(__name__)
_BATCH_DOWNLOAD_SUPPORTED = callable(getattr(ProjectApi, "download_files", None))
_BATCH_DOWNLOAD_UNAVAILABLE_MESSAGE = (
    "Multi-file downloads require a PyHPS client build with ProjectApi.download_files support."
)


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


def _validate_relative_path(relative_path: str) -> Path:
    """Require a safe relative evaluation path with no traversal segments."""
    if (
        not relative_path
        or PureWindowsPath(relative_path).is_absolute()
        or PureWindowsPath(relative_path).drive
        or PurePosixPath(relative_path).is_absolute()
        or "\\" in relative_path
    ):
        raise ValueError("File evaluation paths must be relative POSIX paths.")

    parts = relative_path.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise ValueError("File evaluation paths must not contain empty or traversal segments.")
    return Path(*(_validate_filename(part) for part in parts))


def _progress_reporter(ctx: Context, total: int | None) -> Callable[[int], None]:
    """Create a best-effort MCP progress callback for a transfer thread."""
    previous = -1
    available = True

    def report(downloaded: int) -> None:
        nonlocal previous, available
        if not available or downloaded <= previous:
            return
        previous = downloaded
        try:
            anyio.from_thread.run(ctx.report_progress, downloaded, total)
        except Exception:
            available = False
            logger.warning("Download progress notifications are unavailable; continuing transfer.")

    return report


def _download_and_publish(
    project_api: ProjectApi,
    resources: list,
    relative_paths: dict[str, Path],
    directory: Path,
    overwrite: bool,
    progress_handler: Callable[[int], None],
    total: int | None,
    *,
    batch: bool,
) -> list[dict]:
    """Stage, verify, and publish one or more downloads safely."""
    with (
        tempfile.TemporaryDirectory(prefix=".hps-download-", dir=directory) as staging,
        tempfile.TemporaryDirectory(prefix=".hps-backup-", dir=directory) as backup_directory,
    ):
        if batch:
            staged_paths = project_api.download_files(
                resources, target_path=staging, progress_handler=progress_handler
            )
        else:
            resource = resources[0]
            staged_path = project_api.download_file(
                resource,
                target_path=staging,
                file_name=relative_paths[resource.id].name,
                progress_handler=progress_handler if total is not None else None,
            )
            staged_paths = {resource.id: staged_path} if staged_path else {}

        if set(staged_paths) != {resource.id for resource in resources}:
            raise RuntimeError("HPS did not return all requested downloaded files.")

        verified = []
        for resource in resources:
            staged_path = Path(staged_paths[resource.id])
            expected_path = Path(staging) / relative_paths[resource.id]
            if staged_path.resolve() != expected_path.resolve():
                raise RuntimeError(f"HPS returned an unexpected path for file {resource.id}.")
            if not staged_path.is_file() or staged_path.is_symlink():
                raise RuntimeError(f"Downloaded file {resource.id} is missing or invalid.")
            size = staged_path.stat().st_size
            if isinstance(resource.size, int) and size != resource.size:
                raise RuntimeError(
                    f"Downloaded size {size} for file {resource.id} "
                    f"does not match expected size {resource.size}."
                )
            verified.append((resource, staged_path, directory / relative_paths[resource.id], size))

        backups = {}
        if overwrite:
            for index, (_, _, destination, _) in enumerate(verified):
                if destination.is_file():
                    backup_path = Path(backup_directory) / str(index)
                    backup_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(destination, backup_path)
                    backups[destination] = backup_path
        published = []
        try:
            for _, staged_path, destination, _ in verified:
                destination.parent.mkdir(parents=True, exist_ok=True)
                if overwrite:
                    staged_path.replace(destination)
                else:
                    os.link(staged_path, destination)
                published.append(destination)
        except Exception:
            for destination in published:
                restored_backup = backups.get(destination)
                if restored_backup is not None:
                    restored_backup.replace(destination)
                else:
                    destination.unlink(missing_ok=True)
            raise

    progress_handler(sum(entry[3] for entry in verified))
    return [
        {"file_id": resource.id, "path": str(destination), "size": size}
        for resource, _, destination, size in verified
    ]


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
        File record ID, including the ID for a task output file when downloading results.
    target_directory : str
        Destination directory on the MCP server machine. This directory is created if necessary.
    filename : str, default: None
        Safe single filename override. When ``None``, the file's evaluation path is used.
        Supply an override if that path contains directories or wildcards.
    overwrite : bool, default: False
        Whether to replace an existing destination only when explicitly requested.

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
        report_progress = _progress_reporter(ctx, total)
        report_progress(0)
        result = _download_and_publish(
            project_api,
            [resource],
            {resource.id: Path(local_name)},
            directory,
            overwrite,
            report_progress,
            total,
            batch=False,
        )[0]
        return {"success": True, **result}

    try:
        return await anyio.to_thread.run_sync(transfer)
    except Exception as error:
        return {"success": False, "file_id": file_id, "error": str(error)}


@app.tool(tags={"files"})
async def download_hps_files(
    ctx: Context,
    project_id: str,
    file_ids: list[str],
    target_directory: str,
    overwrite: bool = False,
) -> dict:
    """Download multiple HPS files to the machine running the MCP server.

    Files retain their relative evaluation paths beneath the destination directory.
    Direct-access files and files without stored content are skipped. Existing files
    are left untouched unless ``overwrite`` is enabled.

    Parameters
    ----------
    ctx : Context
        MCP context for authentication and optional progress notifications.
    project_id : str
        Project containing the file records.
    file_ids : list of str
        IDs of the files to download.
    target_directory : str
        Destination directory on the MCP server machine.
    overwrite : bool
        Replace existing destination files when true.

    Returns
    -------
    dict
        A result containing downloaded file IDs, paths, and sizes, plus IDs of
        skipped files, or an error when the batch cannot be completed.

    """
    client = get_client(ctx)
    if client is None:
        return {
            "success": False,
            "error": "HPS client not connected. Check configuration and credentials.",
        }
    if not _BATCH_DOWNLOAD_SUPPORTED:
        return {"success": False, "error": _BATCH_DOWNLOAD_UNAVAILABLE_MESSAGE}
    if not file_ids:
        return {"success": False, "error": "Provide at least one file ID."}
    if len(set(file_ids)) != len(file_ids):
        return {"success": False, "error": "File IDs must be unique."}
    if not target_directory.strip():
        return {"success": False, "error": "A destination directory is required."}

    def transfer() -> dict:
        project_api = ProjectApi(client, project_id)
        records = project_api.get_files(id=file_ids, content=False)
        files_by_id = {resource.id: resource for resource in records}
        missing_ids = [file_id for file_id in file_ids if file_id not in files_by_id]
        if missing_ids:
            raise ValueError(
                f"File IDs were not found uniquely in project {project_id!r}: "
                f"{', '.join(missing_ids)}"
            )

        directory = Path(target_directory).expanduser().resolve()
        directory.mkdir(parents=True, exist_ok=True)
        resources = [files_by_id[file_id] for file_id in file_ids]
        eligible = []
        skipped = []
        relative_paths = {}
        destinations = set()
        for resource in resources:
            if (
                not getattr(resource, "hash", None)
                or not getattr(resource, "storage_id", None)
                or getattr(resource, "access_mode", "transfer") == "direct_access"
            ):
                skipped.append(resource.id)
                continue

            relative_path = _validate_relative_path(resource.evaluation_path)
            destination = directory / relative_path
            resolved_destination = destination.resolve()
            if not resolved_destination.is_relative_to(directory):
                raise ValueError("File evaluation path escapes the destination directory.")
            normalized_destination = os.path.normcase(str(destination))
            if normalized_destination in destinations:
                raise ValueError("Multiple files resolve to the same destination path.")
            destinations.add(normalized_destination)
            if destination.is_symlink():
                raise ValueError(f"Destination must not be a symbolic link: {destination}")
            if destination.exists() and not destination.is_file():
                raise ValueError(f"Destination is not a regular file: {destination}")
            if not overwrite and (destination.exists() or destination.is_symlink()):
                raise FileExistsError(f"Destination already exists: {destination}")
            relative_paths[resource.id] = relative_path
            eligible.append(resource)

        total = (
            sum(resource.size for resource in eligible)
            if all(isinstance(resource.size, int) and resource.size >= 0 for resource in eligible)
            else None
        )
        report_progress = _progress_reporter(ctx, total)
        report_progress(0)
        downloaded = _download_and_publish(
            project_api,
            eligible,
            relative_paths,
            directory,
            overwrite,
            report_progress,
            total,
            batch=True,
        )
        return {
            "success": True,
            "files": downloaded,
            "skipped_file_ids": skipped,
        }

    try:
        return await anyio.to_thread.run_sync(transfer)
    except Exception as error:
        return {"success": False, "error": str(error)}
