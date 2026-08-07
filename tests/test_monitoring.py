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

"""Tests for monitoring tools."""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from ansys.hps.mcp.tools.monitoring import (
    get_scheduler_job_status,
    get_service_logs,
    get_task_host_resources,
    get_task_logs,
    get_task_process_tree,
    get_task_snapshot,
    list_monitor_topics,
    monitor_task_convergence,
    why_task_pending,
)


@pytest.fixture()
def mock_ctx():
    """Create a mock MCP context with a fake HPS client."""
    ctx = MagicMock()
    ctx.fastmcp._lifespan_result.client = MagicMock()
    return ctx


@pytest.fixture()
def mock_monitor():
    """A pre-configured mock MonitorApi instance."""
    m = MagicMock()
    m.list_topics.return_value = []
    m.stream_task_host_resources.return_value = iter([])
    m.stream_scheduler_job_status.return_value = iter([])
    m.stream_service_logs.return_value = iter([])
    m.resolve_project_id_for_task.return_value = "proj-1"
    return m


# ---------------------------------------------------------------------------
# list_monitor_topics
# ---------------------------------------------------------------------------


class TestListMonitorTopics:
    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    def test_returns_json(self, mock_make_monitor, mock_ctx, mock_monitor):
        mock_make_monitor.return_value = mock_monitor
        mock_monitor.list_topics.return_value = [{"key": "task_id", "value": "t1"}]

        result = list_monitor_topics(mock_ctx)

        parsed = json.loads(result)
        assert isinstance(parsed, list)
        assert parsed[0]["key"] == "task_id"

    @patch("ansys.hps.mcp.tools.monitoring.get_client")
    def test_no_client(self, mock_get_client, mock_ctx):
        mock_get_client.return_value = None
        result = list_monitor_topics(mock_ctx)
        assert "not connected" in result.lower()


# ---------------------------------------------------------------------------
# get_task_logs
# ---------------------------------------------------------------------------


class TestGetTaskLogs:
    @patch("ansys.hps.mcp.tools.monitoring._stream_logs")
    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    def test_returns_log_lines(self, mock_make_monitor, mock_stream_logs, mock_ctx, mock_monitor):
        mock_make_monitor.return_value = mock_monitor
        mock_stream_logs.return_value = iter([{"time": "t1", "message": "step 1 residual=0.1"}])

        result = get_task_logs(mock_ctx, task_id="t-1", lines=50)

        parsed = json.loads(result)
        assert len(parsed) == 1
        assert "residual" in parsed[0]["message"]

    @patch("ansys.hps.mcp.tools.monitoring._stream_logs")
    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    def test_passes_file_path(self, mock_make_monitor, mock_stream_logs, mock_ctx, mock_monitor):
        mock_make_monitor.return_value = mock_monitor
        mock_stream_logs.return_value = iter([])

        get_task_logs(mock_ctx, task_id="t-1", file_path="output.log", lines=25)

        mock_stream_logs.assert_called_once_with(
            mock_monitor, "t-1", backlog=25, max_messages=25, file_path="output.log"
        )

    @patch("ansys.hps.mcp.tools.monitoring.get_client")
    def test_no_client(self, mock_get_client, mock_ctx):
        mock_get_client.return_value = None
        result = get_task_logs(mock_ctx, task_id="t-1")
        assert "not connected" in result.lower()


# ---------------------------------------------------------------------------
# get_task_host_resources
# ---------------------------------------------------------------------------


class TestGetTaskHostResources:
    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    def test_resolves_project_and_streams(self, mock_make_monitor, mock_ctx, mock_monitor):
        mock_make_monitor.return_value = mock_monitor
        mock_monitor.stream_task_host_resources.return_value = iter([{"cpu": 55.0}])

        result = get_task_host_resources(mock_ctx, task_id="t-2", samples=3)

        mock_monitor.resolve_project_id_for_task.assert_called_once_with(task_id="t-2")
        parsed = json.loads(result)
        assert parsed[0]["cpu"] == 55.0

    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    def test_passes_sample_count(self, mock_make_monitor, mock_ctx, mock_monitor):
        mock_make_monitor.return_value = mock_monitor
        mock_monitor.stream_task_host_resources.return_value = iter([])

        get_task_host_resources(mock_ctx, task_id="t-2", samples=7)

        call_kwargs = mock_monitor.stream_task_host_resources.call_args[1]
        assert call_kwargs["backlog"] == 7
        assert call_kwargs["max_messages"] == 7


