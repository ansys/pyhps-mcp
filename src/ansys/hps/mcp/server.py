# Copyright (C) 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: Apache-2.0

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

"""MCP server for PyHPS MCP."""

from ansys.common.mcp import PersistentPythonSession, PyAnsysBaseMCP
from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client import Client

from ansys.hps.mcp.auth import HPSCredentials, resolve_credentials
from ansys.hps.mcp.context import PyHPSContext

logger = get_logger(__name__)


class PyHPSMCP(PyAnsysBaseMCP):
    """MCP server for PyHPS MCP.

    This server enables AI assistants to interact with
    Ansys HPC Platform Services via the PyHPS client.
    """

    credentials: HPSCredentials = HPSCredentials()

    def _add_cli_arguments(self, parser):
        """Add PyHPS-specific options to the shared server CLI."""
        parser.add_argument("--debug", action="store_true", help="Enable debug logging")
        parser.add_argument("--url", help="HPS server URL")
        parser.add_argument("--username", help="HPS username (legacy password flow)")
        parser.add_argument("--password", help="HPS password (legacy password flow)")
        parser.add_argument("--access-token", help="HPS OIDC access token")
        parser.add_argument("--refresh-token", help="HPS OIDC refresh token")
        parser.add_argument("--api-key", help="HPS API key")
        parser.add_argument("--client-id", default="rep-cli", help="OIDC client ID")
        parser.add_argument("--client-secret", help="OIDC client secret")
        parser.add_argument(
            "--token-storage",
            choices=["keyring", "disk", "memory"],
            default="keyring",
            help="pyhps refresh-token storage backend",
        )
        parser.add_argument("--keyring-service", help="pyhps keyring service name")

    def _configure_from_cli(self, args):
        """Resolve HPS credentials before the shared CLI starts the server."""
        self.credentials = resolve_credentials(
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

    def create_context(self) -> PyHPSContext:
        """Create product-specific context.

        Returns
        -------
        PyHPSContext
            Context instance with Python session and command history.

        """
        # Build startup code that creates the HPS client in the subprocess
        startup_lines = ["from ansys.hps.client import Client"]
        credentials = self.credentials
        if credentials.url:
            parts = [f"url={credentials.url!r}"]
            for name in (
                "username",
                "password",
                "access_token",
                "refresh_token",
                "api_key",
                "client_secret",
            ):
                if value := getattr(credentials, name):
                    parts.append(f"{name}={value!r}")
            if credentials.token_metadata:
                parts.append(f"token_metadata={credentials.token_metadata!r}")
            parts.append(f"client_id={credentials.client_id!r}")
            parts.append(f"token_storage={credentials.token_storage!r}")
            startup_lines.append(f"client = Client({', '.join(parts)})")
            startup_lines.append(
                'print(f"HPS client connected to {client.url} as {client.username}")'
            )
        else:
            startup_lines.append("client = None")
            startup_lines.append('print("No HPS URL configured. client is None.")')

        startup_code = "\n".join(startup_lines)

        return PyHPSContext(
            python_session=PersistentPythonSession(
                python_executable=self.python_executable,
                working_directory=self.working_directory,
                startup_code=startup_code,
            ),
            command_history=[],
        )

    def product_startup(self):
        """Launch the HPS client when the server starts.

        Creates an ``ansys.hps.client.Client`` using the configured URL and
        credentials. If connection fails, the server continues with a ``None``
        client so that tools can report the error gracefully.
        """
        logger.info("Starting PyHPS MCP backend...")

        credentials = self.credentials

        if not credentials.url:
            logger.warning("No HPS URL configured. The HPS client will not be created.")
            return

        try:
            logger.info("Connecting to HPS at %s ...", credentials.url)
            self.context.client = Client(
                url=credentials.url,
                username=credentials.username,
                password=credentials.password,
                access_token=credentials.access_token,
                refresh_token=credentials.refresh_token,
                token_metadata=credentials.token_metadata,
                api_key=credentials.api_key,
                client_id=credentials.client_id,
                client_secret=credentials.client_secret,
                token_storage=credentials.token_storage,
            )
            logger.info(
                "HPS client connected successfully (user: %s).",
                self.context.client.username,
            )
        except Exception as e:
            logger.warning("Failed to create HPS client: %s", e)
            logger.warning("The server will start without an HPS connection.")

    def product_cleanup(self):
        """Clean up when the server stops."""
        if self.context.client is not None:
            logger.info("Closing PyHPS MCP backend...")
            self.context.client = None
            logger.info("PyHPS MCP backend closed.")


# Create the MCP server instance used by tools.py and __main__.py
app = PyHPSMCP(
    name="pyhps-mcp",
    instructions=(
        "You are connected to Ansys HPC Platform Services (HPS) via this MCP server. "
        "You can manage projects, jobs, evaluators, files, and templates "
        "programmatically — no web UI needed.\n\n"
        "If uncertain, check the quickstart guide using get_doc('Quickstart Guide').\n\n"
        "IMPORTANT — Most tools are hidden until you enable them.\n\n"
        "WORKFLOW:\n"
        "1. Call enable_tools() to unlock HPS tools.\n"
        "2. Call call_tool(name, arguments) to invoke any enabled tool.\n"
        "3. Call list_docs / get_doc if you need API guidance.\n\n"
        "TIP: Use list_tools() to browse available tools and their tags.\n\n"
        "IMPORTANT — Always prefer using the dedicated MCP tools over writing and "
        "executing Python code with execute_python_code. The execute_python_code tool "
        "is a fallback for operations not covered by existing tools."
    ),
)
