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

"""Tests for authentication startup behavior."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from ansys.hps.mcp.auth import API_KEY_ENV_VAR, HPSCredentials
from ansys.hps.mcp.server import PyHPSMCP
import ansys.hps.mcp.tools.connect as connect_tools
from ansys.hps.mcp.tools.connect import connect_to_hps, connect_to_hps_lite, stop_hps_lite


@pytest.fixture()
def mock_ctx():
    return SimpleNamespace(fastmcp=SimpleNamespace(_lifespan_result=SimpleNamespace(client=None)))


def test_generated_session_code_does_not_embed_api_key(monkeypatch):
    """Pass API-key access to the child process through its environment only."""
    api_key = "test-api-key"
    session = MagicMock()
    create_session = MagicMock(return_value=session)
    monkeypatch.setattr("ansys.hps.mcp.server.HPSPythonSession", create_session)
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


def test_connect_to_hps_reuses_saved_credentials(mock_ctx, monkeypatch):
    url = "https://hps.example/hps"
    client = SimpleNamespace(url=url, username="test-user")
    credentials = HPSCredentials(url=url)
    resolve = MagicMock(return_value=credentials)
    build = MagicMock(return_value=(client, None))
    login = MagicMock()
    monkeypatch.setattr(connect_tools, "load_tokens", MagicMock(return_value={"hps_url": url}))
    monkeypatch.setattr(connect_tools, "resolve_credentials", resolve)
    monkeypatch.setattr(connect_tools, "_try_build_client", build)
    monkeypatch.setattr(connect_tools, "login", login)

    result = connect_to_hps(mock_ctx, f"{url}/")

    assert result == f"Connected to {url} as test-user (using saved credentials)."
    assert mock_ctx.fastmcp._lifespan_result.client is client
    resolve.assert_called_once_with(url=url, client_id="rep-cli", token_storage="keyring")
    build.assert_called_once_with(credentials, True)
    login.assert_not_called()


def test_connect_to_hps_reauthenticates_after_saved_credentials_fail(mock_ctx, monkeypatch):
    url = "https://hps.example/hps"
    client = SimpleNamespace(url=url, username="test-user")
    credentials = HPSCredentials(url=url)
    load_tokens = MagicMock(side_effect=[{"hps_url": url}, {"access_token": "access"}])
    resolve = MagicMock(return_value=credentials)
    build = MagicMock(side_effect=[(None, "Saved token expired"), (client, None)])
    login = MagicMock()
    monkeypatch.setattr(connect_tools, "load_tokens", load_tokens)
    monkeypatch.setattr(connect_tools, "resolve_credentials", resolve)
    monkeypatch.setattr(connect_tools, "_try_build_client", build)
    monkeypatch.setattr(connect_tools, "login", login)

    result = connect_to_hps(mock_ctx, url)

    assert result == f"Connected to {url} as test-user."
    assert mock_ctx.fastmcp._lifespan_result.client is client
    assert build.call_count == 2
    login.assert_called_once()


def test_connect_to_hps_logs_in_when_no_saved_token_exists(mock_ctx, monkeypatch):
    url = "https://hps.example/hps"
    client = SimpleNamespace(url=url, username="test-user")
    credentials = HPSCredentials(url=url)
    load_tokens = MagicMock(side_effect=[{}, {"access_token": "access"}])
    login = MagicMock()
    resolve = MagicMock(return_value=credentials)
    build = MagicMock(return_value=(client, None))
    monkeypatch.setattr(connect_tools, "load_tokens", load_tokens)
    monkeypatch.setattr(connect_tools, "login", login)
    monkeypatch.setattr(connect_tools, "resolve_credentials", resolve)
    monkeypatch.setattr(connect_tools, "_try_build_client", build)

    result = connect_to_hps(mock_ctx, url, insecure=True)

    assert result == f"Connected to {url} as test-user."
    assert mock_ctx.fastmcp._lifespan_result.client is client
    login.assert_called_once_with(
        url,
        storage="keyring",
        open_browser=True,
        client_id="rep-cli",
        verify_ssl=False,
    )
    build.assert_called_once_with(credentials, False)


def test_connect_to_hps_explains_tls_login_failure(mock_ctx, monkeypatch):
    import requests

    url = "https://hps.example/hps"
    monkeypatch.setattr(connect_tools, "load_tokens", MagicMock(return_value={}))
    monkeypatch.setattr(
        connect_tools,
        "login",
        MagicMock(side_effect=requests.exceptions.SSLError("untrusted certificate")),
    )

    result = connect_to_hps(mock_ctx, url)

    assert "presented a certificate that could not be verified" in result
    assert "insecure=True" in result


@pytest.mark.parametrize("saved_login", [True, False])
def test_runtime_connect_updates_python_client(mock_ctx, monkeypatch, saved_login):
    """Both saved-token and fresh-login connections update the Python client."""
    url = "https://new-hps.example/hps"
    credentials = HPSCredentials(url=url)
    connected = SimpleNamespace(url=url, username="user")
    session = MagicMock()
    mock_ctx.fastmcp._lifespan_result.python_session = session
    namespace = {"client": SimpleNamespace(url="https://old-hps.example/hps")}
    create_client = MagicMock(return_value=connected)

    def execute(code, timeout):
        exec(code, namespace)
        return {"success": True}

    session.execute.side_effect = execute
    monkeypatch.setattr("ansys.hps.client.Client", create_client)
    monkeypatch.setattr(
        connect_tools,
        "load_tokens",
        MagicMock(side_effect=[{"hps_url": url}] if saved_login else [{}, {"hps_url": url}]),
    )
    monkeypatch.setattr(connect_tools, "resolve_credentials", MagicMock(return_value=credentials))
    monkeypatch.setattr(
        connect_tools, "_try_build_client", MagicMock(return_value=(connected, None))
    )
    monkeypatch.setattr(connect_tools, "login", MagicMock())

    result = connect_to_hps(mock_ctx, url, insecure=True)

    assert result.startswith(f"Connected to {url}")
    assert namespace["client"] is connected
    assert create_client.call_args.kwargs["url"] == url
    assert create_client.call_args.kwargs["verify"] is False


def test_python_client_construction_failure_clears_old_connection(monkeypatch):
    from ansys.hps.mcp.auth import build_client_code

    namespace = {"client": object()}
    monkeypatch.setattr(
        "ansys.hps.client.Client", MagicMock(side_effect=RuntimeError("Connection failed"))
    )

    with pytest.raises(RuntimeError, match="Connection failed"):
        exec(build_client_code(HPSCredentials(url="https://hps.example/hps")), namespace)

    assert namespace["client"] is None


def test_python_sync_failure_is_not_reported_as_success(mock_ctx):
    session = MagicMock()
    session.execute.return_value = {"success": False, "error": "Connection failed"}
    mock_ctx.fastmcp._lifespan_result.python_session = session

    with pytest.raises(RuntimeError, match="Connection failed"):
        connect_tools._sync_python_client(mock_ctx, HPSCredentials(url="https://hps.example/hps"))


def test_python_sync_transfers_api_key_without_embedding_it(mock_ctx, monkeypatch):
    import os

    monkeypatch.setenv(API_KEY_ENV_VAR, "")
    client_factory = MagicMock()
    monkeypatch.setattr("ansys.hps.client.Client", client_factory)
    session = MagicMock()
    mock_ctx.fastmcp._lifespan_result.python_session = session
    namespace = {}

    def execute(code, timeout):
        assert "test-api-key" not in code
        exec(code, namespace)
        return {"success": True}

    session.execute.side_effect = execute
    connect_tools._sync_python_client(
        mock_ctx, HPSCredentials(url="http://localhost", api_key="test-api-key"), verify=True
    )

    assert client_factory.call_args.kwargs["api_key"] == "test-api-key"
    assert os.environ[API_KEY_ENV_VAR] == "test-api-key"
