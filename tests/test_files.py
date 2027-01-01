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

"""Tests for file downloads and MCP progress notifications."""

from pathlib import Path
import threading
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

import ansys.hps.mcp.tools.files as files_tools
from ansys.hps.mcp.tools.files import download_hps_file, download_hps_files


@pytest.fixture()
def download_setup(monkeypatch):
    resource = SimpleNamespace(
        id="file-1", evaluation_path="result.txt", hash="hash", storage_id="stored", size=4
    )
    api = MagicMock()
    api.get_files.return_value = [resource]
    ctx = MagicMock()
    ctx.report_progress = AsyncMock()
    monkeypatch.setattr("ansys.hps.mcp.tools.files.ProjectApi", lambda client, project_id: api)

    def download(file, target_path, file_name, progress_handler):
        from pathlib import Path

        assert threading.current_thread() is not threading.main_thread()
        path = Path(target_path) / file_name
        path.write_bytes(b"data")
        if progress_handler:
            for downloaded in (0, 2, 4):
                progress_handler(downloaded)
        return str(path)

    api.download_file.side_effect = download
    return ctx, api, resource


async def test_download_and_progress(download_setup, tmp_path):
    ctx, api, resource = download_setup
    result = await download_hps_file(ctx, "project-1", resource.id, str(tmp_path))
    assert result["success"] is True
    assert (tmp_path / "result.txt").read_bytes() == b"data"
    assert result["size"] == 4
    assert [call.args for call in ctx.report_progress.await_args_list] == [(0, 4), (2, 4), (4, 4)]
    assert not list(tmp_path.glob(".hps-download-*"))
    api.get_files.assert_called_once_with(id="file-1", content=False)


@pytest.mark.parametrize(
    "filename", ["../bad", "..\\bad", "/bad", "C:\\bad", "*.txt", "bad:stream", "CON", ""]
)
async def test_unsafe_filename(download_setup, tmp_path, filename):
    ctx, api, resource = download_setup
    result = await download_hps_file(
        ctx, "project-1", resource.id, str(tmp_path), filename=filename
    )
    assert result["success"] is False
    api.download_file.assert_not_called()


async def test_existing_file_and_explicit_overwrite(download_setup, tmp_path):
    ctx, api, resource = download_setup
    path = tmp_path / "result.txt"
    path.write_bytes(b"original")
    result = await download_hps_file(ctx, "project-1", resource.id, str(tmp_path))
    assert result["success"] is False
    assert path.read_bytes() == b"original"
    api.download_file.assert_not_called()
    result = await download_hps_file(ctx, "project-1", resource.id, str(tmp_path), overwrite=True)
    assert result["success"] is True
    assert path.read_bytes() == b"data"


@pytest.mark.parametrize("failure", [None, RuntimeError("transfer failed")])
async def test_failed_transfer_preserves_destination(download_setup, tmp_path, failure):
    ctx, api, resource = download_setup
    path = tmp_path / "result.txt"
    path.write_bytes(b"original")
    if failure is None:
        api.download_file.side_effect = None
        api.download_file.return_value = None
    else:
        api.download_file.side_effect = failure
    result = await download_hps_file(ctx, "project-1", resource.id, str(tmp_path), overwrite=True)
    assert result["success"] is False
    assert path.read_bytes() == b"original"
    assert not list(tmp_path.glob(".hps-download-*"))


async def test_unknown_size(download_setup, tmp_path):
    ctx, api, resource = download_setup
    resource.size = None
    result = await download_hps_file(
        ctx, "project-1", resource.id, str(tmp_path), filename="renamed.txt"
    )
    assert result["success"] is True
    assert [call.args for call in ctx.report_progress.await_args_list] == [(0, None), (4, None)]
    assert api.download_file.call_args.kwargs["progress_handler"] is None


async def test_unavailable_progress_does_not_fail_download(download_setup, tmp_path):
    ctx, api, resource = download_setup
    ctx.report_progress.side_effect = RuntimeError("notifications unavailable")
    result = await download_hps_file(ctx, "project-1", resource.id, str(tmp_path))
    assert result["success"] is True
    assert (tmp_path / "result.txt").read_bytes() == b"data"


async def test_missing_file(download_setup, tmp_path):
    ctx, api, resource = download_setup
    api.get_files.return_value = []
    result = await download_hps_file(ctx, "project-1", resource.id, str(tmp_path))
    assert result["success"] is False
    api.download_file.assert_not_called()


async def test_missing_content(download_setup, tmp_path):
    ctx, api, resource = download_setup
    resource.hash = None
    result = await download_hps_file(ctx, "project-1", resource.id, str(tmp_path))
    assert result["success"] is False
    api.download_file.assert_not_called()


async def test_disconnected(download_setup, tmp_path):
    ctx, api, resource = download_setup
    ctx.fastmcp._lifespan_result.client = None
    result = await download_hps_file(ctx, "project-1", resource.id, str(tmp_path))
    assert result["success"] is False
    api.get_files.assert_not_called()


async def test_size_mismatch(download_setup, tmp_path):
    ctx, api, resource = download_setup
    resource.size = 5
    result = await download_hps_file(ctx, "project-1", resource.id, str(tmp_path))
    assert result["success"] is False
    assert not (tmp_path / "result.txt").exists()


