# Copyright (C) 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: MIT
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""Entry point for running the PyHPS MCP server."""

import argparse
import json
import sys

from ansys.common.mcp.logging_config import get_logger, setup_logging

from ansys.hps.mcp import app
from ansys.hps.mcp.auth import login, resolve_credentials

# Import tools package to register all @app.tool() decorators with the server.
import ansys.hps.mcp.tools  # noqa: F401

# Hybrid visibility: only core-tagged tools are visible by default.
# LLMs must call search_tools to discover and enable additional tools.
app.enable(tags={"core"}, only=True, components={"tool"})

logger = get_logger(__name__)


def _build_stdio_server(args) -> dict:
    """Build the stdio server entry (command + args) for the given mode."""
    cred_args = []

    if args.mode == "production":
        return {"command": "uvx", "args": ["pyhps-mcp", *cred_args]}
    else:
        import pathlib

        here = pathlib.Path(__file__).resolve()
        project_dir = next(p for p in here.parents if (p / "pyproject.toml").exists())
        return {
            "command": "uv",
            "args": ["run", "--directory", str(project_dir), "pyhps-mcp", *cred_args],
        }


def _build_http_server(args) -> dict:
    """Build the HTTP/SSE server entry for the given transport."""
    path = "/sse" if args.transport == "sse" else "/mcp"
    return {"url": f"http://{args.host}:{args.port}{path}"}


def _dump_config(args):
    """Print an example MCP client config snippet.

    Supports lmstudio, vscode, and opencode config formats.
    With ``--mode dev`` (default): uses ``uv run --directory <project>``.
    With ``--mode production``: uses ``uvx pyhps-mcp``.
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


def _run_with_reload(debounce_ms: int):
    """Run the server in a subprocess and restart it on any .py source change.

    Uses ``watchfiles`` (already a transitive dependency) to watch the
    package source tree.  On any change the subprocess is terminated and
    a fresh one is started.
    """
    import pathlib
    import subprocess  # nosec B404 - needed for supervised child-process restart in dev reload.

    import watchfiles

    src_dir = pathlib.Path(__file__).resolve().parent
    argv = [sys.executable, "-u"] + [
        a
        for a in sys.argv
        if a not in ("--reload", f"--reload-debounce={debounce_ms}")
        and not a.startswith("--reload-debounce")
    ]
    logger.info("Auto-reload enabled — watching %s (debounce %dms)", src_dir, debounce_ms)

    proc = subprocess.Popen(argv, stdout=sys.stdout, stderr=sys.stderr)  # nosec B603
    try:
        for changes in watchfiles.watch(
            src_dir,
            watch_filter=watchfiles.PythonFilter(),
            debounce=debounce_ms,
        ):
            changed_files = sorted(path for _, path in changes)
            logger.info("Reloading after changes in: %s", ", ".join(changed_files))
            proc.terminate()
            proc.wait()
            proc = subprocess.Popen(argv, stdout=sys.stdout, stderr=sys.stderr)  # nosec B603
    finally:
        proc.terminate()
        proc.wait()


