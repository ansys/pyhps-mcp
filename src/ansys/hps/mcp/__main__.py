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

"""Entry point for running PyHPS-MCP."""

import argparse
import json
import sys

from ansys.common.mcp.logging_config import get_logger, setup_logging

from ansys.hps.mcp import app
from ansys.hps.mcp.auth import login

# Import tools package to register all @app.tool() decorators with the server.
import ansys.hps.mcp.tools  # noqa: F401

# Hybrid visibility: only core-tagged tools are visible by default.
# LLMs must call search_tools to discover and enable additional tools.
app.enable(tags={"core"}, only=True, components={"tool"})

logger = get_logger(__name__)


def _build_stdio_server(args) -> dict:
    """Build the STDIO server entry (command plus arguments) for the given mode."""
    if args.mode == "production":
        return {
            "command": "uvx",
            "args": [
                "--from",
                "git+https://github.com/ansys/pyhps-mcp",
                "ansys-hps-mcp",
            ],
        }
    else:
        import pathlib

        here = pathlib.Path(__file__).resolve()
        project_dir = next(p for p in here.parents if (p / "pyproject.toml").exists())
        return {
            "command": "uv",
            "args": ["run", "--directory", str(project_dir), "ansys-hps-mcp"],
        }


def _build_http_server(args) -> dict:
    """Build the HTTP server entry for the given host and port."""
    return {"url": f"http://{args.http_host}:{args.http_port}/mcp"}


def _dump_config(args):
    """Print an example MCP client config snippet.

    Supports ``lmstudio``, ``vscode``, and ``opencode`` configuration formats.

    - With ``--mode dev`` (default): uses ``uv run --directory <project>``.
    - With ``--mode production``: uses ``uvx ansys-hps-mcp``.
    """
    client = args.client
    is_stdio = args.transport == "stdio"
    server = _build_stdio_server(args) if is_stdio else _build_http_server(args)

    if client == "opencode":
        if is_stdio:
            command = [server["command"], *server["args"]]
            entry = {"type": "local", "command": command}
        else:
            entry = {"type": "remote", "url": server["url"]}
        config = {"mcp": {"pyhps": entry}}
    else:
        # lmstudio and vscode both use the mcpServers schema
        config = {"mcpServers": {"pyhps": server}}

    print(json.dumps(config, indent=2))


def _parse_config_args(argv):
    """Parse options used to generate an MCP client configuration."""
    parser = argparse.ArgumentParser(description="Print an example MCP client config")
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    parser.add_argument("--http-host", default="127.0.0.1")
    parser.add_argument("--http-port", type=int, default=8080)
    parser.add_argument(
        "--mode",
        choices=["dev", "production"],
        default="production",
        help="production: uvx from GitHub (default). dev: uv run from local checkout.",
    )
    parser.add_argument(
        "--client",
        choices=["lmstudio", "vscode", "opencode"],
        default="lmstudio",
        help="Target MCP client format (default: lmstudio).",
    )
    return parser.parse_args(argv)


def _parse_login_args(argv):
    """Parse options for the standalone HPS login command."""
    parser = argparse.ArgumentParser(description="Authenticate with HPS using OIDC")
    parser.add_argument("--url", required=True, help="HPS server URL")
    parser.add_argument(
        "--storage",
        choices=["keyring", "disk", "memory"],
        default="keyring",
        help="pyhps token storage backend (default: keyring)",
    )
    parser.add_argument("--keyring-service", help="pyhps keyring service name")
    parser.add_argument("--no-browser", action="store_true", help="Print the login URL")
    parser.add_argument("--issuer", help="OIDC issuer URL")
    parser.add_argument("--client-id", default="rep-cli", help="OIDC client ID")
    parser.add_argument("--insecure", action="store_true", help="Disable TLS verification")
    return parser.parse_args(argv)


def _setup_run_logging(debug: bool):
    """Configure logging, filtering third-party debug noise when requested."""
    setup_logging(level="DEBUG" if debug else "INFO")
    if not debug:
        return

    import logging

    class _AnsysOnlyDebugFilter(logging.Filter):
        def filter(self, record: logging.LogRecord) -> bool:
            if record.levelno <= logging.DEBUG:
                return record.name.startswith("ansys")
            return True

    for handler in logging.getLogger().handlers:
        handler.addFilter(_AnsysOnlyDebugFilter())


def main():
    """Run PyHPS-MCP."""
    argv = sys.argv[1:]
    if argv and argv[0] == "config":
        args = _parse_config_args(argv[1:])
        _dump_config(args)
        return 0

    if argv and argv[0] == "login":
        args = _parse_login_args(argv[1:])
        login(
            args.url,
            storage=args.storage,
            keyring_service=args.keyring_service,
            open_browser=not args.no_browser,
            issuer=args.issuer,
            client_id=args.client_id,
            verify_ssl=not args.insecure,
        )
        logger.info("HPS OIDC login succeeded and token was saved using %s storage.", args.storage)
        return 0

    if argv and argv[0] == "run":
        argv = argv[1:]

    debug = "--debug" in argv
    _setup_run_logging(debug)
    app.run_cli(argv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
