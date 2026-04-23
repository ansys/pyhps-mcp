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
from ansys.hps.mcp.tools._utils import get_client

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

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    platform : str, optional
        Filter by platform (``"linux"`` or ``"windows"``).
    query_params : dict, optional
        Additional query parameters forwarded to ``RmsApi.get_evaluators()``.
        Make sure to use offset and limit for pagination.

    Returns
    -------
    str
        JSON array of evaluators with id, name, host_name, and platform.

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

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
    software_version: Optional[str] = None,
    num_cores: Optional[int] = None,
    platform: Optional[str] = None,
    memory: Optional[int] = None,
) -> str:
    """Check if resource and software requirements can be met by available evaluators.

    Calls the RMS ``analyze`` endpoint to match requirements against
    registered evaluators and scalers.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    software_name : str, optional
        Required software name (e.g. ``"Fluent"``, ``"MAPDL"``).
    software_version : str, optional
        Required software version (e.g. ``"2024 R2"``).
    num_cores : int, optional
        Number of CPU cores needed.
    platform : str, optional
        Required platform (``"linux"`` or ``"windows"``).
    memory : int, optional
        Required memory in bytes.

    Returns
    -------
    str
        Summary of matching evaluators and scalers, plus analytics
        counts if available.

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

    try:
        sw_reqs = None
        if software_name:
            sw_reqs = [
                AnalyzeRequiredSoftware(
                    name=software_name,
                    version=software_version,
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
