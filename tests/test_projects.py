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

"""Tests for get_projects query_params pass-through."""

from unittest.mock import MagicMock, patch

import pytest

from ansys.hps.mcp.tools.projects import get_projects


@pytest.fixture()
def mock_ctx():
    """Create a mock MCP context with a fake HPS client."""
    ctx = MagicMock()
    ctx.fastmcp._lifespan_result.client = MagicMock()
    return ctx


class TestGetProjectsQueryParams:
    """Verify that query_params are forwarded to JmsApi.get_projects."""

    @patch("ansys.hps.mcp.tools.projects.JmsApi")
    def test_query_params_forwarded(self, mock_jms_cls, mock_ctx):
        """Arbitrary query_params are merged into the API call."""
        mock_jms_cls.return_value.get_projects.return_value = []

        get_projects(
            mock_ctx,
            query_params={
                "name.icontains": "sim",
                "sort": "-creation_time",
                "limit": 10,
                "active": True,
            },
        )

        call_kwargs = mock_jms_cls.return_value.get_projects.call_args[1]
        assert call_kwargs["name.icontains"] == "sim"
        assert call_kwargs["sort"] == "-creation_time"
        assert call_kwargs["limit"] == 10
        assert call_kwargs["active"] is True

    @patch("ansys.hps.mcp.tools.projects.JmsApi")
    def test_eval_status_forces_fields_all(self, mock_jms_cls, mock_ctx):
        """eval_status overrides fields to 'all' even if query_params sets it."""
        mock_project = MagicMock()
        mock_project.statistics = {"eval_status": {"running": 1}}
        mock_jms_cls.return_value.get_projects.return_value = [mock_project]

        get_projects(mock_ctx, eval_status="running", query_params={"fields": "id,name"})

        call_kwargs = mock_jms_cls.return_value.get_projects.call_args[1]
        assert call_kwargs["fields"] == "all"

    @patch("ansys.hps.mcp.tools.projects.JmsApi")
    def test_default_limit_applied(self, mock_jms_cls, mock_ctx):
        """Default limit of 50 is used when query_params omits it."""
        mock_jms_cls.return_value.get_projects.return_value = []

        get_projects(mock_ctx)

        call_kwargs = mock_jms_cls.return_value.get_projects.call_args[1]
        assert call_kwargs["limit"] == 50