# ---------------------------------------------------------------------------
# get_task_process_tree
# ---------------------------------------------------------------------------


class TestGetTaskProcessTree:
    @patch("ansys.hps.mcp.tools.monitoring._stream_process_tree")
    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    def test_requests_single_snapshot(
        self, mock_make_monitor, mock_stream_pt, mock_ctx, mock_monitor
    ):
        mock_make_monitor.return_value = mock_monitor
        mock_stream_pt.return_value = iter([{"processes": []}])

        result = get_task_process_tree(mock_ctx, task_id="t-3")

        mock_stream_pt.assert_called_once_with(mock_monitor, "t-3", backlog=1, max_messages=1)
        parsed = json.loads(result)
        assert isinstance(parsed, list)


# ---------------------------------------------------------------------------
# get_task_snapshot (async)
# ---------------------------------------------------------------------------


class TestGetTaskSnapshot:
    @pytest.mark.asyncio
    @patch("ansys.hps.mcp.tools.monitoring._stream_process_tree")
    @patch("ansys.hps.mcp.tools.monitoring._stream_logs")
    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    async def test_combined_output(
        self, mock_make_monitor, mock_stream_logs, mock_stream_pt, mock_ctx, mock_monitor
    ):
        mock_make_monitor.return_value = mock_monitor
        mock_stream_logs.return_value = iter([{"time": "t1", "message": "log"}])
        mock_monitor.stream_task_host_resources.return_value = iter([{"cpu": 10.0}])
        mock_stream_pt.return_value = iter([{"proc": "solver"}])

        result = await get_task_snapshot(mock_ctx, task_id="t-4")

        parsed = json.loads(result)
        assert parsed["task_id"] == "t-4"
        assert parsed["logs"] == [{"time": "t1", "message": "log"}]
        assert parsed["resources"] == [{"cpu": 10.0}]
        assert parsed["processes"] == [{"proc": "solver"}]

    @pytest.mark.asyncio
    @patch("ansys.hps.mcp.tools.monitoring.get_client")
    async def test_no_client(self, mock_get_client, mock_ctx):
        mock_get_client.return_value = None
        result = await get_task_snapshot(mock_ctx, task_id="t-4")
        assert "not connected" in result.lower()


# ---------------------------------------------------------------------------
# get_scheduler_job_status
# ---------------------------------------------------------------------------


class TestGetSchedulerJobStatus:
    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    def test_returns_messages(self, mock_make_monitor, mock_ctx, mock_monitor):
        mock_make_monitor.return_value = mock_monitor
        mock_monitor.stream_scheduler_job_status.return_value = iter(
            [{"running": 3, "pending": 1}]
        )

        result = get_scheduler_job_status(mock_ctx, task_definition_id="td-1", samples=5)

        call_kwargs = mock_monitor.stream_scheduler_job_status.call_args[1]
        assert call_kwargs["task_definition_id"] == "td-1"
        assert call_kwargs["backlog"] == 5
        parsed = json.loads(result)
        assert parsed[0]["running"] == 3


# ---------------------------------------------------------------------------
# get_service_logs
# ---------------------------------------------------------------------------


class TestGetServiceLogs:
    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    def test_known_service(self, mock_make_monitor, mock_ctx, mock_monitor):
        mock_make_monitor.return_value = mock_monitor
        mock_monitor.stream_service_logs.return_value = iter([{"msg": "started"}])

        result = get_service_logs(mock_ctx, service="jms", lines=20)

        assert mock_monitor.stream_service_logs.called
        parsed = json.loads(result)
        assert parsed[0]["msg"] == "started"

    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    def test_unknown_service_returns_error(self, mock_make_monitor, mock_ctx, mock_monitor):
        mock_make_monitor.return_value = mock_monitor

        result = get_service_logs(mock_ctx, service="unknown_svc")

        assert "Unknown service" in result
        mock_monitor.stream_service_logs.assert_not_called()


# ---------------------------------------------------------------------------
# monitor_task_convergence (async)
# ---------------------------------------------------------------------------


