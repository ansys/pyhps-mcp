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

"""HPS monitor tools for logs and task metrics."""

import json
import ssl
from typing import Optional

from ansys.hps.client.monitor import MonitorApi
from fastmcp.server import Context

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import CLIENT_NOT_CONNECTED, get_client


def _get_monitor(ctx: Context) -> MonitorApi | None:
    """Get a monitor API for the authenticated client."""
    client = get_client(ctx)
    if client is None:
        return None

    verify = client.verify
    ssl_options: dict = {"cert_reqs": ssl.CERT_REQUIRED}
    if verify is False:
        ssl_options["cert_reqs"] = ssl.CERT_NONE
    elif isinstance(verify, str):
        ssl_options["ca_certs"] = verify  # type: ignore[assignment]
    return MonitorApi(client, ws_connection_options={"sslopt": ssl_options})


def _json_messages(messages) -> str:
    """Serialize monitor messages as JSON."""
    return json.dumps(list(messages), indent=2, default=str)


@app.tool(tags={"monitor"})
def get_monitor_build_info(ctx: Context) -> str:
    """Get build information for the HPS monitor service."""
    api = _get_monitor(ctx)
    if api is None:
        return CLIENT_NOT_CONNECTED
    try:
        return json.dumps(api.get_build_info().payload, indent=2, default=str)
    except Exception as e:
        return f"Error: {e}"


@app.tool(tags={"monitor"})
def list_monitor_topics(
    ctx: Context,
    limit: int = 1000,
    include_noisy: bool = False,
) -> str:
    """List available monitor subscription tags and values."""
    api = _get_monitor(ctx)
    if api is None:
        return CLIENT_NOT_CONNECTED
    try:
        return json.dumps(
            api.list_topics(limit=limit, exclude_noisy=not include_noisy),
            indent=2,
            default=str,
        )
    except Exception as e:
        return f"Error: {e}"


@app.tool(tags={"monitor"})
def get_service_logs(
    ctx: Context,
    client_type: str,
    backlog: int = 100,
    max_messages: int = 100,
) -> str:
    """Collect a bounded set of log messages for an HPS service."""
    api = _get_monitor(ctx)
    if api is None:
        return CLIENT_NOT_CONNECTED
    try:
        return _json_messages(
            api.stream_service_logs(client_type, backlog=backlog, max_messages=max_messages)
        )
    except Exception as e:
        return f"Error: {e}"


@app.tool(tags={"monitor"})
def get_task_logs(
    ctx: Context,
    task_id: str,
    file_path: Optional[str] = None,
    backlog: int = 100,
    max_messages: int = 100,
) -> str:
    """Collect a bounded set of live or historical log messages for a task."""
    api = _get_monitor(ctx)
    if api is None:
        return CLIENT_NOT_CONNECTED
    try:
        return _json_messages(
            api.stream_task_logs(
                task_id, file_path=file_path, backlog=backlog, max_messages=max_messages
            )
        )
    except Exception as e:
        return f"Error: {e}"


@app.tool(tags={"monitor"})
def get_task_process_tree(
    ctx: Context,
    task_id: str,
    backlog: int = 100,
    max_messages: int = 200,
) -> str:
    """Collect process-tree metric snapshots for a task."""
    api = _get_monitor(ctx)
    if api is None:
        return CLIENT_NOT_CONNECTED
    try:
        return _json_messages(
            api.stream_task_process_tree(task_id, backlog=backlog, max_messages=max_messages)
        )
    except Exception as e:
        return f"Error: {e}"


@app.tool(tags={"monitor"})
def get_task_host_resources(
    ctx: Context,
    task_id: str,
    project_id: str,
    backlog: int = 100,
    max_messages: int = 100,
) -> str:
    """Collect CPU and memory metric updates for a task's evaluator host."""
    api = _get_monitor(ctx)
    if api is None:
        return CLIENT_NOT_CONNECTED
    try:
        return _json_messages(
            api.stream_task_host_resources(
                task_id, project_id, backlog=backlog, max_messages=max_messages
            )
        )
    except Exception as e:
        return f"Error: {e}"


@app.tool(tags={"monitor"})
def get_scheduler_job_status(
    ctx: Context,
    task_definition_id: str,
    backlog: int = 100,
    max_messages: int = 100,
) -> str:
    """Collect scheduler status metrics for a task definition."""
    api = _get_monitor(ctx)
    if api is None:
        return CLIENT_NOT_CONNECTED
    try:
        return _json_messages(
            api.stream_scheduler_job_status(
                task_definition_id, backlog=backlog, max_messages=max_messages
            )
        )
    except Exception as e:
        return f"Error: {e}"
