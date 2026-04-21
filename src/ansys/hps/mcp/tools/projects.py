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

"""HPS project tools."""

from typing import Optional

from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client import JmsApi
from ansys.hps.client.jms import Project
from fastmcp.server import Context

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import fmt, fmt_list, get_client

logger = get_logger(__name__)


@app.tool()
def get_projects(
    ctx: Context,
    name: Optional[str] = None,
    active: Optional[bool] = None,
    limit: int = 50,
) -> str:
    """List HPS projects, optionally filtered by name and active state.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    name : str, optional
        Filter by project name (exact match).
    active : bool, optional
        If set, return only active (``True``) or inactive (``False``) projects.
    limit : int, optional
        Maximum number of projects to return. Default is ``50``.

    Returns
    -------
    str
        JSON array of matching projects.

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

    try:
        params = {"limit": limit}
        if name is not None:
            params["name"] = name
        if active is not None:
            params["active"] = active
        return fmt_list(JmsApi(client).get_projects(**params))
    except Exception as e:
        logger.error("get_projects failed: %s", e)
        return f"Error: {e}"


@app.tool()
def create_project(
    ctx: Context,
    name: str,
    active: bool = True,
    priority: int = 0,
) -> str:
    """Create a new HPS project.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    name : str
        Name of the project.
    active : bool, optional
        Whether the project is active for evaluation. Default is ``True``.
    priority : int, optional
        Scheduling priority (higher = picked first). Default is ``0``.

    Returns
    -------
    str
        JSON representation of the created project, or an error message.

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

    try:
        project = JmsApi(client).create_project(
            Project(name=name, active=active, priority=priority)
        )
        logger.info("Created project id=%s name=%r", project.id, project.name)
        return fmt(project)
    except Exception as e:
        logger.error("create_project failed: %s", e)
        return f"Error: {e}"
