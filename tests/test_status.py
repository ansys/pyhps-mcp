# Copyright (C) 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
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

"""Tests for the HPS status tool."""

from unittest.mock import MagicMock

import pytest

import ansys.hps.mcp.tools.status as status_tools
from ansys.hps.mcp.tools.status import get_hps_status


@pytest.fixture()
def mock_ctx():
    """Create a mock MCP context with a fake HPS client."""
    ctx = MagicMock()
    client = ctx.fastmcp._lifespan_result.client
    client.url = "https://hps.example"
    client.username = "test-user"
    client.auth_url = "https://hps.example/auth/realms/test"
    client.verify = True
    return ctx


def test_get_hps_status_reports_healthy_services(mock_ctx):
    """Status output includes service versions, build dates, and resource counts."""
    mock_jms_api = MagicMock()
    mock_jms_api.return_value.get_api_info.return_value = {
        "build": {"version": "1.2", "timestamp": "2026-01-01"}
    }
    mock_jms_api.return_value.get_projects.return_value = ["project-1"]

    mock_rms_api = MagicMock()
    mock_rms_api.return_value.get_api_info.return_value = {
        "build": {"version": "2.3", "timestamp": "2026-01-02"}
    }
    mock_rms_api.return_value.get_evaluators_count.return_value = 2

    mock_ctx.fastmcp._lifespan_result.client.session.get.return_value.json.return_value = {
        "build_info": {"version": "3.4", "timestamp": "2026-01-03"},
        "ready": True,
    }
    mock_auth = MagicMock()
    mock_auth.return_value.ok = True
    mock_auth.return_value.json.return_value = {"realm": "test"}

    original_jms_api = status_tools.JmsApi
    original_rms_api = status_tools.RmsApi
    original_get = status_tools.requests.get
    status_tools.JmsApi = mock_jms_api
    status_tools.RmsApi = mock_rms_api
    status_tools.requests.get = mock_auth
    try:
        result = get_hps_status(mock_ctx)
    finally:
        status_tools.JmsApi = original_jms_api
        status_tools.RmsApi = original_rms_api
        status_tools.requests.get = original_get

    assert "JMS  ✓  version=1.2  build_date=2026-01-01  projects=1" in result
    assert "RMS  ✓  version=2.3  build_date=2026-01-02  evaluators=2" in result
    assert "DTS  ✓  version=3.4  build_date=2026-01-03  ready" in result
    assert "Auth ✓  Keycloak realm 'test' is reachable" in result
