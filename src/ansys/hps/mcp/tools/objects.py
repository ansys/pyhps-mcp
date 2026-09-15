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
    OBJECT_TYPE_REGISTRY,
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

    This is a schema-only lookup — no ``project_id`` needed.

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

    Args:
        ctx: MCP server context.
        project_id: ID of the project to query objects from.
        object_type: Type of object to query (e.g. ``"jobs"``, ``"task_definitions"``).
        fields: Comma-separated fields to return, e.g. ``"id,name,eval_status"``.
        limit: Maximum number of results to return.
        offset: Number of results to skip (for pagination).
        query_params: Any additional filter/sort parameters
            (e.g. ``{"eval_status": "evaluated", "sort": "-creation_time"}``).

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

    Each dict in ``objects`` must include an ``"id"`` field. Only provided fields are modified.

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
