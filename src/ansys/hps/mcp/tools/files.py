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

"""HPS file tools."""

from typing import Optional

from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client.jms import ProjectApi
from fastmcp.server import Context

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import fmt_list, get_client

logger = get_logger(__name__)


@app.tool()
def get_files(
    ctx: Context,
    project_id: str,
    name: Optional[str] = None,
    limit: int = 50,
) -> str:
    """List files in a project, optionally filtered by name.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    project_id : str
        ID of the project.
    name : str, optional
        Filter by file name (exact match).
    limit : int, optional
        Maximum number of files to return. Default is ``50``.

    Returns
    -------
    str
        JSON array of matching files.

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

    try:
        params = {"limit": limit}
        if name:
            params["name"] = name
        return fmt_list(ProjectApi(client, project_id).get_files(**params))
    except Exception as e:
        logger.error("get_files failed: %s", e)
        return f"Error: {e}"
