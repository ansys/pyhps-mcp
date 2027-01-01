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

"""Generic CRUD tools for HPS project-scoped objects.

Provides ``describe_object_type``, ``get_objects``, ``create_objects``,
``update_objects``, and ``delete_objects`` that work with any resource
type registered in the object type registry.
"""

import json
from typing import List, Optional, Union

from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client.jms import ProjectApi
from fastmcp.server import Context

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._registry import (
    describe_fields,
    get_type_info,
    resolve_model_class,
)
from ansys.hps.mcp.tools._utils import CLIENT_NOT_CONNECTED, fmt_list, get_client

logger = get_logger(__name__)


@app.tool(tags={"objects"})
def describe_object_type(object_type: str) -> str:
    """Describe the schema fields and available operations for an HPS object type.

    Call this before ``create_objects`` or ``update_objects`` to discover
    valid field names and types for the given resource. Pass an invalid name
    to see all valid types.

    This is a schema-only lookup. No ``project_id`` needed.

    """
    try:
        result = describe_fields(object_type)
        return json.dumps(result, indent=2, default=str)
    except ValueError as e:
        return str(e)


@app.tool(tags={"objects"})
def get_objects(
    ctx: Context,
    project_id: str,
    object_type: str,
    fields: Optional[Union[str, List[str]]] = None,
    limit: Optional[int] = None,
    offset: Optional[int] = None,
    query_params: Optional[dict] = None,
) -> str:
    """Query HPS objects of any type within a project.

    Parameters
    ----------
    ctx : Context
        MCP server context.
    project_id : str
        ID of the project to query objects from.
    object_type : str
        Type of object to query (such as ``"jobs"`` or ``"task_definitions"``).
    fields : str or list of str, default: None
        Comma-separated fields to return (such as ``"id,name,eval_status"``).
    limit : int, default: None
        Maximum number of results to return.
    offset : int, default: None
        Number of results to skip (for pagination).
    query_params : dict, default: None
        Any additional filter/sort parameters, such as
        ``{"eval_status": "evaluated", "sort": "-creation_time"}``.

    Returns
    -------
    str
        Formatted list of objects matching the filters, or an error message.

    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

    try:
        info = get_type_info(object_type)
        if "get" not in info.ops:
            return f"'get' operation is not available for '{object_type}'."

        project_api = ProjectApi(client, project_id)
        method = getattr(project_api, f"get_{object_type}")

        params = dict(query_params or {})
        if fields is not None:
            params["fields"] = (
                fields if isinstance(fields, list) else [f.strip() for f in fields.split(",")]
            )
        if limit is not None:
            params["limit"] = limit
        if offset is not None:
            params["offset"] = offset

        objects = method(**params)
        return fmt_list(objects)
    except ValueError as e:
        return str(e)
    except Exception as e:
        logger.error("get_objects(%s) failed: %s", object_type, e)
        return f"Error: {e}"


@app.tool(tags={"objects"})
def create_objects(
    ctx: Context,
    project_id: str,
    object_type: str,
    objects: list[dict],
) -> str:
    """Create one or more HPS objects within a project.

    Call ``describe_object_type`` first to discover valid fields. For
    ``parameter_definitions``, include a ``"type"`` field (``"float"``,
    ``"int"``, ``"bool"``, or ``"string"``).

    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

    try:
        info = get_type_info(object_type)
        if "create" not in info.ops:
            return f"'create' operation is not available for '{object_type}'."

        if not objects:
            return "No objects provided."

        model_instances = _dicts_to_models(info, objects)

        project_api = ProjectApi(client, project_id)
        method = getattr(project_api, f"create_{object_type}")

        created = method(model_instances)
        return fmt_list(created)
    except ValueError as e:
        return str(e)
    except Exception as e:
        logger.error("create_objects(%s) failed: %s", object_type, e)
        return f"Error: {e}"


@app.tool(tags={"objects"})
def update_objects(
    ctx: Context,
    project_id: str,
    object_type: str,
    objects: list[dict],
) -> str:
    """Update one or more existing HPS objects within a project.

    Each dictionary in ``objects`` must include an ``"id"`` field.
    Only provided fields are modified.

    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

    try:
        info = get_type_info(object_type)
        if "update" not in info.ops:
            return f"'update' operation is not available for '{object_type}'."

        if not objects:
            return "No objects provided."

        for obj in objects:
            if "id" not in obj:
                return "Each object must include an 'id' field for updates."

        model_instances = _dicts_to_models(info, objects)

        project_api = ProjectApi(client, project_id)
        method = getattr(project_api, f"update_{object_type}")

        updated = method(model_instances)
        return fmt_list(updated)
    except ValueError as e:
        return str(e)
    except Exception as e:
        logger.error("update_objects(%s) failed: %s", object_type, e)
        return f"Error: {e}"


@app.tool(tags={"objects"})
def delete_objects(
    ctx: Context,
    project_id: str,
    object_type: str,
    object_ids: list[str],
) -> str:
    """Delete one or more HPS objects from a project by their IDs."""
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

    try:
        info = get_type_info(object_type)
        if "delete" not in info.ops:
            return f"'delete' operation is not available for '{object_type}'."

        if not object_ids:
            return "No object IDs provided."

        # Build minimal model instances with just the id set
        model_class = info.model_class
        model_instances = [model_class(id=oid) for oid in object_ids]

        project_api = ProjectApi(client, project_id)
        method = getattr(project_api, f"delete_{object_type}")

        method(model_instances)
        return f"Deleted {len(object_ids)} {object_type}: {', '.join(object_ids)}"
    except ValueError as e:
        return str(e)
    except Exception as e:
        logger.error("delete_objects(%s) failed: %s", object_type, e)
        return f"Error: {e}"


def _dicts_to_models(info, dicts: list[dict]) -> list:
    """Convert a list of dicts to model instances using the appropriate class."""
    instances = []
    for data in dicts:
        cls = resolve_model_class(info, data)
        instances.append(cls(**data))
    return instances
