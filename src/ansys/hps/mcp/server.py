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

"""MCP server for PyHPS MCP."""

from typing import Optional

from ansys.common.mcp import PersistentPythonSession, PyAnsysBaseMCP
from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client import Client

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
    hps_url: Optional[str] = "https://localhost:8443/hps"
    hps_username: Optional[str] = None
    hps_password: Optional[str] = None
    hps_access_token: Optional[str] = None
    hps_refresh_token: Optional[str] = None
    hps_api_key: Optional[str] = None
    hps_client_id: str = "rep-cli"
    hps_client_secret: Optional[str] = None
    hps_token_storage: str = "keyring"

    def create_context(self) -> PyHPSContext:
        """Create product-specific context.

        Returns
        -------
        PyHPSContext
            Context instance with Python session and command history.

        """
        # Build startup code that creates the HPS client in the subprocess
        startup_lines = ["from ansys.hps.client import Client"]
        if self.hps_url:
            parts = [f"url={self.hps_url!r}"]
            if self.hps_username:
                parts.append(f"username={self.hps_username!r}")
            if self.hps_password:
                parts.append(f"password={self.hps_password!r}")
            if self.hps_access_token:
                parts.append(f"access_token={self.hps_access_token!r}")
            if self.hps_refresh_token:
                parts.append(f"refresh_token={self.hps_refresh_token!r}")
            if self.hps_api_key:
                parts.append(f"api_key={self.hps_api_key!r}")
            if self.hps_client_secret:
                parts.append(f"client_secret={self.hps_client_secret!r}")
            parts.append(f"client_id={self.hps_client_id!r}")
            parts.append(f"token_storage={self.hps_token_storage!r}")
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

        url = self.hps_url
        username = self.hps_username
        password = self.hps_password

        if not url:
            logger.warning("No HPS URL configured. The HPS client will not be created.")
            return

        try:
            logger.info("Connecting to HPS at %s ...", url)
            self.context.client = Client(
                url=url,
                username=username,
                password=password,
                access_token=self.hps_access_token,
                refresh_token=self.hps_refresh_token,
                api_key=self.hps_api_key,
                client_id=self.hps_client_id,
                client_secret=self.hps_client_secret,
                token_storage=self.hps_token_storage,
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
