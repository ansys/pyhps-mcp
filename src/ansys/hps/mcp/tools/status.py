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

import re

from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client import JmsApi, RmsApi
from fastmcp.server import Context
import requests

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import get_client

logger = get_logger(__name__)


@app.tool(tags={"core", "status"})
def get_hps_status(ctx: Context) -> str:
    """Return the current status of the HPS server and its services.

    Queries JMS, RMS, Data Transfer, and Keycloak and returns version
    information, readiness flags, and resource counts.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).

    Returns
    -------
    str
        Status report for each HPS service.

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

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