class TestMonitorTaskConvergence:
    @pytest.mark.asyncio
    @patch("ansys.hps.mcp.tools.monitoring._stream_logs")
    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    async def test_follows_to_completion(
        self, mock_make_monitor, mock_stream_logs, mock_ctx, mock_monitor
    ):
        mock_make_monitor.return_value = mock_monitor
        lines = [{"time": f"t{i}", "message": f"iter {i}"} for i in range(3)]
        mock_stream_logs.return_value = iter(lines)

        result = await monitor_task_convergence(mock_ctx, task_id="t-5")

        mock_stream_logs.assert_called_once_with(
            mock_monitor, "t-5", backlog=0, max_messages=5000, file_path=None
        )
        parsed = json.loads(result)
        assert len(parsed) == 3

    @pytest.mark.asyncio
    @patch("ansys.hps.mcp.tools.monitoring._stream_logs")
    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    async def test_file_path_forwarded(
        self, mock_make_monitor, mock_stream_logs, mock_ctx, mock_monitor
    ):
        mock_make_monitor.return_value = mock_monitor
        mock_stream_logs.return_value = iter([])

        await monitor_task_convergence(mock_ctx, task_id="t-5", file_path="solver.log")

        mock_stream_logs.assert_called_once_with(
            mock_monitor, "t-5", backlog=0, max_messages=5000, file_path="solver.log"
        )


# ---------------------------------------------------------------------------
# why_task_pending
# ---------------------------------------------------------------------------


def _make_task(task_id="task-1", status="pending", td_id="td-1"):
    t = MagicMock()
    t.id = task_id
    t.eval_status = status
    t.task_definition_id = td_id
    return t


def _make_task_def(td_id="td-1", name="Fluent run", num_cores=8, sw_name="ansys-fluent"):
    td = MagicMock()
    td.id = td_id
    td.name = name
    sw = MagicMock()
    sw.name = sw_name
    sw.version = "2024R1"
    td.software_requirements = [sw]
    rr = MagicMock()
    rr.num_cores = num_cores
    rr.platform = "linux"
    rr.memory = None
    rr.disk_space = None
    td.resource_requirements = rr
    return td


def _make_analytics(matching=5, accessible=3, assignable=2, ready=1):
    a = MagicMock()
    a.number_matching = matching
    a.number_accessible = accessible
    a.number_assignable = assignable
    a.number_accessible_assignable_and_matching = ready
    return a


