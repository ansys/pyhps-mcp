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

    def test_eval_status_forces_fields_all(self, mock_ctx):
        """eval_status overrides fields to 'all' even if query_params sets it."""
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
        assert call_kwargs["fields"] == "all"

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

        mock_jms_cls.return_value.get_projects.assert_called_once_with(fields="all")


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
