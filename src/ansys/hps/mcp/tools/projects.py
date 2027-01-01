# Copyright (C) 2026 - 2027, 2027 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
#
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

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

    Parameters
    ----------
    ctx : Context
        MCP server context.
    name : str, optional
        Filter by project name (substring, case-insensitive).
    active : bool, optional
        Filter by active status.
    limit : int, optional
        Maximum number of projects to return.
    fields : str or list of str, optional
        Comma-separated fields to return, such as ``"id,name,active"``.
    eval_status : str, optional
        Return only projects that have jobs with this status,
        such as ``"running"`` or ``"failed"``.
    query_params : dict, optional
        Any additional query parameters, such as
        ``{"sort": "-creation_time"}``.

    Returns
    -------
    str
        Formatted list of projects matching the filters, or an error message.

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
            # JMS only returns statistics when explicitly requested.
            params["statistics"] = True
            requested = params.get("fields")
            if isinstance(requested, str) and requested != "all":
                requested = [f.strip() for f in requested.split(",")]
            if isinstance(requested, list) and "statistics" not in requested:
                params["fields"] = [*requested, "statistics"]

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

    Deleting a project removes all of its children (jobs, tasks, files, and definitions).

    Parameters
    ----------
    ctx : Context
        MCP server context.
    project_ids : list of str
        List of project IDs to delete.

    Returns
    -------
    str
        Summary of deleted projects and any errors encountered.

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
