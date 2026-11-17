# Copyright (C) 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: Apache-2.0

"""Tests for authentication startup behavior."""

from unittest.mock import MagicMock

from ansys.hps.mcp.auth import API_KEY_ENV_VAR, HPSCredentials
from ansys.hps.mcp.server import PyHPSMCP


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
