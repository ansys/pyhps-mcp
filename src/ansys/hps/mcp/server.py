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

from ansys.hps.mcp.auth import HPSCredentials
from ansys.hps.mcp.context import PyHPSContext

logger = get_logger(__name__)


class PyHPSMCP(PyAnsysBaseMCP):
    """MCP server for PyHPS MCP.

    This server enables AI assistants to interact with
    Ansys HPC Platform Services via the PyHPS client.
    """

    transport_type: str = "stdio"
    http_host: str = "127.0.0.1"
    http_port: int = 8080
    credentials: HPSCredentials = HPSCredentials()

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
