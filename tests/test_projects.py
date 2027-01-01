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

"""Tests for get_projects query_params pass-through."""

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import ansys.hps.mcp.tools.projects as projects_tools
from ansys.hps.mcp.tools.projects import delete_projects, get_projects


@pytest.fixture()
def mock_ctx():
    """Create a mock MCP context with a fake HPS client."""
    ctx = MagicMock()
    ctx.fastmcp._lifespan_result.client = MagicMock()
    return ctx


class TestGetProjectsQueryParams:
    """Verify that query_params are forwarded to JmsApi.get_projects."""

    def test_query_params_forwarded(self, mock_ctx):
        """Arbitrary query_params are merged into the API call."""
        mock_jms_cls = MagicMock()
        mock_jms_cls.return_value.get_projects.return_value = []

        original_jms_api = projects_tools.JmsApi
        projects_tools.JmsApi = mock_jms_cls
        try:
            get_projects(
                mock_ctx,
                query_params={
                    "name.icontains": "sim",
                    "sort": "-creation_time",
                    "limit": 10,
                    "active": True,
                },
            )
        finally:
            projects_tools.JmsApi = original_jms_api

        call_kwargs = mock_jms_cls.return_value.get_projects.call_args[1]
        assert call_kwargs["name.icontains"] == "sim"
        assert call_kwargs["sort"] == "-creation_time"
        assert call_kwargs["limit"] == 10
        assert call_kwargs["active"] is True

    def test_eval_status_requests_statistics(self, mock_ctx):
        """eval_status requests statistics and keeps them in restricted fields."""
        mock_jms_cls = MagicMock()
        mock_project = MagicMock()
        mock_project.statistics = {"eval_status": {"running": 1}}
        mock_jms_cls.return_value.get_projects.return_value = [mock_project]

        original_jms_api = projects_tools.JmsApi
        projects_tools.JmsApi = mock_jms_cls
        try:
            get_projects(mock_ctx, eval_status="running", query_params={"fields": "id,name"})
        finally:
            projects_tools.JmsApi = original_jms_api

        call_kwargs = mock_jms_cls.return_value.get_projects.call_args[1]
        assert call_kwargs["statistics"] is True
        assert call_kwargs["fields"] == ["id", "name", "statistics"]

    def test_filters_by_evaluation_status(self, mock_ctx):
        """Only projects with the requested evaluation status are returned."""
        mock_jms_cls = MagicMock()
        running = SimpleNamespace(statistics={"eval_status": {"running": 1}})
        complete = SimpleNamespace(statistics={"eval_status": {"completed": 1}})
        mock_jms_cls.return_value.get_projects.return_value = [running, complete]

        original_jms_api = projects_tools.JmsApi
        projects_tools.JmsApi = mock_jms_cls
        try:
            get_projects(mock_ctx, eval_status="running")
        finally:
            projects_tools.JmsApi = original_jms_api

        mock_jms_cls.return_value.get_projects.assert_called_once_with(statistics=True)


def test_delete_projects_reports_successes_and_failures(mock_ctx):
    """Deletion continues when one project cannot be deleted."""
    mock_jms_cls = MagicMock()
    api = mock_jms_cls.return_value
    api.get_project.side_effect = [MagicMock(), RuntimeError("not found")]

    original_jms_api = projects_tools.JmsApi
    projects_tools.JmsApi = mock_jms_cls
    try:
        result = delete_projects(mock_ctx, ["project-1", "project-2"])
    finally:
        projects_tools.JmsApi = original_jms_api

    assert "Deleted 1 project(s): project-1" in result
    assert "project-2: not found" in result
    api.delete_project.assert_called_once()
