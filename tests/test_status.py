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

    def test_monitor_operation_forwards_parameters(self, mock_ctx):
        """Polling controls are passed to the DCS monitor wait API."""
        mock_ctx.fastmcp._lifespan_result.client.data_transfer_api.wait_for.return_value = [
            SimpleNamespace(
                model_dump=lambda mode="json": {
                    "id": "op-1",
                    "state": "Succeeded",
                }
            )
        ]

        result = monitor_operation(
            mock_ctx,
            operation_id="op-1",
            max_interval_seconds=2.5,
            timeout_seconds=30.0,
        )
        data = json.loads(result)

        assert data["id"] == "op-1"
        assert data["finished"] is True
        assert data["succeeded"] is True
        assert data["status"] == "succeeded"
        mock_ctx.fastmcp._lifespan_result.client.data_transfer_api.wait_for.assert_called_once_with(
            operation_ids=["op-1"],
            timeout=30.0,
            cap=2.5,
        )

    def test_monitor_operation_returns_error_when_monitor_returns_nothing(self, mock_ctx):
        """An empty monitor response returns a clear error."""
        mock_ctx.fastmcp._lifespan_result.client.data_transfer_api.wait_for.return_value = []

        result = monitor_operation(
            mock_ctx,
            operation_id="op-1",
        )

        assert result == "Error: No operation returned for id 'op-1'."

    def test_monitor_operation_supports_non_succeeded_terminal_states(self, mock_ctx):
        """Derived compatibility fields are added for non-success states."""
        mock_ctx.fastmcp._lifespan_result.client.data_transfer_api.wait_for.return_value = [
            SimpleNamespace(
                model_dump=lambda mode="json": {
                    "id": "op-2",
                    "state": "Failed",
                }
            )
        ]

        result = monitor_operation(
            mock_ctx,
            operation_id="op-2",
        )
        data = json.loads(result)

        assert data["finished"] is True
        assert data["succeeded"] is False
        assert data["status"] == "failed"

    def test_monitor_operation_handles_state_casing(self, mock_ctx):
        """Known state matching is case-insensitive."""
        mock_ctx.fastmcp._lifespan_result.client.data_transfer_api.wait_for.return_value = [
            SimpleNamespace(
                model_dump=lambda mode="json": {
                    "id": "op-3",
                    "state": "FAILED",
                }
            )
        ]

        result = monitor_operation(mock_ctx, operation_id="op-3")
        data = json.loads(result)

        assert data["finished"] is True
        assert data["succeeded"] is False
        assert data["status"] == "failed"

    def test_monitor_operation_marks_non_terminal_states_unfinished(self, mock_ctx):
        """Non-terminal monitor states stay unfinished."""
        mock_ctx.fastmcp._lifespan_result.client.data_transfer_api.wait_for.return_value = [
            SimpleNamespace(
                model_dump=lambda mode="json": {
                    "id": "op-4",
                    "state": "running",
                }
            )
        ]

        result = monitor_operation(mock_ctx, operation_id="op-4")
        data = json.loads(result)

        assert data["finished"] is False
        assert data["succeeded"] is False
        assert data["status"] == "running"

    def test_monitor_operation_falls_back_to_fmt_for_non_pydantic_objects(self, mock_ctx):
        """Objects without model_dump are serialized through fmt()."""
        mock_ctx.fastmcp._lifespan_result.client.data_transfer_api.wait_for.return_value = [
            SimpleNamespace(
                id="op-1",
                finished=True,
                succeeded=True,
                status="done",
            )
        ]

        result = monitor_operation(mock_ctx, operation_id="op-1")
        data = json.loads(result)
        assert data["id"] == "op-1"
        assert data["status"] == "done"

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
