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

"""Tests for evaluator tools."""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import ansys.hps.mcp.tools.evaluators as evaluators_tools
from ansys.hps.mcp.tools.evaluators import analyze_resources, get_evaluators


@pytest.fixture()
def mock_ctx():
    """Create a mock MCP context with a fake HPS client."""
    ctx = MagicMock()
    ctx.fastmcp._lifespan_result.client = MagicMock()
    return ctx


def test_get_evaluators_returns_matching_evaluators(mock_ctx):
    """Evaluator details and platform filters are passed through to RMS."""
    mock_rms_api = MagicMock()
    mock_rms_api.return_value.get_evaluators.return_value = [
        SimpleNamespace(
            id="evaluator-1",
            name="linux-worker",
            host_name="worker.example",
            platform="linux",
            username="hps",
        )
    ]

    original_rms_api = evaluators_tools.RmsApi
    evaluators_tools.RmsApi = mock_rms_api
    try:
        result = json.loads(get_evaluators(mock_ctx, platform="linux", query_params={"limit": 1}))
    finally:
        evaluators_tools.RmsApi = original_rms_api

    assert result == [
        {
            "id": "evaluator-1",
            "name": "linux-worker",
            "host_name": "worker.example",
            "platform": "linux",
            "username": "hps",
        }
    ]
    mock_rms_api.return_value.get_evaluators.assert_called_once_with(limit=1, platform="linux")


def test_analyze_resources_reports_no_matches(mock_ctx):
    """Resource analysis reports clearly when no evaluator or scaler matches."""
    mock_rms_api = MagicMock()
    mock_rms_api.return_value.analyze.return_value = SimpleNamespace(
        analytics=None,
        evaluators=[],
        scalers=[],
    )

    original_rms_api = evaluators_tools.RmsApi
    evaluators_tools.RmsApi = mock_rms_api
    try:
        result = analyze_resources(mock_ctx, software_name="Fluent", num_cores=4)
    finally:
        evaluators_tools.RmsApi = original_rms_api

    assert result == "No evaluators or scalers found matching the requirements."
    mock_rms_api.return_value.analyze.assert_called_once()


def test_analyze_resources_formats_matches_and_forwards_requirements(mock_ctx, monkeypatch):
    api = MagicMock()
    api.analyze.return_value = SimpleNamespace(
        analytics=SimpleNamespace(
            number_matching=3,
            number_assignable=2,
            number_accessible=1,
            number_accessible_assignable_and_matching=1,
        ),
        evaluators=[
            SimpleNamespace(
                evaluator_id="evaluator-1",
                requirements=SimpleNamespace(
                    has_applications=True,
                    has_hardware=True,
                    has_platform=True,
                    accessible=True,
                ),
            )
        ],
        scalers=[SimpleNamespace(scaler_id="scaler-1", compute_resource_set_id="set-1")],
    )
    monkeypatch.setattr(evaluators_tools, "RmsApi", MagicMock(return_value=api))

    result = json.loads(
        analyze_resources(
            mock_ctx,
            software_name="Fluent",
            version="2026 R1",
            num_cores=8,
            platform="linux",
            memory=32,
        )
    )

    assert result["analytics"] == {
        "matching": 3,
        "assignable": 2,
        "accessible": 1,
        "ready": 1,
    }
    assert result["evaluators"][0]["evaluator_id"] == "evaluator-1"
    assert result["scalers"] == [{"scaler_id": "scaler-1", "compute_resource_set_id": "set-1"}]
    requirements = api.analyze.call_args.args[0]
    assert requirements.software_requirements[0].name == "Fluent"
    assert requirements.resource_requirements.num_cores == 8
    assert requirements.resource_requirements.platform == "linux"
