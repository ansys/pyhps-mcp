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

"""Round-trip file download against a running HPS deployment."""

import os
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from ansys.hps.client import Client
from ansys.hps.client.jms import File, JmsApi, Project, ProjectApi
import pytest

import ansys.hps.mcp.tools.files as files_tools
from ansys.hps.mcp.tools.files import download_hps_file, download_hps_files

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


@pytest.mark.skipif(
    not files_tools._BATCH_DOWNLOAD_SUPPORTED,
    reason="requires PyHPS ProjectApi.download_files support",
)
async def test_multiple_file_download_round_trip(tmp_path):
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
        sources = [tmp_path / "first.txt", tmp_path / "second.txt"]
        contents = [b"first batch file\n", b"second batch file\n"]
        for source, content in zip(sources, contents, strict=True):
            source.write_bytes(content)
        resources = ProjectApi(client, project.id).create_files(
            [
                File(
                    name=f"input-{index}",
                    evaluation_path=f"nested/input-{index}.txt",
                    src=str(source),
                    type="text/plain",
                )
                for index, source in enumerate(sources)
            ]
        )

        destination = tmp_path / "downloads"
        result = await download_hps_files(
            ctx, project.id, [resource.id for resource in resources], str(destination)
        )

        assert result["success"] is True, result
        for resource, content in zip(resources, contents, strict=True):
            assert (destination / resource.evaluation_path).read_bytes() == content
    finally:
        jms.delete_project(project)
