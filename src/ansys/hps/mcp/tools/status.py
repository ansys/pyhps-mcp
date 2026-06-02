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

"""HPS server status tool."""

import json
import re
from typing import List, Optional, Union

from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client import JmsApi, RmsApi
from fastmcp.server import Context
import requests

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import CLIENT_NOT_CONNECTED, fmt, fmt_list, get_client

logger = get_logger(__name__)


@app.tool(tags={"core", "status"})
def get_hps_status(ctx: Context) -> str:
    """Return the current status of the HPS server and its services.

    Queries JMS, RMS, Data Transfer, and Keycloak and returns version
    information, readiness flags, and resource counts.

    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

    lines = [f"HPS server: {client.url}", f"Connected as: {client.username}", ""]

    # JMS
    try:
        jms_api = JmsApi(client)
        build = jms_api.get_api_info().get("build", {})
        projects = jms_api.get_projects(fields="id")
        lines.append(
            f"JMS  ✓  version={build.get('version', 'n/a')}  "
            f"build_date={build.get('timestamp', 'n/a')}  "
            f"projects={len(projects)}"
        )
    except Exception as e:
        lines.append(f"JMS  ✗  {e}")

    # RMS
    try:
        rms_api = RmsApi(client)
        build = rms_api.get_api_info().get("build", {})
        evaluators = rms_api.get_evaluators_count()
        lines.append(
            f"RMS  ✓  version={build.get('version', 'n/a')}  "
            f"build_date={build.get('timestamp', 'n/a')}  "
            f"evaluators={evaluators}"
        )
    except Exception as e:
        lines.append(f"RMS  ✗  {e}")

    # Data Transfer Service
    try:
        r = client.session.get(f"{client.url}/dt/api/v1")
        dt_info = r.json()
        build = dt_info.get("build_info", {})
        ready = dt_info.get("ready", False)
        lines.append(
            f"DTS  {'✓' if ready else '✗'}  version={build.get('version', 'n/a')}  "
            f"build_date={build.get('timestamp', 'n/a')}  "
            f"{'ready' if ready else 'NOT READY'}"
        )
    except Exception as e:
        lines.append(f"DTS  ✗  {e}")

    # Keycloak
    try:
        keycloak_base = re.sub(r"/realms/.*", "", client.auth_url)
        realm_match = re.search(r"/realms/([^/]+)", client.auth_url)
        realm_name = realm_match.group(1) if realm_match else "rep"
        r = requests.get(f"{keycloak_base}/realms/{realm_name}", verify=client.verify)
        if r.ok and "realm" in r.json():
            lines.append(f"Auth ✓  Keycloak realm '{realm_name}' is reachable ({keycloak_base})")
        else:
            lines.append(f"Auth ✗  Keycloak realm '{realm_name}' responded with {r.status_code}")
    except Exception as e:
        lines.append(f"Auth ✗  {e}")

    return "\n".join(lines)


@app.tool(tags={"status"})
def get_operations(
    ctx: Context,
    operation_id: Optional[str] = None,
    finished: Optional[bool] = None,
    succeeded: Optional[bool] = None,
    limit: Optional[int] = None,
    fields: Optional[Union[str, List[str]]] = None,
    query_params: Optional[dict] = None,
) -> str:
    """Get one operation by ID or list operations with optional filtering."""
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

    try:
        jms_api = JmsApi(client)
        if operation_id is not None:
            operation = jms_api.get_operation(id=operation_id)
            return fmt(operation)

        params: dict = {}
        if finished is not None:
            params["finished"] = finished
        if succeeded is not None:
            params["succeeded"] = succeeded
        if limit is not None:
            params["limit"] = limit
        if fields is not None:
            params["fields"] = (
                fields if isinstance(fields, list) else [f.strip() for f in fields.split(",")]
            )
        if query_params:
            params.update(query_params)

        operations = jms_api.get_operations(**params)
        return fmt_list(operations)
    except Exception as e:
        logger.error("get_operations failed: %s", e)
        return f"Error: {e}"


@app.tool(tags={"status"})
def monitor_operation(
    ctx: Context,
    operation_id: str,
    max_interval_seconds: float = 5.0,
    timeout_seconds: Optional[float] = None,
) -> str:
    """Monitor an operation until completion and return its final state."""
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

    if max_interval_seconds <= 0:
        return "max_interval_seconds must be > 0."
    if timeout_seconds is not None and timeout_seconds <= 0:
        return "timeout_seconds must be > 0 when provided."

    try:
        operations = client.data_transfer_api.wait_for(
            operation_ids=[operation_id],
            timeout=timeout_seconds,
            cap=max_interval_seconds,
        )
        if not operations:
            return f"Error: No operation returned for id '{operation_id}'."
        operation = operations[0]
        if hasattr(operation, "model_dump"):
            data = operation.model_dump(mode="json")
            state_normalized = str(data.get("state", "")).strip().lower()
            if "finished" not in data:
                data["finished"] = state_normalized in {
                    "succeeded",
                    "failed",
                    "aborted",
                    "canceled",
                    "cancelled",
                    "timeout",
                    "timedout",
                    "timed_out",
                    "complete",
                    "completed",
                    "done",
                }
            if "succeeded" not in data:
                data["succeeded"] = state_normalized in {"succeeded", "complete", "completed", "done"}
            if "status" not in data and state_normalized:
                data["status"] = state_normalized
            return json.dumps(data, default=str)
        return fmt(operation)
    except Exception as e:
        logger.error("monitor_operation(%s) failed: %s", operation_id, e)
        return f"Error: {e}"
