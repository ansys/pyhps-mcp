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

"""Tests for authentication startup behavior."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from ansys.hps.mcp.auth import API_KEY_ENV_VAR, HPSCredentials
from ansys.hps.mcp.server import PyHPSMCP
import ansys.hps.mcp.tools.connect as connect_tools
from ansys.hps.mcp.tools.connect import connect_to_hps_lite, stop_hps_lite


def test_generated_session_code_does_not_embed_api_key(monkeypatch):
    """Pass API-key access to the child process through its environment only."""
    api_key = "test-api-key"
    session = MagicMock()
    create_session = MagicMock(return_value=session)
    monkeypatch.setattr("ansys.hps.mcp.server.PersistentPythonSession", create_session)
    server = PyHPSMCP(name="connect-test")
    server.credentials = HPSCredentials(
        url="http://hps.example/hps",
        api_key=api_key,
        token_storage="memory",
    )

    server.create_context()

    startup_code = create_session.call_args.kwargs["startup_code"]
    assert API_KEY_ENV_VAR in startup_code
    assert api_key not in startup_code


@pytest.mark.skipif(
    not connect_tools._HPS_LITE_CONNECT_AVAILABLE,
    reason="requires PyHPS HPS-Lite connect support",
)
def test_connect_to_hps_lite_uses_pyhps_helper_and_memory_credentials(monkeypatch):
    """Use PyHPS's HPS-Lite helper without exposing the API key."""
    executable = r"C:\Tools\hps-lite.exe"
    url = "http://127.0.0.1:53920"
    api_key = "hps-lite-secret"
    hps_lite = MagicMock()
    hps_lite.run.return_value = SimpleNamespace(url=url, api_key=api_key, pid=123)
    create_hps_lite = MagicMock(return_value=hps_lite)
    create_client = MagicMock(return_value=SimpleNamespace(url=url))
    context = SimpleNamespace(
        fastmcp=SimpleNamespace(_lifespan_result=SimpleNamespace(client=None))
    )
    monkeypatch.setattr("ansys.hps.mcp.tools.connect.HpsLite", create_hps_lite)
    monkeypatch.setattr("ansys.hps.mcp.tools.connect.create_hps_client", create_client)

    result = connect_to_hps_lite(context, executable)

    assert result == f"Connected to HPS-Lite at {url}."
    assert context.fastmcp._lifespan_result.client.url == url
    create_hps_lite.assert_called_once_with(executable=executable, timeout=60)
    hps_lite.run.assert_called_once_with()
    credentials = create_client.call_args.args[0]
    assert credentials == HPSCredentials(url=url, api_key=api_key, token_storage="memory")



@pytest.mark.skipif(
    not connect_tools._HPS_LITE_STOP_AVAILABLE,
    reason="requires PyHPS HPS-Lite stop support",
)
def test_stop_hps_lite_stops_instance_and_clears_client(monkeypatch):
    """Delegate stopping to PyHPS and clear the now-stale HPS client."""
    executable = r"C:\Tools\hps-lite.exe"
    stop_instance = MagicMock()
    context = SimpleNamespace(
        fastmcp=SimpleNamespace(_lifespan_result=SimpleNamespace(client=object()))
    )
    monkeypatch.setattr("ansys.hps.mcp.tools.connect.stop_hps_lite_instance", stop_instance)

    result = stop_hps_lite(context, executable)

    assert result == "Stopped HPS-Lite and disconnected the MCP client."
    stop_instance.assert_called_once_with(executable=executable, timeout=30)
    assert context.fastmcp._lifespan_result.client is None


@pytest.mark.skipif(
    not connect_tools._HPS_LITE_STOP_AVAILABLE,
    reason="requires PyHPS HPS-Lite stop support",
)
def test_stop_hps_lite_failure_preserves_client(monkeypatch):
    """Keep the active client if PyHPS cannot stop HPS-Lite."""
    client = object()
    context = SimpleNamespace(
        fastmcp=SimpleNamespace(_lifespan_result=SimpleNamespace(client=client))
    )
    monkeypatch.setattr(
        "ansys.hps.mcp.tools.connect.stop_hps_lite_instance",
        MagicMock(side_effect=RuntimeError("stop failed")),
    )

    result = stop_hps_lite(context, r"C:\Tools\hps-lite.exe")

    assert result == "Could not stop HPS-Lite. Check the executable path and startup logs."
    assert context.fastmcp._lifespan_result.client is client


def test_hps_lite_tools_report_when_pyhps_does_not_support_them(monkeypatch):
    context = SimpleNamespace(
        fastmcp=SimpleNamespace(_lifespan_result=SimpleNamespace(client=None))
    )
    monkeypatch.setattr(connect_tools, "HpsLite", None)
    monkeypatch.setattr(connect_tools, "stop_hps_lite_instance", None)

    assert connect_to_hps_lite(context, "hps-lite") == connect_tools._HPS_LITE_UNAVAILABLE_MESSAGE
    assert stop_hps_lite(context, "hps-lite") == connect_tools._HPS_LITE_UNAVAILABLE_MESSAGE