async def test_registered_in_files_group():
    from fastmcp.server.providers.aggregate import AggregateProvider

    from ansys.hps.mcp import app

    tools = await AggregateProvider.list_tools(app)
    tool = next(tool for tool in tools if tool.name == "download_hps_file")
    assert tool.tags == {"files"}


@pytest.mark.parametrize("request_progress", [False, True])
async def test_download_over_mcp(download_setup, tmp_path, request_progress):
    from fastmcp import Client, FastMCP

    ctx, api, resource = download_setup
    server = FastMCP("download-test")
    server.tool(download_hps_file)
    updates = []

    async def progress_handler(progress, total, message):
        updates.append((progress, total))

    async with Client(server) as mcp_client:
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr("ansys.hps.mcp.tools.files.get_client", lambda context: object())
            result = await mcp_client.call_tool(
                "download_hps_file",
                {
                    "project_id": "project-1",
                    "file_id": resource.id,
                    "target_directory": str(tmp_path),
                },
                progress_handler=progress_handler if request_progress else None,
            )
    assert result.data["success"] is True
    assert (tmp_path / "result.txt").read_bytes() == b"data"
    assert updates == ([(0, 4), (2, 4), (4, 4)] if request_progress else [])


async def test_destination_created_during_transfer(download_setup, tmp_path):
    ctx, api, resource = download_setup
    original = api.download_file.side_effect

    def racing_download(*args, **kwargs):
        result = original(*args, **kwargs)
        (tmp_path / "result.txt").write_bytes(b"other writer")
        return result

    api.download_file.side_effect = racing_download
    result = await download_hps_file(ctx, "project-1", resource.id, str(tmp_path))
    assert result["success"] is False
    assert (tmp_path / "result.txt").read_bytes() == b"other writer"


@pytest.mark.skipif(
    not files_tools._BATCH_DOWNLOAD_SUPPORTED,
    reason="requires PyHPS ProjectApi.download_files support",
)
async def test_download_multiple_files_and_progress(download_setup, tmp_path):
    ctx, api, first = download_setup
    second = SimpleNamespace(
        id="file-2",
        evaluation_path="nested/second.txt",
        hash="hash-2",
        storage_id="stored-2",
        size=3,
    )
    api.get_files.return_value = [first, second]

    def download(files, target_path, progress_handler):
        paths = {}
        for resource, content in ((first, b"data"), (second, b"two")):
            path = Path(target_path) / resource.evaluation_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            paths[resource.id] = str(path)
        for downloaded in (0, 4, 7):
            progress_handler(downloaded)
        return paths

    api.download_files.side_effect = download
    result = await download_hps_files(ctx, "project-1", [first.id, second.id], str(tmp_path))

    assert result["success"] is True
    assert [entry["file_id"] for entry in result["files"]] == [first.id, second.id]
    assert (tmp_path / "result.txt").read_bytes() == b"data"
    assert (tmp_path / "nested" / "second.txt").read_bytes() == b"two"
    assert [call.args for call in ctx.report_progress.await_args_list] == [
        (0, 7),
        (4, 7),
        (7, 7),
    ]
    api.download_files.assert_called_once()


@pytest.mark.skipif(
    not files_tools._BATCH_DOWNLOAD_SUPPORTED,
    reason="requires PyHPS ProjectApi.download_files support",
)
async def test_download_multiple_files_rejects_unsafe_path(download_setup, tmp_path):
    ctx, api, resource = download_setup
    resource.evaluation_path = "../outside.txt"

    result = await download_hps_files(ctx, "project-1", [resource.id], str(tmp_path))

    assert result["success"] is False
    api.download_files.assert_not_called()
    assert not (tmp_path.parent / "outside.txt").exists()


async def test_batch_download_reports_unsupported_pyhps_client(
    download_setup, tmp_path, monkeypatch
):
    ctx, api, resource = download_setup
    monkeypatch.setattr(files_tools, "_BATCH_DOWNLOAD_SUPPORTED", False)

    result = await download_hps_files(ctx, "project-1", [resource.id], str(tmp_path))

    assert result == {
        "success": False,
        "error": files_tools._BATCH_DOWNLOAD_UNAVAILABLE_MESSAGE,
    }
    api.get_files.assert_not_called()


async def test_batch_download_publishes_files_when_supported(download_setup, tmp_path, monkeypatch):
    ctx, api, resource = download_setup
    monkeypatch.setattr(files_tools, "_BATCH_DOWNLOAD_SUPPORTED", True)

    def download_files(resources, target_path, progress_handler):
        path = Path(target_path) / resource.evaluation_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"data")
        progress_handler(4)
        return {resource.id: str(path)}

    api.download_files.side_effect = download_files

    result = await download_hps_files(ctx, "project-1", [resource.id], str(tmp_path))

    assert result["success"] is True
    assert result["skipped_file_ids"] == []
    assert result["files"][0]["file_id"] == resource.id
    assert (tmp_path / resource.evaluation_path).read_bytes() == b"data"


async def test_batch_download_rejects_duplicate_file_ids(download_setup, tmp_path, monkeypatch):
    ctx, api, resource = download_setup
    monkeypatch.setattr(files_tools, "_BATCH_DOWNLOAD_SUPPORTED", True)

    result = await download_hps_files(ctx, "project-1", [resource.id, resource.id], str(tmp_path))

    assert result == {"success": False, "error": "File IDs must be unique."}
    api.get_files.assert_not_called()
