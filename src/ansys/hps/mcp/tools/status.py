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

"""HPS server status tool."""

import re

from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client import JmsApi, RmsApi
from fastmcp.server import Context
import requests

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import CLIENT_NOT_CONNECTED, get_client

logger = get_logger(__name__)


@app.tool(tags={"core", "status"})
def get_hps_status(ctx: Context) -> str:
    """Get the current status of the HPS server and its services.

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
        r = requests.get(
            f"{keycloak_base}/realms/{realm_name}",
            verify=client.verify,
            timeout=10,
        )
        if r.ok and "realm" in r.json():
            lines.append(f"Auth ✓  Keycloak realm '{realm_name}' is reachable ({keycloak_base})")
        else:
            lines.append(f"Auth ✗  Keycloak realm '{realm_name}' responded with {r.status_code}")
    except Exception as e:
        lines.append(f"Auth ✗  {e}")

    return "\n".join(lines)
