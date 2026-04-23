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

from ansys.hps.mcp.tools.task_definition_templates import get_task_definition_templates


@pytest.fixture()
def mock_ctx():
    """Create a mock MCP context with a fake HPS client."""
    ctx = MagicMock()
    ctx.fastmcp._lifespan_result.client = MagicMock()
    return ctx


class TestGetTaskDefinitionTemplates:
    """Verify that query_params are forwarded to JmsApi.get_projects."""

    @patch("ansys.hps.mcp.tools.templates.JmsApi")
    def test_query_params_forwarded(self, mock_jms_cls, mock_ctx):
        """Arbitrary query_params are merged into the API call."""
        mock_jms_cls.return_value.get_task_definition_templates.return_value = []

        get_task_definition_templates(
            mock_ctx,
            query_params={
                "name.icontains": "sim",
                "sort": "-creation_time",
                "limit": 10,
                "active": True,
            },
        )

        call_kwargs = mock_jms_cls.return_value.get_task_definition_templates.call_args[1]
        assert call_kwargs["name.icontains"] == "sim"
        assert call_kwargs["sort"] == "-creation_time"
        assert call_kwargs["limit"] == 10
        assert call_kwargs["active"] is True
