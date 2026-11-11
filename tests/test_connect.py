# Copyright (C) 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: Apache-2.0

"""Tests for conversational HPS connection fallback behavior."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import requests

from ansys.hps.mcp.auth import API_KEY_ENV_VAR, HPSCredentials
from ansys.hps.mcp.server import PyHPSMCP
from ansys.hps.mcp.tools.connect import connect_to_hps


def _oidc_discovery_error():
    return requests.exceptions.JSONDecodeError("Expecting value", "<html>", 0)


def _patch_oidc_discovery_failure(monkeypatch):
    monkeypatch.setattr("ansys.hps.mcp.tools.connect.load_tokens", lambda **kwargs: None)
    monkeypatch.setattr("ansys.hps.mcp.auth.load_tokens", lambda **kwargs: None)
    monkeypatch.setattr(
        "ansys.hps.mcp.tools.connect.login",
        MagicMock(side_effect=_oidc_discovery_error()),
    )


def test_connect_to_hps_retries_with_environment_api_key(monkeypatch):
    """Use a server environment key after OIDC discovery returns non-JSON."""
    url = "http://hps.example/hps"
    api_key = "test-api-key"
    client = SimpleNamespace(url=url)
    create_client = MagicMock(return_value=client)
    context = SimpleNamespace(
        fastmcp=SimpleNamespace(_lifespan_result=SimpleNamespace(client=None))
    )
    monkeypatch.setenv(API_KEY_ENV_VAR, api_key)
    _patch_oidc_discovery_failure(monkeypatch)
    monkeypatch.setattr("ansys.hps.mcp.tools.connect.create_hps_client", create_client)

    result = connect_to_hps(context, url)

    assert result == f"Connected to {url} using API-key authentication from the server environment."
    assert context.fastmcp._lifespan_result.client is client
    credentials = create_client.call_args.args[0]
    assert credentials == HPSCredentials(url=url, api_key=api_key, token_storage="memory")
    assert api_key not in result


def test_connect_to_hps_uses_http_header_api_key(monkeypatch):
    """Use a request header for HTTP API-key auth without putting it in tool input."""
    url = "http://hps.example/hps"
    api_key = "test-api-key"
    client = SimpleNamespace(url=url)
    create_client = MagicMock(return_value=client)
    login = MagicMock()
    context = SimpleNamespace(
        fastmcp=SimpleNamespace(_lifespan_result=SimpleNamespace(client=None))
    )
    monkeypatch.setattr(
        "ansys.hps.mcp.tools.connect.get_http_request",
        lambda: SimpleNamespace(headers={"x-hps-api-key": api_key}),
    )
    monkeypatch.setattr("ansys.hps.mcp.tools.connect.login", login)
    monkeypatch.setattr("ansys.hps.mcp.tools.connect.create_hps_client", create_client)

    result = connect_to_hps(context, url)

    credentials = create_client.call_args.args[0]
    assert credentials == HPSCredentials(url=url, api_key=api_key, token_storage="memory")
    assert context.fastmcp._lifespan_result.client is client
    assert "HTTP request header" in result
    assert api_key not in result
    login.assert_not_called()


def test_connect_to_hps_suggests_environment_api_key_when_oidc_discovery_fails(monkeypatch):
    """Explain how to configure API-key auth without requesting a secret in chat."""
    url = "http://hps.example/hps"
    context = SimpleNamespace(
        fastmcp=SimpleNamespace(_lifespan_result=SimpleNamespace(client=None))
    )
    monkeypatch.delenv(API_KEY_ENV_VAR, raising=False)
    _patch_oidc_discovery_failure(monkeypatch)

    result = connect_to_hps(context, url)

    assert "did not return JSON" in result
    assert API_KEY_ENV_VAR in result
    assert "Do not send the API key in chat" in result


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
