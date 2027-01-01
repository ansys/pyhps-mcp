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

"""HPS evaluator and compute resource tools (RMS API)."""

import json
from typing import Optional

from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client import RmsApi
from ansys.hps.client.rms.models import (
    AnalyzeRequiredSoftware,
    AnalyzeRequirements,
    AnalyzeResourceRequirements,
)
from fastmcp.server import Context

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import CLIENT_NOT_CONNECTED, get_client

logger = get_logger(__name__)


def _fmt_evaluator(e) -> dict:
    """Format an evaluator registration into a concise dict."""
    d = {"id": e.id, "name": e.name}
    for attr in ("host_name", "platform", "username"):
        val = getattr(e, attr, None)
        if val is not None:
            d[attr] = val
    return d


@app.tool(tags={"evaluators"})
def get_evaluators(
    ctx: Context,
    platform: Optional[str] = None,
    query_params: Optional[dict] = None,
) -> str:
    """List evaluators registered with the HPS Resource Management Service.

    Evaluators are compute nodes that pick up and execute tasks.
    Filter by ``platform``. Options are ``"linux"`` and ``"windows"``.

    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

    try:
        params: dict = {}
        if query_params:
            params.update(query_params)
        if platform is not None:
            params["platform"] = platform

        evaluators = RmsApi(client).get_evaluators(**params)
        result = [_fmt_evaluator(e) for e in evaluators]
        return json.dumps(result, indent=2, default=str)
    except Exception as e:
        logger.error("get_evaluators failed: %s", e)
        return f"Error: {e}"


@app.tool(tags={"evaluators"})
def analyze_resources(
    ctx: Context,
    software_name: Optional[str] = None,
    version: Optional[str] = None,
    num_cores: Optional[int] = None,
    platform: Optional[str] = None,
    memory: Optional[int] = None,
) -> str:
    """Check if resource and software requirements can be met by available evaluators.

    Calls the RMS ``analyze`` endpoint to match requirements against registered evaluators
    and scalers. All parameters are optional.

    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

    try:
        sw_reqs = None
        if software_name:
            sw_reqs = [
                AnalyzeRequiredSoftware(
                    name=software_name,
                    version=version,
                )
            ]

        res_reqs = None
        if any(v is not None for v in (num_cores, platform, memory)):
            res_reqs = AnalyzeResourceRequirements(
                num_cores=num_cores,
                platform=platform,
                memory=memory,
            )

        requirements = AnalyzeRequirements(
            software_requirements=sw_reqs,
            resource_requirements=res_reqs,
        )

        result = RmsApi(client).analyze(requirements, analytics=True)

        output: dict = {}

        if result.analytics:
            output["analytics"] = {
                "matching": result.analytics.number_matching,
                "assignable": result.analytics.number_assignable,
                "accessible": result.analytics.number_accessible,
                "ready": result.analytics.number_accessible_assignable_and_matching,
            }

        if result.evaluators:
            output["evaluators"] = [
                {
                    "evaluator_id": e.evaluator_id,
                    "has_applications": e.requirements.has_applications,
                    "has_hardware": e.requirements.has_hardware,
                    "has_platform": e.requirements.has_platform,
                    "accessible": e.requirements.accessible,
                }
                for e in result.evaluators
            ]

        if result.scalers:
            output["scalers"] = [
                {
                    "scaler_id": s.scaler_id,
                    "compute_resource_set_id": s.compute_resource_set_id,
                }
                for s in result.scalers
            ]

        if not output:
            return "No evaluators or scalers found matching the requirements."

        return json.dumps(output, indent=2, default=str)
    except Exception as e:
        logger.error("analyze_resources failed: %s", e)
        return f"Error: {e}"
