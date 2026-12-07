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

"""Tests for the PyHPS MCP command-line entry point."""

import json
import logging
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from ansys.hps.mcp import __main__


def _args(**overrides):
    """Create command-line arguments for configuration helpers."""
    args = {
        "url": "https://hps.example",
        "username": "test-user",
        "password": "test-password",
        "mode": "production",
        "transport": "stdio",
        "http_host": "127.0.0.1",
        "http_port": 8080,
        "client": "vscode",
    }
    args.update(overrides)
    return SimpleNamespace(**args)


def test_builds_production_and_http_server_configurations():
    """Client configurations contain the expected commands and endpoints."""
    stdio = __main__._build_stdio_server(_args())
    http = __main__._build_http_server(_args(transport="http", http_host="0.0.0.0", http_port=9000))

    assert stdio["command"] == "uvx"
    assert stdio["args"] == [
        "--from",
        "git+https://github.com/ansys/pyhps-mcp",
        "ansys-hps-mcp",
    ]
    assert http == {"url": "http://0.0.0.0:9000/mcp"}


def test_dumps_opencode_http_config(capsys):
    """OpenCode receives its remote-server configuration schema."""
    __main__._dump_config(_args(client="opencode", transport="http"))

    assert json.loads(capsys.readouterr().out) == {
        "mcp": {"pyhps": {"type": "remote", "url": "http://127.0.0.1:8080/mcp"}}
    }


def test_main_forwards_help_to_shared_cli():
    """The shared CLI owns help for server startup options."""
    mock_app = MagicMock()
    original_app = __main__.app
    original_argv = sys.argv
    __main__.app = mock_app
    sys.argv = ["ansys-hps-mcp", "--help"]
    try:
        result = __main__.main()
    finally:
        __main__.app = original_app
        sys.argv = original_argv

    assert result == 0
    mock_app.run_cli.assert_called_once_with(["--help"])


def test_builds_development_and_opencode_stdio_config(capsys):
    """Development configurations use uv and OpenCode receives a local command."""
    args = _args(mode="dev", client="opencode")

    stdio = __main__._build_stdio_server(args)
    __main__._dump_config(args)

    config = json.loads(capsys.readouterr().out)
    assert stdio["command"] == "uv"
    assert stdio["args"][:2] == ["run", "--directory"]
    assert config["mcp"]["pyhps"]["type"] == "local"
    assert config["mcp"]["pyhps"]["command"][:2] == ["uv", "run"]


def test_main_starts_http_server_with_command_line_options():
    """CLI options configure and start the requested network transport."""
    mock_app = MagicMock()
    mock_setup_logging = MagicMock()
    original_app = __main__.app
    original_setup_logging = __main__.setup_logging
    original_argv = sys.argv
    __main__.app = mock_app
    __main__.setup_logging = mock_setup_logging
    sys.argv = [
        "ansys-hps-mcp",
        "run",
        "--transport",
        "http",
        "--http-host",
        "0.0.0.0",
        "--http-port",
        "9000",
        "--url",
        "https://hps.example",
        "--username",
        "test-user",
        "--password",
        "test-password",
    ]
    try:
        result = __main__.main()
    finally:
        __main__.app = original_app
        __main__.setup_logging = original_setup_logging
        sys.argv = original_argv

    assert result == 0
    mock_app.run_cli.assert_called_once_with(
        [
            "--transport",
            "http",
            "--http-host",
            "0.0.0.0",
            "--http-port",
            "9000",
            "--url",
            "https://hps.example",
            "--username",
            "test-user",
            "--password",
            "test-password",
        ]
    )


def test_main_defaults_to_stdio_transport():
    """CLI options without a subcommand start the stdio transport."""
    mock_app = MagicMock()
    original_app = __main__.app
    original_setup_logging = __main__.setup_logging
    original_argv = sys.argv
    __main__.app = mock_app
    __main__.setup_logging = MagicMock()
    sys.argv = ["ansys-hps-mcp", "--url", "https://hps.example"]
    try:
        result = __main__.main()
    finally:
        __main__.app = original_app
        __main__.setup_logging = original_setup_logging
        sys.argv = original_argv

    assert result == 0
    mock_app.run_cli.assert_called_once_with(["--url", "https://hps.example"])


def test_main_outputs_config_without_starting_server():
    """The config command delegates to the configuration formatter only."""
    mock_dump_config = MagicMock()
    original_dump_config = __main__._dump_config
    original_argv = sys.argv
    __main__._dump_config = mock_dump_config
    sys.argv = ["ansys-hps-mcp", "config", "--client", "vscode", "--mode", "production"]
    try:
        result = __main__.main()
    finally:
        __main__._dump_config = original_dump_config
        sys.argv = original_argv

    assert result == 0
    assert mock_dump_config.call_args.args[0].mode == "production"


def test_main_debug_mode_adds_ansys_log_filter():
    """Debug mode suppresses third-party debug messages on root handlers."""
    mock_app = MagicMock()
    mock_handler = MagicMock()
    mock_root_logger = MagicMock(handlers=[mock_handler])
    original_app = __main__.app
    original_setup_logging = __main__.setup_logging
    original_get_logger = logging.getLogger
    original_argv = sys.argv
    __main__.app = mock_app
    __main__.setup_logging = MagicMock()
    logging.getLogger = lambda: mock_root_logger
    sys.argv = ["ansys-hps-mcp", "run", "--debug"]
    try:
        result = __main__.main()
    finally:
        __main__.app = original_app
        __main__.setup_logging = original_setup_logging
        logging.getLogger = original_get_logger
        sys.argv = original_argv

    debug_filter = mock_handler.addFilter.call_args.args[0]
    assert result == 0
    assert debug_filter.filter(logging.LogRecord("ansys.hps", logging.DEBUG, "", 0, "", (), None))
    assert not debug_filter.filter(logging.LogRecord("httpx", logging.DEBUG, "", 0, "", (), None))
    assert debug_filter.filter(logging.LogRecord("httpx", logging.INFO, "", 0, "", (), None))


@pytest.mark.parametrize("hide_tools", [False, True])
def test_hide_tools_option_controls_startup_visibility(monkeypatch, hide_tools):
    """All tools are visible by default; --hide-tools exposes only core tools."""
    import argparse

    from ansys.hps.mcp.server import PyHPSMCP

    server = PyHPSMCP(name="visibility-test")
    parser = argparse.ArgumentParser()
    server._add_cli_arguments(parser)
    args = parser.parse_args(["--hide-tools"] if hide_tools else [])
    monkeypatch.setattr("ansys.hps.mcp.server.resolve_credentials", MagicMock())
    monkeypatch.setattr(server, "enable", MagicMock())

    server._configure_from_cli(args)

    if hide_tools:
        server.enable.assert_called_once_with(tags={"core"}, only=True, components={"tool"})
    else:
        server.enable.assert_not_called()
