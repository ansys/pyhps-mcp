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

"""Tests for operation status and monitor tools."""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from ansys.hps.mcp.tools._utils import CLIENT_NOT_CONNECTED
from ansys.hps.mcp.tools.status import get_operations, monitor_operation


@pytest.fixture()
def mock_ctx():
    """Create a mock MCP context with a fake HPS client."""
    ctx = MagicMock()
    ctx.fastmcp._lifespan_result.client = MagicMock()
    return ctx


class TestGetOperations:
    """Tests for get_operations."""

    @patch("ansys.hps.mcp.tools.status.JmsApi")
    def test_get_operations_filters_forwarded(self, mock_jms_cls, mock_ctx):
        """Filter, fields, and query params are passed through."""
        mock_jms_cls.return_value.get_operations.return_value = []

        get_operations(
            mock_ctx,
            finished=True,
            succeeded=False,
            limit=5,
            fields="id,status",
            query_params={"sort": "-start_time"},
        )

        call_kwargs = mock_jms_cls.return_value.get_operations.call_args[1]
        assert call_kwargs["finished"] is True
        assert call_kwargs["succeeded"] is False
        assert call_kwargs["limit"] == 5
        assert call_kwargs["fields"] == ["id", "status"]
        assert call_kwargs["sort"] == "-start_time"

    @patch("ansys.hps.mcp.tools.status.JmsApi")
    def test_get_single_operation_by_id(self, mock_jms_cls, mock_ctx):
        """operation_id routes to get_operation and returns JSON."""
        mock_jms_cls.return_value.get_operation.return_value = SimpleNamespace(
            id="op-123",
            finished=False,
            status="running",
        )

        result = get_operations(mock_ctx, operation_id="op-123")
        data = json.loads(result)

        assert data["id"] == "op-123"
        assert data["status"] == "running"
        mock_jms_cls.return_value.get_operation.assert_called_once_with(id="op-123")
        mock_jms_cls.return_value.get_operations.assert_not_called()

    def test_get_operations_requires_client(self):
        """Return a clear error when no connected client exists."""
        ctx = MagicMock()
        ctx.fastmcp._lifespan_result.client = None
        assert get_operations(ctx) == CLIENT_NOT_CONNECTED


class TestMonitorOperation:
    """Tests for monitor_operation."""

    @patch("ansys.hps.mcp.tools.status.JmsApi")
    def test_monitor_operation_forwards_parameters(self, mock_jms_cls, mock_ctx):
        """Polling controls are passed to JmsApi.monitor_operation."""
        mock_jms_cls.return_value.monitor_operation.return_value = SimpleNamespace(
            id="op-1",
            finished=True,
            succeeded=True,
            status="done",
        )

        result = monitor_operation(
            mock_ctx,
            operation_id="op-1",
            max_interval_seconds=2.5,
            timeout_seconds=30.0,
        )
        data = json.loads(result)

        assert data["id"] == "op-1"
        assert data["finished"] is True
        mock_jms_cls.return_value.monitor_operation.assert_called_once_with(
            operation_id="op-1",
            max_value=2.5,
            max_time=30.0,
        )

    def test_monitor_operation_rejects_non_positive_intervals(self, mock_ctx):
        """Invalid polling intervals are rejected before API call."""
        assert (
            monitor_operation(mock_ctx, operation_id="op-1", max_interval_seconds=0.0)
            == "max_interval_seconds must be > 0."
        )
        assert (
            monitor_operation(mock_ctx, operation_id="op-1", timeout_seconds=0.0)
            == "timeout_seconds must be > 0 when provided."
        )