def main():
    """Run the PyHPS MCP MCP server."""
    # Shared args inherited by all subcommands
    global_parser = argparse.ArgumentParser(add_help=False)
    global_parser.add_argument(
        "--transport",
        choices=["stdio", "http", "sse", "streamable-http"],
        default="stdio",
        help="Transport protocol (default: stdio)",
    )
    global_parser.add_argument(
        "--host", default="127.0.0.1", help="Host to bind to (HTTP transports only)"
    )
    global_parser.add_argument(
        "--port", type=int, default=8000, help="Port to bind to (HTTP transports only)"
    )
    global_parser.add_argument("--url", help="HPS server URL")
    global_parser.add_argument("--username", help="HPS username (legacy password flow)")
    global_parser.add_argument("--password", help="HPS password (legacy password flow)")
    global_parser.add_argument("--access-token", help="HPS OIDC access token")
    global_parser.add_argument("--refresh-token", help="HPS OIDC refresh token")
    global_parser.add_argument("--api-key", help="HPS API key")
    global_parser.add_argument("--client-id", default="rep-cli", help="OIDC client ID")
    global_parser.add_argument("--client-secret", help="OIDC client secret")
    global_parser.add_argument(
        "--token-storage",
        choices=["keyring", "disk", "memory"],
        default="keyring",
        help="pyhps refresh-token storage backend (default: keyring)",
    )
    global_parser.add_argument("--keyring-service", help="pyhps keyring service name")

    parser = argparse.ArgumentParser(description="PyHPS MCP server")
    subparsers = parser.add_subparsers(dest="command")

    # --- 'run' subcommand (default) ---
    run_parser = subparsers.add_parser(
        "run", parents=[global_parser], help="Start the MCP server (default)"
    )
    run_parser.add_argument("--debug", action="store_true", help="Enable debug logging")
    run_parser.add_argument(
        "--reload",
        action="store_true",
        help="Auto-reload on source file changes (dev mode).",
    )
    run_parser.add_argument(
        "--reload-debounce",
        type=int,
        default=10_000,
        metavar="MS",
        help="Debounce window in milliseconds before reloading (default: 10000).",
    )

    # --- 'config' subcommand ---
    config_parser = subparsers.add_parser(
        "config", parents=[global_parser], help="Print an example MCP client config"
    )
    config_parser.add_argument(
        "--mode",
        choices=["dev", "production"],
        default="dev",
        help="dev: uv run from local checkout (default). production: uvx from published package.",
    )

    login_parser = subparsers.add_parser("login", help="Authenticate with HPS using OIDC")
    login_parser.add_argument("--url", required=True, help="HPS server URL")
    login_parser.add_argument(
        "--storage",
        choices=["keyring", "disk", "memory"],
        default="keyring",
        help="pyhps token storage backend (default: keyring)",
    )
    login_parser.add_argument("--keyring-service", help="pyhps keyring service name")
    login_parser.add_argument("--no-browser", action="store_true", help="Print the login URL")
    login_parser.add_argument("--issuer", help="OIDC issuer URL")
    login_parser.add_argument("--client-id", default="rep-cli", help="OIDC client ID")
    login_parser.add_argument(
        "--insecure", action="store_true", help="Disable TLS certificate verification"
    )
    config_parser.add_argument(
        "--client",
        choices=["lmstudio", "vscode", "opencode"],
        default="lmstudio",
        help="Target MCP client format (default: lmstudio).",
    )

    # Default to 'run' when no subcommand is given.
    # Must be done before parsing — parse_known_args can't handle unknown
    # options like --url correctly when subparsers are involved.
    import sys

    argv = sys.argv[1:]
    if not any(a in {"run", "config", "login"} for a in argv):
        argv = ["run"] + argv

    args = parser.parse_args(argv)

    if args.command == "config":
        _dump_config(args)
        return 0

    if args.command == "login":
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

    # 'run' subcommand
    setup_logging(level="DEBUG" if args.debug else "INFO")

    if args.debug:
        # setup_logging sets the root logger to DEBUG, which makes every third-party
        # library extremely noisy. Restrict DEBUG output to ansys.* only by attaching
        # a filter to each root handler.
        import logging

        class _AnsysOnlyDebugFilter(logging.Filter):
            def filter(self, record: logging.LogRecord) -> bool:
                if record.levelno <= logging.DEBUG:
                    return record.name.startswith("ansys")
                return True

        for handler in logging.getLogger().handlers:
            handler.addFilter(_AnsysOnlyDebugFilter())

    if args.reload:
        _run_with_reload(args.reload_debounce)
        return 0

    credentials = resolve_credentials(
        url=args.url,
        username=args.username,
        password=args.password,
        access_token=args.access_token,
        refresh_token=args.refresh_token,
        api_key=args.api_key,
        client_id=args.client_id,
        client_secret=args.client_secret,
        token_storage=args.token_storage,
        keyring_service=args.keyring_service,
    )
    app.hps_url = credentials.url
    app.hps_username = credentials.username
    app.hps_password = credentials.password
    app.hps_access_token = credentials.access_token
    app.hps_refresh_token = credentials.refresh_token
    app.hps_api_key = credentials.api_key
    app.hps_client_id = credentials.client_id
    app.hps_client_secret = credentials.client_secret
    app.hps_token_storage = credentials.token_storage
    app.transport_type = args.transport
    app.http_host = args.host
    app.http_port = args.port

    if args.transport == "stdio":
        logger.info("Starting PyHPS MCP server over stdio")
        app.run(transport="stdio")
    else:
        path = "/sse" if args.transport == "sse" else "/mcp"
        logger.info(
            "Starting PyHPS MCP server at http://%s:%d%s (transport: %s)",
            args.host,
            args.port,
            path,
            args.transport,
        )
        app.run(transport=args.transport, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
