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

"""HPS project tools."""

from typing import List, Optional, Union

from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client import JmsApi
from fastmcp.server import Context

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import (
    CLIENT_NOT_CONNECTED,
    EVAL_STATUS_VALUES,
    fmt_list,
    get_client,
)

logger = get_logger(__name__)


@app.tool(tags={"projects"})
def get_projects(
    ctx: Context,
    name: Optional[str] = None,
    active: Optional[bool] = None,
    limit: Optional[int] = None,
    fields: Optional[Union[str, List[str]]] = None,
    eval_status: Optional[str] = None,
    query_params: Optional[dict] = None,
) -> str:
    """List HPS projects with full filtering, sorting, and pagination.

    Args:
        ctx: MCP server context.
        name: Filter by project name (substring, case-insensitive).
        active: Filter by active status.
        limit: Maximum number of projects to return.
        fields: Comma-separated fields to return, e.g. ``"id,name,active"``.
        eval_status: Return only projects that have jobs with this status
            (e.g. ``"running"``, ``"failed"``).
        query_params: Any additional query parameters
            (e.g. ``{"sort": "-creation_time"}``).

    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

    try:
        params: dict = {}
        if name is not None:
            params["name.icontains"] = name
        if active is not None:
            params["active"] = active
        if limit is not None:
            params["limit"] = limit
        if fields is not None:
            params["fields"] = (
                fields if isinstance(fields, list) else [f.strip() for f in fields.split(",")]
            )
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

    Deleting a project removes **all** of its children (jobs, tasks, files, definitions).

    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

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
