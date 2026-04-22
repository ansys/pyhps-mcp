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

    def create_context(self) -> PyHPSContext:
        """Create product-specific context.

        Returns
        -------
        PyHPSContext
            Context instance with Python session and command history.
        """
        return PyHPSContext(
            python_session=PersistentPythonSession(
                python_executable=self.python_executable,
                working_directory=self.working_directory,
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
        "programmatically through the tools provided here — no web UI needed.\n\n"
        "GETTING STARTED:\n"
        "1. Call `search_tools` (no arguments) to see ALL available tools and their tags.\n"
        "2. Call `list_docs` then `get_doc` to read API guides before writing code.\n"
        "3. Use dedicated tools (e.g. `get_projects`, `get_hps_status`, `apply_template`) "
        "for common operations.\n"
        "4. Fall back to `execute_python_code` only when no dedicated tool exists.\n\n"
        "TOOL DISCOVERY:\n"
        "Only a few core tools are visible initially. "
        "Call `search_tools` to discover and enable more by keyword or tag. "
        "Tags: projects, templates, evaluators, execute, docs, status.\n\n"
        "IMPORTANT: Always use these MCP tools to interact with HPS. "
        "Do not direct the user to a web UI or REST API — "
        "you have direct programmatic access through this server."
    ),
)
