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
from fastmcp.server import Context

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import EVAL_STATUS_VALUES, fmt_list, get_client

logger = get_logger(__name__)


@app.tool(tags={"projects"})
def get_projects(
    ctx: Context,
    eval_status: Optional[str] = None,
    query_params: Optional[dict] = None,
) -> str:
    """List HPS projects with full filtering, sorting, and pagination.

    Pass any PyHPS query parameters via ``query_params``. Common keys:
    ``name``, ``active``, ``limit``, ``offset``, ``sort``, ``fields``,
    and filter operators like ``name.icontains``, ``creation_time.gt``, etc.
    See ``get_doc("Filtering and Sorting")`` for the full syntax.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    eval_status : str, optional
        Only return projects that have at least one job in this eval status.
        Valid values: inactive, pending, prolog, running, evaluated, failed,
        aborted, timeout.  Sets ``fields`` to ``"all"`` automatically.
    query_params : dict, optional
        Arbitrary query parameters forwarded to ``JmsApi.get_projects()``.
        By default there is no limit, make sure to use limit and offset for pagination.

    Returns
    -------
    str
        JSON array of matching projects (includes statistics when filtering
        by eval_status).

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

    try:
        params: dict = {}
        if query_params:
            params.update(query_params)

        include_stats = eval_status is not None
        if include_stats:
            if eval_status not in EVAL_STATUS_VALUES:
                return (
                    f"Invalid eval_status '{eval_status}'. "
                    f"Valid values: {', '.join(EVAL_STATUS_VALUES)}"
                )
            params["fields"] = "all"

        projects = JmsApi(client).get_projects(**params)

        if include_stats:
            projects = [
                p
                for p in projects
                if p.statistics and p.statistics.get("eval_status", {}).get(eval_status, 0) > 0
            ]

        return fmt_list(projects)
    except Exception as e:
        logger.error("get_projects failed: %s", e)
        return f"Error: {e}"


@app.tool(tags={"projects"})
def delete_projects(
    ctx: Context,
    project_ids: list[str],
) -> str:
    """Delete one or more HPS projects by ID.

    Deleting a project removes **all** of its children (jobs, tasks, files,
    definitions).

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    project_ids : list[str]
        List of project IDs to delete.

    Returns
    -------
    str
        Summary of deleted projects, or an error message.

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

    if not project_ids:
        return "No project IDs provided."

    jms_api = JmsApi(client)
    deleted = []
    errors = []
    for pid in project_ids:
        try:
            project = jms_api.get_project(id=pid)
            jms_api.delete_project(project)
            deleted.append(pid)
            logger.info("Deleted project id=%s", pid)
        except Exception as e:
            errors.append(f"{pid}: {e}")
            logger.error("Failed to delete project %s: %s", pid, e)

    parts = []
    if deleted:
        parts.append(f"Deleted {len(deleted)} project(s): {', '.join(deleted)}")
    if errors:
        parts.append(f"Errors ({len(errors)}):\n" + "\n".join(errors))
    return "\n".join(parts)
