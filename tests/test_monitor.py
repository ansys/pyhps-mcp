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

"""Tests for HPS monitor tools."""

import json
import ssl
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import ansys.hps.mcp.tools.monitor as monitor_tools
from ansys.hps.mcp.tools.monitor import (
    get_monitor_build_info,
    get_task_logs,
    list_monitor_topics,
)


@pytest.fixture()
def mock_ctx():
    """Create a context with an authenticated HPS client."""
    ctx = MagicMock()
    ctx.fastmcp._lifespan_result.client = MagicMock()
    return ctx


@pytest.mark.parametrize(
    ("verify", "expected"),
    [
        (True, {"cert_reqs": ssl.CERT_REQUIRED}),
        (None, {"cert_reqs": ssl.CERT_REQUIRED}),
        (False, {"cert_reqs": ssl.CERT_NONE}),
        ("corporate-ca.pem", {"cert_reqs": ssl.CERT_REQUIRED, "ca_certs": "corporate-ca.pem"}),
    ],
)
def test_get_monitor_inherits_client_tls_policy(mock_ctx, verify, expected):
    """WebSocket options preserve the connected client's TLS policy."""
    client = SimpleNamespace(verify=verify)
    mock_ctx.fastmcp._lifespan_result.client = client

    api = monitor_tools._get_monitor(mock_ctx)

    assert api.client is client
    assert api.ws_connection_options == {"sslopt": expected}


def test_monitor_tools_report_disconnected_client():
    """Monitor tools use the standard disconnected-client response."""
    ctx = MagicMock()
    ctx.fastmcp._lifespan_result.client = None

    assert monitor_tools._get_monitor(ctx) is None
    expected = "HPS client not connected. Check configuration and credentials."
    assert get_monitor_build_info(ctx) == expected
    assert list_monitor_topics(ctx) == expected


def test_get_monitor_build_info_serializes_payload(mock_ctx):
    """Build information is returned as JSON."""
    api = MagicMock()
    api.get_build_info.return_value.payload = {"version": "1.2"}
    original = monitor_tools.MonitorApi
    monitor_tools.MonitorApi = MagicMock(return_value=api)
    try:
        result = json.loads(get_monitor_build_info(mock_ctx))
    finally:
        monitor_tools.MonitorApi = original

    assert result == {"version": "1.2"}


def test_list_monitor_topics_forwards_filter_options(mock_ctx):
    """Topic filtering options are passed to the PyHPS monitor API."""
    api = MagicMock()
    api.list_topics.return_value = {"client_type": ["ansys.rep.jms"]}
    original = monitor_tools.MonitorApi
    monitor_tools.MonitorApi = MagicMock(return_value=api)
    try:
        result = json.loads(list_monitor_topics(mock_ctx, limit=25, include_noisy=True))
    finally:
        monitor_tools.MonitorApi = original

    assert result == {"client_type": ["ansys.rep.jms"]}
    api.list_topics.assert_called_once_with(limit=25, exclude_noisy=False)


def test_get_task_logs_collects_bounded_messages(mock_ctx):
    """Task log collection forwards task filters and message limits."""
    api = MagicMock()
    api.stream_task_logs.return_value = iter([{"message": "started"}])
    original = monitor_tools.MonitorApi
    monitor_tools.MonitorApi = MagicMock(return_value=api)
    try:
        result = json.loads(
            get_task_logs(
                mock_ctx,
                task_id="task-1",
                file_path="console_output.txt",
                backlog=5,
                max_messages=1,
            )
        )
    finally:
        monitor_tools.MonitorApi = original

    assert result == [{"message": "started"}]
    api.stream_task_logs.assert_called_once_with(
        "task-1",
        file_path="console_output.txt",
        backlog=5,
        max_messages=1,
    )