class TestWhyTaskPending:
    @patch("ansys.hps.mcp.tools.monitoring.get_client")
    def test_no_client(self, mock_get_client, mock_ctx):
        mock_get_client.return_value = None
        result = why_task_pending(mock_ctx, "task-1", "proj-1")
        assert "not connected" in result.lower()

    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    @patch("ansys.hps.mcp.tools.monitoring.RmsApi")
    @patch("ansys.hps.mcp.tools.monitoring.ProjectApi")
    def test_task_not_found(self, mock_proj_cls, mock_rms_cls, mock_make_monitor, mock_ctx):
        mock_proj_cls.return_value.get_tasks.return_value = []

        result = why_task_pending(mock_ctx, "missing-task", "proj-1")

        assert "not found" in result.lower()

    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    @patch("ansys.hps.mcp.tools.monitoring.RmsApi")
    @patch("ansys.hps.mcp.tools.monitoring.ProjectApi")
    def test_task_def_not_found(self, mock_proj_cls, mock_rms_cls, mock_make_monitor, mock_ctx):
        proj_api = mock_proj_cls.return_value
        proj_api.get_tasks.return_value = [_make_task()]
        proj_api.get_task_definitions.return_value = []

        result = why_task_pending(mock_ctx, "task-1", "proj-1")

        parsed = json.loads(result)
        assert "error" in parsed
        assert "not found" in parsed["error"].lower()

    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    @patch("ansys.hps.mcp.tools.monitoring.RmsApi")
    @patch("ansys.hps.mcp.tools.monitoring.ProjectApi")
    def test_no_matching_evaluators(self, mock_proj_cls, mock_rms_cls, mock_make_monitor, mock_ctx):
        proj_api = mock_proj_cls.return_value
        proj_api.get_tasks.return_value = [_make_task()]
        proj_api.get_task_definitions.return_value = [_make_task_def()]

        analysis = MagicMock()
        analysis.analytics = _make_analytics(matching=0, accessible=0, assignable=0, ready=0)
        analysis.evaluators = []
        analysis.scalers = []
        mock_rms_cls.return_value.analyze.return_value = analysis

        mock_monitor = MagicMock()
        mock_monitor.stream_scheduler_job_status.return_value = iter([])
        mock_make_monitor.return_value = mock_monitor

        result = why_task_pending(mock_ctx, "task-1", "proj-1")

        parsed = json.loads(result)
        verdict = parsed["rms_analysis"]["verdict"].lower()
        assert "no evaluators" in verdict

    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    @patch("ansys.hps.mcp.tools.monitoring.RmsApi")
    @patch("ansys.hps.mcp.tools.monitoring.ProjectApi")
    def test_evaluators_not_accessible(
        self, mock_proj_cls, mock_rms_cls, mock_make_monitor, mock_ctx
    ):
        proj_api = mock_proj_cls.return_value
        proj_api.get_tasks.return_value = [_make_task()]
        proj_api.get_task_definitions.return_value = [_make_task_def()]

        analysis = MagicMock()
        analysis.analytics = _make_analytics(matching=3, accessible=0, assignable=0, ready=0)
        analysis.evaluators = []
        analysis.scalers = []
        mock_rms_cls.return_value.analyze.return_value = analysis

        mock_monitor = MagicMock()
        mock_monitor.stream_scheduler_job_status.return_value = iter([])
        mock_make_monitor.return_value = mock_monitor

        result = why_task_pending(mock_ctx, "task-1", "proj-1")

        parsed = json.loads(result)
        verdict = parsed["rms_analysis"]["verdict"].lower()
        assert "accessible" in verdict

    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    @patch("ansys.hps.mcp.tools.monitoring.RmsApi")
    @patch("ansys.hps.mcp.tools.monitoring.ProjectApi")
    def test_evaluators_all_busy(self, mock_proj_cls, mock_rms_cls, mock_make_monitor, mock_ctx):
        proj_api = mock_proj_cls.return_value
        proj_api.get_tasks.return_value = [_make_task()]
        proj_api.get_task_definitions.return_value = [_make_task_def()]

        analysis = MagicMock()
        analysis.analytics = _make_analytics(matching=3, accessible=3, assignable=0, ready=0)
        analysis.evaluators = []
        analysis.scalers = []
        mock_rms_cls.return_value.analyze.return_value = analysis

        mock_monitor = MagicMock()
        mock_monitor.stream_scheduler_job_status.return_value = iter([])
        mock_make_monitor.return_value = mock_monitor

        result = why_task_pending(mock_ctx, "task-1", "proj-1")

        parsed = json.loads(result)
        verdict = parsed["rms_analysis"]["verdict"].lower()
        assert "busy" in verdict

    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    @patch("ansys.hps.mcp.tools.monitoring.RmsApi")
    @patch("ansys.hps.mcp.tools.monitoring.ProjectApi")
    def test_ready_evaluator_verdict(self, mock_proj_cls, mock_rms_cls, mock_make_monitor, mock_ctx):
        proj_api = mock_proj_cls.return_value
        proj_api.get_tasks.return_value = [_make_task()]
        proj_api.get_task_definitions.return_value = [_make_task_def()]

        analysis = MagicMock()
        analysis.analytics = _make_analytics(matching=2, accessible=2, assignable=2, ready=2)
        analysis.evaluators = []
        analysis.scalers = []
        mock_rms_cls.return_value.analyze.return_value = analysis

        mock_monitor = MagicMock()
        mock_monitor.stream_scheduler_job_status.return_value = iter([])
        mock_make_monitor.return_value = mock_monitor

        result = why_task_pending(mock_ctx, "task-1", "proj-1")

        parsed = json.loads(result)
        verdict = parsed["rms_analysis"]["verdict"].lower()
        assert "ready" in verdict or "picked up" in verdict

    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    @patch("ansys.hps.mcp.tools.monitoring.RmsApi")
    @patch("ansys.hps.mcp.tools.monitoring.ProjectApi")
    def test_no_scheduler_data_skips_crs(
        self, mock_proj_cls, mock_rms_cls, mock_make_monitor, mock_ctx
    ):
        """When scheduler returns no messages, CRS busyness step is skipped."""
        proj_api = mock_proj_cls.return_value
        proj_api.get_tasks.return_value = [_make_task()]
        proj_api.get_task_definitions.return_value = [_make_task_def()]

        analysis = MagicMock()
        analysis.analytics = _make_analytics()
        analysis.evaluators = []
        analysis.scalers = []
        mock_rms_cls.return_value.analyze.return_value = analysis

        mock_monitor = MagicMock()
        mock_monitor.stream_scheduler_job_status.return_value = iter([])
        mock_make_monitor.return_value = mock_monitor

        result = why_task_pending(mock_ctx, "task-1", "proj-1")

        parsed = json.loads(result)
        assert "crs_busyness" not in parsed
        assert "alternative_crs" not in parsed

    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    @patch("ansys.hps.mcp.tools.monitoring.RmsApi")
    @patch("ansys.hps.mcp.tools.monitoring.ProjectApi")
    def test_scheduler_data_triggers_crs_check(
        self, mock_proj_cls, mock_rms_cls, mock_make_monitor, mock_ctx
    ):
        """When scheduler has messages, CRS busyness is fetched for matched scalers."""
        proj_api = mock_proj_cls.return_value
        proj_api.get_tasks.return_value = [_make_task()]
        proj_api.get_task_definitions.return_value = [_make_task_def()]

        scaler = MagicMock()
        scaler.compute_resource_set_id = "crs-1"
        analysis = MagicMock()
        analysis.analytics = _make_analytics()
        analysis.evaluators = []
        analysis.scalers = [scaler]
        rms_api = mock_rms_cls.return_value
        rms_api.analyze.return_value = analysis

        # ClusterInfo for crs-1
        node = MagicMock()
        node.total_cores = 32
        node.reserved_cores = 24
        node.total_memory_mb = 65536
        node.used_memory_mb = 32768
        cluster_info = MagicMock()
        cluster_info.name = "hpc-cluster"
        cluster_info.nodes = [node]
        cluster_info.queues = []
        rms_api.get_cluster_info.return_value = cluster_info
        rms_api.get_compute_resource_sets.return_value = []

        mock_monitor = MagicMock()
        mock_monitor.stream_scheduler_job_status.return_value = iter(
            [{"running": 5, "pending": 2}]
        )
        mock_make_monitor.return_value = mock_monitor

        result = why_task_pending(mock_ctx, "task-1", "proj-1")

        parsed = json.loads(result)
        assert "crs_busyness" in parsed
        crs_data = parsed["crs_busyness"]["crs-1"]
        assert crs_data["nodes"]["total_cores"] == 32
        assert crs_data["nodes"]["reserved_cores"] == 24
        assert crs_data["nodes"]["free_cores"] == 8
        assert crs_data["nodes"]["core_utilization_pct"] == 75.0
        assert crs_data["nodes"]["memory_utilization_pct"] == 50.0

    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    @patch("ansys.hps.mcp.tools.monitoring.RmsApi")
    @patch("ansys.hps.mcp.tools.monitoring.ProjectApi")
    def test_alternative_crs_listed(
        self, mock_proj_cls, mock_rms_cls, mock_make_monitor, mock_ctx
    ):
        """Alternative CRS sets (not matched to this task) are surfaced for comparison."""
        proj_api = mock_proj_cls.return_value
        proj_api.get_tasks.return_value = [_make_task()]
        proj_api.get_task_definitions.return_value = [_make_task_def()]

        scaler = MagicMock()
        scaler.compute_resource_set_id = "crs-1"
        analysis = MagicMock()
        analysis.analytics = _make_analytics()
        analysis.evaluators = []
        analysis.scalers = [scaler]
        rms_api = mock_rms_cls.return_value
        rms_api.analyze.return_value = analysis

        node = MagicMock()
        node.total_cores = 32
        node.reserved_cores = 32
        node.total_memory_mb = 65536
        node.used_memory_mb = 65536
        ci_busy = MagicMock()
        ci_busy.name = "busy-cluster"
        ci_busy.nodes = [node]
        ci_busy.queues = []

        alt_node = MagicMock()
        alt_node.total_cores = 64
        alt_node.reserved_cores = 10
        alt_node.total_memory_mb = 131072
        alt_node.used_memory_mb = 20000
        ci_free = MagicMock()
        ci_free.name = "free-cluster"
        ci_free.nodes = [alt_node]
        ci_free.queues = []

        def _get_cluster(crs_id):
            return ci_busy if crs_id == "crs-1" else ci_free

        rms_api.get_cluster_info.side_effect = _get_cluster

        alt_crs = MagicMock()
        alt_crs.id = "crs-2"
        alt_crs.name = "spare-cluster"
        ar = MagicMock()
        ar.num_cores = 64
        ar.memory = None
        ar.platform = "linux"
        ar.num_instances = 10
        ar.disk_space = None
        alt_crs.available_resources = ar
        app_info = MagicMock()
        app_info.name = "ansys-fluent"
        alt_crs.available_applications = [app_info]
        rms_api.get_compute_resource_sets.return_value = [alt_crs]

        mock_monitor = MagicMock()
        mock_monitor.stream_scheduler_job_status.return_value = iter([{"running": 1}])
        mock_make_monitor.return_value = mock_monitor

        result = why_task_pending(mock_ctx, "task-1", "proj-1")

        parsed = json.loads(result)
        assert "alternative_crs" in parsed
        alts = parsed["alternative_crs"]
        assert len(alts) == 1
        assert alts[0]["id"] == "crs-2"
        assert alts[0]["name"] == "spare-cluster"
        assert alts[0]["available_resources"]["num_cores"] == 64
        assert "ansys-fluent" in alts[0]["available_applications"]
        # free cluster has much lower utilisation
        assert alts[0]["cluster_info"]["nodes"]["core_utilization_pct"] < 20.0

    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    @patch("ansys.hps.mcp.tools.monitoring.RmsApi")
    @patch("ansys.hps.mcp.tools.monitoring.ProjectApi")
    def test_scheduler_error_does_not_fail_report(
        self, mock_proj_cls, mock_rms_cls, mock_make_monitor, mock_ctx
    ):
        """A monitor connection failure is captured in the report, not raised."""
        proj_api = mock_proj_cls.return_value
        proj_api.get_tasks.return_value = [_make_task()]
        proj_api.get_task_definitions.return_value = [_make_task_def()]

        analysis = MagicMock()
        analysis.analytics = _make_analytics()
        analysis.evaluators = []
        analysis.scalers = []
        mock_rms_cls.return_value.analyze.return_value = analysis

        mock_make_monitor.side_effect = ConnectionError("WebSocket refused")

        result = why_task_pending(mock_ctx, "task-1", "proj-1")

        parsed = json.loads(result)
        assert "scheduler_status" in parsed
        assert "WebSocket refused" in parsed["scheduler_status"]
        assert "rms_analysis" in parsed

    @patch("ansys.hps.mcp.tools.monitoring._make_monitor")
    @patch("ansys.hps.mcp.tools.monitoring.RmsApi")
    @patch("ansys.hps.mcp.tools.monitoring.ProjectApi")
    def test_per_evaluator_details_included(
        self, mock_proj_cls, mock_rms_cls, mock_make_monitor, mock_ctx
    ):
        """Per-evaluator match breakdown is present in rms_analysis.evaluators."""
        proj_api = mock_proj_cls.return_value
        proj_api.get_tasks.return_value = [_make_task()]
        proj_api.get_task_definitions.return_value = [_make_task_def()]

        ev = MagicMock()
        ev.evaluator_id = "eval-99"
        ev.requirements.has_applications = True
        ev.requirements.has_hardware = False
        ev.requirements.has_platform = True
        ev.requirements.accessible = True

        analysis = MagicMock()
        analysis.analytics = _make_analytics(matching=0, accessible=1, assignable=0, ready=0)
        analysis.evaluators = [ev]
        analysis.scalers = []
        mock_rms_cls.return_value.analyze.return_value = analysis

        mock_monitor = MagicMock()
        mock_monitor.stream_scheduler_job_status.return_value = iter([])
        mock_make_monitor.return_value = mock_monitor

        result = why_task_pending(mock_ctx, "task-1", "proj-1")

        parsed = json.loads(result)
        evals = parsed["rms_analysis"]["evaluators"]
        assert len(evals) == 1
        assert evals[0]["evaluator_id"] == "eval-99"
        assert evals[0]["has_software"] is True
        assert evals[0]["has_hardware"] is False
