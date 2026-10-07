# Copyright (C) 2026 - 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: Apache-2.0

"""Round-trip file download against a running HPS deployment."""

import os
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from ansys.hps.client import Client
from ansys.hps.client.jms import File, JmsApi, Project, ProjectApi
import pytest

from ansys.hps.mcp.tools.files import download_hps_file

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not os.getenv("HPS_TEST_URL"), reason="requires a running HPS service"),
]


async def test_file_download_round_trip(tmp_path):
    client = Client(
        url=os.environ["HPS_TEST_URL"],
        username=os.environ["HPS_TEST_USERNAME"],
        password=os.environ["HPS_TEST_PASSWORD"],
    )
    jms = JmsApi(client)
    project = jms.create_project(Project(name=f"mcp-download-test-{uuid4()}", active=False))

    async def ignore_progress(progress, total=None):
        pass

    ctx = SimpleNamespace(
        fastmcp=SimpleNamespace(_lifespan_result=SimpleNamespace(client=client)),
        report_progress=ignore_progress,
    )
    try:
        source = tmp_path / "source.txt"
        source.write_bytes(b"HPS MCP download round-trip\n")
        resource = ProjectApi(client, project.id).create_files(
            [File(name="input", evaluation_path="input.txt", src=str(source), type="text/plain")]
        )[0]
        result = await download_hps_file(ctx, project.id, resource.id, str(tmp_path / "downloads"))
        assert result["success"] is True, result
        assert Path(result["path"]).read_bytes() == source.read_bytes()
    finally:
        jms.delete_project(project)
