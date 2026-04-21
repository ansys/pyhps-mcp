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

"""HPS job tools."""

from typing import Optional

from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client.jms import ProjectApi
from fastmcp.server import Context

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import EVAL_STATUS_VALUES, fmt_list, get_client

logger = get_logger(__name__)


@app.tool()
def get_jobs(
    ctx: Context,
    project_id: str,
    eval_status: Optional[str] = None,
    name: Optional[str] = None,
    limit: int = 50,
) -> str:
    """List jobs in a project, optionally filtered by evaluation status or name.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    project_id : str
        ID of the project.
    eval_status : str, optional
        Filter by evaluation status. One of: ``inactive``, ``pending``,
        ``prolog``, ``running``, ``evaluated``, ``failed``, ``aborted``,
        ``timeout``.
    name : str, optional
        Filter by job name (exact match).
    limit : int, optional
        Maximum number of jobs to return. Default is ``50``.

    Returns
    -------
    str
        JSON array of matching jobs.

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

    if eval_status and eval_status not in EVAL_STATUS_VALUES:
        return f"Invalid eval_status '{eval_status}'. Valid values: {EVAL_STATUS_VALUES}"

    try:
        params = {"limit": limit}
        if eval_status:
            params["eval_status"] = eval_status
        if name:
            params["name"] = name
        return fmt_list(ProjectApi(client, project_id).get_jobs(**params))
    except Exception as e:
        logger.error("get_jobs failed: %s", e)
        return f"Error: {e}"
