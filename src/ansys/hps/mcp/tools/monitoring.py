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

"""HPS real-time monitoring tools via the MonitorApi WebSocket interface."""

import asyncio
import json
import ssl
from typing import Optional

from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client import RmsApi
from ansys.hps.client.jms import ProjectApi
from ansys.hps.client.monitor.api.monitor_api import ClientType, MonitorApi
from ansys.hps.client.rms.models import (
    AnalyzeRequiredSoftware,
    AnalyzeRequirements,
    AnalyzeResourceRequirements,
)
from pydantic import BaseModel, Field
from fastmcp.server import Context

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import CLIENT_NOT_CONNECTED, get_client

logger = get_logger(__name__)

_SERVICE_MAP = {
    "jms": ClientType.JMS,
    "scaling": ClientType.SCALING,
    "housekeeper": ClientType.HOUSEKEEPER,
    "evaluator": ClientType.EVALUATOR,
}


def _make_monitor(client) -> MonitorApi:
    ws_options = None
    if not getattr(client.session, "verify", True):
        ws_options = {"sslopt": {"cert_reqs": ssl.CERT_NONE}}
    return MonitorApi(client, ws_connection_options=ws_options, timeout_seconds=30.0)


def _to_json(msgs) -> str:
    return json.dumps(list(msgs), indent=2, default=str)


def _stream_logs(
    monitor: MonitorApi,
    task_id: str,
    backlog: int,
    max_messages: int,
    file_path: Optional[str] = None,
):
    """Stream task logs using the module tag (HPS tags log messages with module=task_<id>/monitor,
    not task_id, so stream_task_logs() returns nothing against current HPS versions)."""
    from ansys.hps.client.monitor.api.monitor_api import ClientType
    topic: dict = {
        "client_type": ClientType.FILE_TAIL,
        "module": f"task_{task_id}/monitor",
    }
    if file_path is not None:
        topic["file_path"] = file_path
    cmd = monitor._subscribe_command(topics=[topic], backlog=backlog)
    return monitor._stream_ws(cmd, max_messages)


def _stream_process_tree(monitor: MonitorApi, task_id: str, backlog: int, max_messages: int):
    """Stream process tree using module tag (same tag mismatch as log streams)."""
    from ansys.hps.client.monitor.api.monitor_api import ClientType
    cmd = monitor._subscribe_command(
        topics=[{
            "client_type": ClientType.EVALUATOR,
            "module": f"task_{task_id}/monitor",
            "type": "metric",
            "statistic": "process_tree",
        }],
        backlog=backlog,
    )
    return monitor._stream_ws(cmd, max_messages)


@app.tool(tags={"monitor"})
def list_monitor_topics(ctx: Context) -> str:
    """List active tag keys and values on the HPS monitoring WebSocket bus.

    Useful for discovering which task IDs, evaluator names, and services
    currently have active message streams before subscribing.
    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED
    try:
        monitor = _make_monitor(client)
        topics = monitor.list_topics(limit=1000, exclude_noisy=True)
        return json.dumps(topics, indent=2)
    except Exception as e:
        logger.error("list_monitor_topics failed: %s", e)
        return f"Error: {e}"


@app.tool(tags={"monitor"})
def get_task_logs(
    ctx: Context,
    task_id: str,
    file_path: Optional[str] = None,
    lines: int = 100,
) -> str:
    """Get recent log lines for a running task (snapshot from backlog).

    Replays the last ``lines`` historical messages from the task's log stream.
    Set ``file_path`` to filter to a single file, e.g. ``"console_output.txt"``.
    Use ``monitor_task_convergence`` instead when you want to follow a task
    until it completes.
    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED
    try:
        monitor = _make_monitor(client)
        msgs = _stream_logs(monitor, task_id, backlog=lines, max_messages=lines, file_path=file_path)
        return _to_json(msgs)
    except Exception as e:
        logger.error("get_task_logs failed: %s", e)
        return f"Error: {e}"


@app.tool(tags={"monitor"})
def get_task_host_resources(
    ctx: Context,
    task_id: str,
    samples: int = 10,
) -> str:
    """Get recent CPU and memory metrics for the host running a task.

    Each sample contains per-core CPU usage, virtual memory percent, and
    swap usage. Resolves the evaluator automatically from the task ID.
    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED
    try:
        monitor = _make_monitor(client)
        project_id = monitor.resolve_project_id_for_task(task_id=task_id)
        msgs = monitor.stream_task_host_resources(
            task_id=task_id,
            project_id=project_id,
            backlog=samples,
            max_messages=samples,
        )
        return _to_json(msgs)
    except Exception as e:
        logger.error("get_task_host_resources failed: %s", e)
        return f"Error: {e}"


@app.tool(tags={"monitor"})
def get_task_process_tree(ctx: Context, task_id: str) -> str:
    """Get the latest process tree snapshot for a running task.

    Returns the most recent process-tree metric showing all processes in the
    task's process group with CPU and memory percentages.
    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED
    try:
        monitor = _make_monitor(client)
        msgs = _stream_process_tree(monitor, task_id, backlog=1, max_messages=1)
        return _to_json(msgs)
    except Exception as e:
        logger.error("get_task_process_tree failed: %s", e)
        return f"Error: {e}"


@app.tool(tags={"monitor"})
async def get_task_snapshot(
    ctx: Context,
    task_id: str,
    log_lines: int = 50,
    resource_samples: int = 5,
) -> str:
    """Get a combined snapshot of logs, host resources, and process tree for a task.

    Opens three WebSocket streams in parallel and returns all data merged into
    a single response. Designed for efficient LLM reasoning across convergence
    logs, CPU/memory, and process health simultaneously.
    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED
    try:
        monitor = _make_monitor(client)
        project_id = await asyncio.to_thread(
            monitor.resolve_project_id_for_task, task_id
        )

        logs, resources, processes = await asyncio.gather(
            asyncio.to_thread(
                lambda: list(_stream_logs(monitor, task_id, backlog=log_lines, max_messages=log_lines))
            ),
            asyncio.to_thread(
                lambda: list(
                    monitor.stream_task_host_resources(
                        task_id=task_id,
                        project_id=project_id,
                        backlog=resource_samples,
                        max_messages=resource_samples,
                    )
                )
            ),
            asyncio.to_thread(
                lambda: list(_stream_process_tree(monitor, task_id, backlog=1, max_messages=1))
            ),
        )

        return json.dumps(
            {
                "task_id": task_id,
                "logs": logs,
                "resources": resources,
                "processes": processes,
            },
            indent=2,
            default=str,
        )
    except Exception as e:
        logger.error("get_task_snapshot failed: %s", e)
        return f"Error: {e}"


@app.tool(tags={"monitor"})
def get_scheduler_job_status(
    ctx: Context,
    task_definition_id: str,
    samples: int = 10,
) -> str:
    """Get recent scheduler job status metrics for a task definition.

    Returns running/pending/total counts and scheduler type (e.g. slurm, lsf)
    from the HPS autoscaling service.
    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED
    try:
        monitor = _make_monitor(client)
        msgs = monitor.stream_scheduler_job_status(
            task_definition_id=task_definition_id,
            backlog=samples,
            max_messages=samples,
        )
        return _to_json(msgs)
    except Exception as e:
        logger.error("get_scheduler_job_status failed: %s", e)
        return f"Error: {e}"


@app.tool(tags={"monitor"})
def get_service_logs(
    ctx: Context,
    service: str = "jms",
    lines: int = 100,
) -> str:
    """Get recent log lines from an HPS backend service.

    ``service`` must be one of: ``jms``, ``scaling``, ``housekeeper``,
    ``evaluator``. Useful for diagnosing HPS infrastructure issues.
    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

    client_type = _SERVICE_MAP.get(service.lower())
    if client_type is None:
        return f"Unknown service '{service}'. Valid values: {list(_SERVICE_MAP)}"

    try:
        monitor = _make_monitor(client)
        msgs = monitor.stream_service_logs(
            client_type=client_type,
            backlog=lines,
            max_messages=lines,
        )
        return _to_json(msgs)
    except Exception as e:
        logger.error("get_service_logs failed: %s", e)
        return f"Error: {e}"


@app.tool(tags={"monitor"})
async def monitor_task_convergence(
    ctx: Context,
    task_id: str,
    file_path: Optional[str] = None,
    max_lines: int = 5000,
) -> str:
    """Stream task logs until the task completes, returning the full output.

    Keeps a single WebSocket connection open until the evaluator disconnects
    (task done) or ``max_lines`` is reached. Makes one MCP tool call for the
    full run — more efficient than repeated ``get_task_logs`` calls when the
    LLM should wait for completion before reasoning.
    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED
    try:
        monitor = _make_monitor(client)
        msgs = await asyncio.to_thread(
            lambda: list(_stream_logs(monitor, task_id, backlog=0, max_messages=max_lines, file_path=file_path))
        )
        return _to_json(msgs)
    except Exception as e:
        logger.error("monitor_task_convergence failed: %s", e)
        return f"Error: {e}"


# ---------------------------------------------------------------------------
# Pending task diagnosis
# ---------------------------------------------------------------------------


@app.tool(tags={"monitor"})
def why_task_pending(
    ctx: Context,
    task_id: str,
    project_id: str,
) -> str:
    """Diagnose why an HPS task has not been picked up by an evaluator.

    Checks two sources:

    1. **RMS analyze** — runs the task's software and resource requirements
       against all registered evaluators and scalers to explain mismatches
       (missing software, insufficient cores, wrong platform, not accessible).
    2. **Scheduler job status** — queries the monitor for the latest
       scheduler metrics (Slurm/LSF running/pending counts) for the task's
       definition, showing the HPC queue's view of the work.

    Args:
        task_id: ID of the pending task to diagnose.
        project_id: JMS project that owns the task.
    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

    try:
        project_api = ProjectApi(client, project_id)

        # --- Step 1: resolve task → task_definition ---
        tasks = project_api.get_tasks(
            id=task_id,
            fields=["id", "eval_status", "task_definition_id"],
        )
        if not tasks:
            return f"Task {task_id} not found in project {project_id}."

        task = tasks[0]
        report: dict = {
            "task_id": task_id,
            "eval_status": task.eval_status,
            "project_id": project_id,
        }

        task_def_id = task.task_definition_id
        task_defs = project_api.get_task_definitions(
            id=task_def_id,
            fields=["id", "name", "resource_requirements", "software_requirements"],
        )
        if not task_defs:
            return json.dumps(
                {**report, "error": f"Task definition {task_def_id} not found."}, indent=2
            )

        td = task_defs[0]
        report["task_definition"] = {"id": td.id, "name": td.name}

        # --- Step 2: RMS analyze against registered evaluators/scalers ---
        sw_reqs = None
        if td.software_requirements:
            sw_reqs = [
                AnalyzeRequiredSoftware(name=s.name, version=s.version)
                for s in td.software_requirements
                if s.name
            ]

        res_reqs = None
        rr = td.resource_requirements
        if rr:
            res_kwargs = {}
            for attr in ("num_cores", "platform", "memory", "disk_space"):
                val = getattr(rr, attr, None)
                if val is not None:
                    res_kwargs[attr] = val
            if res_kwargs:
                res_reqs = AnalyzeResourceRequirements(**res_kwargs)

        requirements = AnalyzeRequirements(
            software_requirements=sw_reqs,
            resource_requirements=res_reqs,
        )
        analysis = RmsApi(client).analyze(requirements, analytics=True)

        rms_section: dict = {}
        if analysis.analytics:
            a = analysis.analytics
            rms_section["evaluator_counts"] = {
                "matching_requirements": a.number_matching,
                "accessible": a.number_accessible,
                "assignable": a.number_assignable,
                "ready_to_pick_up": a.number_accessible_assignable_and_matching,
            }
            if a.number_accessible_assignable_and_matching > 0:
                rms_section["verdict"] = "At least one evaluator is ready — task should be picked up soon."
            elif a.number_matching == 0:
                rms_section["verdict"] = "No evaluators satisfy the software/hardware requirements."
            elif a.number_accessible == 0:
                rms_section["verdict"] = "Matching evaluators exist but none are accessible (offline or unreachable)."
            elif a.number_assignable == 0:
                rms_section["verdict"] = "Matching evaluators exist but are all busy (no free slots)."
            else:
                rms_section["verdict"] = "Requirements partially met — check per-evaluator details below."

        if analysis.evaluators:
            rms_section["evaluators"] = [
                {
                    "evaluator_id": e.evaluator_id,
                    "has_software": e.requirements.has_applications,
                    "has_hardware": e.requirements.has_hardware,
                    "has_platform": e.requirements.has_platform,
                    "accessible": e.requirements.accessible,
                }
                for e in analysis.evaluators
            ]

        if analysis.scalers:
            rms_section["scalers"] = [
                {"scaler_id": s.scaler_id, "compute_resource_set_id": s.compute_resource_set_id}
                for s in analysis.scalers
            ]

        report["rms_analysis"] = rms_section

        # --- Step 3: scheduler job status from monitor ---
        sched_msgs: list = []
        try:
            monitor = _make_monitor(client)
            sched_msgs = list(
                monitor.stream_scheduler_job_status(
                    task_definition_id=task_def_id,
                    backlog=5,
                    max_messages=5,
                )
            )
            if sched_msgs:
                report["scheduler_status"] = [
                    msg if isinstance(msg, dict) else str(msg) for msg in sched_msgs
                ]
            else:
                report["scheduler_status"] = "No scheduler metrics available for this task definition."
        except Exception as e:
            report["scheduler_status"] = f"Could not retrieve scheduler status: {e}"

        # --- Step 4: if scheduler is active, check CRS busyness + alternatives ---
        if sched_msgs:
            rms_api = RmsApi(client)
            crs_ids = list(
                {s.compute_resource_set_id for s in (analysis.scalers or []) if s.compute_resource_set_id}
            )

            # Busyness for CRS sets already matched to this task
            if crs_ids:
                crs_busyness: dict = {}
                for crs_id in crs_ids:
                    try:
                        ci = rms_api.get_cluster_info(crs_id)
                        crs_busyness[crs_id] = _format_cluster_info(ci)
                    except Exception as e:
                        crs_busyness[crs_id] = {"error": str(e)}
                report["crs_busyness"] = crs_busyness

                # Compare against all other CRS sets to propose alternatives
                try:
                    all_crs = rms_api.get_compute_resource_sets()
                    alternatives = []
                    for crs in all_crs:
                        if crs.id in crs_ids:
                            continue
                        alt: dict = {"id": crs.id, "name": crs.name}
                        if crs.available_resources:
                            ar = crs.available_resources
                            alt["available_resources"] = {
                                k: getattr(ar, k)
                                for k in ("num_cores", "memory", "platform", "num_instances", "disk_space")
                                if getattr(ar, k, None) is not None
                            }
                        if crs.available_applications:
                            alt["available_applications"] = [
                                a.name for a in crs.available_applications if a.name
                            ]
                        try:
                            ci = rms_api.get_cluster_info(crs.id)
                            alt["cluster_info"] = _format_cluster_info(ci)
                        except Exception:
                            pass
                        alternatives.append(alt)
                    if alternatives:
                        report["alternative_crs"] = alternatives
                except Exception as e:
                    report["alternative_crs_error"] = str(e)

        return json.dumps(report, indent=2, default=str)

    except Exception as e:
        logger.error("why_task_pending failed: %s", e)
        return f"Error: {e}"


# ---------------------------------------------------------------------------
# Autonomous convergence orchestration
# ---------------------------------------------------------------------------


class _JobDecision(BaseModel):
    assessment: str = Field(description="Brief per-job convergence summary")
    stop: list[str] = Field(default_factory=list, description="task_ids to abort immediately")
    converged: list[str] = Field(
        default_factory=list, description="task_ids that met criteria — stop monitoring, keep running"
    )
    status: str = Field(description="CONTINUE to keep monitoring, DONE when all tasks are resolved")
    recommendations: str = Field(
        default="", description="Suggestions for follow-up runs or parameter changes"
    )


_ACTIVE_STATUSES = ("pending", "prolog", "running")


def _get_active_task_ids(client, project_id: str) -> list[str]:
    """Return IDs of all tasks in a project that are pending, prolog, or running."""
    project_api = ProjectApi(client, project_id)
    tasks = project_api.get_tasks(fields=["id", "eval_status"])
    return [t.id for t in tasks if t.eval_status in _ACTIVE_STATUSES]


def _format_cluster_info(ci) -> dict:
    """Summarise a ClusterInfo object into utilisation metrics."""
    result: dict = {}
    if ci.name:
        result["name"] = ci.name
    if ci.nodes:
        total_cores = sum(n.total_cores or 0 for n in ci.nodes)
        reserved_cores = sum(n.reserved_cores or 0 for n in ci.nodes)
        total_mem = sum(n.total_memory_mb or 0 for n in ci.nodes)
        used_mem = sum(n.used_memory_mb or 0 for n in ci.nodes)
        result["nodes"] = {
            "count": len(ci.nodes),
            "total_cores": total_cores,
            "reserved_cores": reserved_cores,
            "free_cores": total_cores - reserved_cores,
            "core_utilization_pct": round(100 * reserved_cores / total_cores, 1) if total_cores else None,
            "total_memory_mb": total_mem,
            "used_memory_mb": used_mem,
            "memory_utilization_pct": round(100 * used_mem / total_mem, 1) if total_mem else None,
        }
    if ci.queues:
        result["queues"] = [{"name": q.name} for q in ci.queues if q.name]
    return result


def _abort_task(client, task_id: str, project_id: str) -> None:
    """Set a task's eval_status to aborted via the JMS ProjectApi."""
    project_api = ProjectApi(client, project_id)
    tasks = project_api.get_tasks(id=task_id, fields=["id", "eval_status"])
    if not tasks:
        raise ValueError(f"Task {task_id} not found in project {project_id}")
    task = tasks[0]
    task.eval_status = "aborted"
    project_api.update_tasks([task])


def _format_log_line(msg) -> str:
    payload = msg.payload if hasattr(msg, "payload") else msg
    if isinstance(payload, dict):
        ts = payload.get("time") or payload.get("timestamp") or ""
        text = payload.get("message") or ""
        return f"{ts} {text}".strip()
    return str(msg)


def _format_resource_sample(msg) -> str:
    payload = msg.payload if hasattr(msg, "payload") else msg
    if not isinstance(payload, dict):
        return str(msg)
    raw = payload.get("message") or payload
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return raw
    if isinstance(raw, dict):
        cpu = raw.get("cpu", {})
        mem = raw.get("virtual_memory", {})
        cpu_pct = cpu.get("usage", "?")
        mem_pct = mem.get("percent", "?")
        return f"CPU {cpu_pct}%  Memory {mem_pct}%"
    return str(raw)


def _format_process_tree(msg) -> str:
    """Summarise a process-tree snapshot: process count, top CPU consumers, non-running states."""
    payload = msg.payload if hasattr(msg, "payload") else msg
    if not isinstance(payload, dict):
        return str(msg)
    raw = payload.get("message") or payload
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return raw

    # Flatten tree into a list of process dicts.
    procs: list[dict] = []

    def _walk(node):
        if isinstance(node, dict):
            procs.append(node)
            for child in node.get("children", []):
                _walk(child)

    _walk(raw)

    if not procs:
        return "(empty process tree)"

    non_running = [p["name"] for p in procs if p.get("state", "running") != "running"]
    by_cpu = sorted(
        procs,
        key=lambda p: float(p.get("cpu_percentage") or 0),
        reverse=True,
    )
    top = [f"{p['name']}({p.get('cpu_percentage', '?')}%cpu {p.get('memory_percentage', '?')}%mem)"
           for p in by_cpu[:3]]

    summary = f"{len(procs)} processes | top: {', '.join(top)}"
    if non_running:
        summary += f" | non-running: {', '.join(non_running)}"
    return summary


@app.tool(tags={"monitor"})
async def orchestrate_convergence(
    ctx: Context,
    task_ids: list[str] = [],
    criteria: str = "",
    project_id: Optional[str] = None,
    check_interval_seconds: float = 60.0,
    log_lines_per_check: int = 100,
    resource_samples: int = 3,
    max_checks: int = 120,
    auto_abort: bool = True,
) -> str:
    """Autonomously monitor multiple HPS tasks and stop diverging or stalled jobs.

    Opens a timer-based monitoring loop: every ``check_interval_seconds`` it
    collects convergence logs, host resource metrics, and process tree snapshots
    for all active tasks, then uses LLM sampling to assess each job and decide
    which to abort.

    Provide either explicit ``task_ids`` or a ``project_id`` to auto-discover
    all tasks currently in ``pending``, ``prolog``, or ``running`` state.

    The LLM reasons using ``criteria`` on every check — pass solver-specific
    convergence targets, stall detection rules, and any domain knowledge
    needed to make good decisions.

    Runs until all tasks are resolved, ``max_checks`` is reached, or the LLM
    declares ``DONE``. Returns a summary of outcomes and any recommendations
    for follow-up runs.

    Args:
        task_ids: HPS task IDs to monitor. Takes precedence over
            ``project_id`` when both are provided.
        criteria: Natural-language convergence criteria, e.g. ``"Converged
            when all residuals < 1e-5. Stagnating if < 10% improvement over
            50 iterations. Diverging if any residual increases 3 checks in
            a row."``.
        project_id: Discover and monitor all active tasks in this project
            (pending, prolog, running). Used when ``task_ids`` is empty.
        check_interval_seconds: Seconds between portfolio assessments.
            Default 60. Increase to reduce token cost on long runs.
        log_lines_per_check: Log lines to collect per task per check.
            Default 100. Needs to cover enough iterations to assess a trend.
        resource_samples: Host resource samples to collect per task per check.
        max_checks: Hard limit on monitoring iterations (safety cap).
        auto_abort: When ``True`` (default), tasks flagged by the LLM are
            aborted immediately. When ``False``, the LLM still assesses every
            check and produces recommendations, but no jobs are touched —
            useful for validating criteria or running in advisory mode.
    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

    try:
        monitor = _make_monitor(client)

        # Resolve task list — explicit IDs take precedence over project discovery.
        if task_ids:
            active_tasks = list(task_ids)
        elif project_id:
            active_tasks = await asyncio.to_thread(_get_active_task_ids, client, project_id)
            if not active_tasks:
                return f"No active tasks found in project {project_id}."
        else:
            return "Provide either task_ids or project_id."
        converged_tasks: list[str] = []
        stopped_tasks: list[str] = []
        log_history: dict[str, list[str]] = {t: [] for t in task_ids}
        check_num = 0
        last_decision: Optional[_JobDecision] = None

        # Resolve project IDs upfront — needed for host resource streams.
        project_ids: dict[str, Optional[str]] = {}
        for task_id in task_ids:
            try:
                project_ids[task_id] = await asyncio.to_thread(
                    monitor.resolve_project_id_for_task, task_id
                )
            except Exception:
                project_ids[task_id] = None

        async def _collect_one(
            task_id: str,
        ) -> tuple[str, list[str], list[str], Optional[str]]:
            """Collect logs, host resources, and process tree snapshot for one task."""
            try:
                raw_logs = await asyncio.to_thread(
                    lambda: list(
                        _stream_logs(monitor, task_id, backlog=log_lines_per_check, max_messages=log_lines_per_check)
                    )
                )
                new_lines = [_format_log_line(m) for m in raw_logs]
            except Exception:
                new_lines = []

            resource_lines: list[str] = []
            proc_summary: Optional[str] = None
            pid = project_ids.get(task_id)

            if pid:
                res_task = asyncio.to_thread(
                    lambda: list(
                        monitor.stream_task_host_resources(
                            task_id=task_id,
                            project_id=pid,
                            backlog=resource_samples,
                            max_messages=resource_samples,
                        )
                    )
                )
                proc_task = asyncio.to_thread(
                    lambda: list(
                        _stream_process_tree(monitor, task_id, backlog=1, max_messages=1)
                    )
                )
                try:
                    raw_res, raw_proc = await asyncio.gather(res_task, proc_task)
                    resource_lines = [_format_resource_sample(m) for m in raw_res]
                    if raw_proc:
                        proc_summary = _format_process_tree(raw_proc[-1])
                except Exception:
                    pass

            return task_id, new_lines, resource_lines, proc_summary

        while active_tasks and check_num < max_checks:
            await asyncio.sleep(check_interval_seconds)
            check_num += 1

            # Collect from all active tasks in parallel.
            results = await asyncio.gather(*[_collect_one(t) for t in active_tasks])

            # Accumulate log history per task (keep last 200 lines).
            for task_id, new_lines, *_ in results:
                log_history[task_id].extend(new_lines)
                log_history[task_id] = log_history[task_id][-200:]

            # Build the portfolio summary sent to the sampling LLM.
            sections: list[str] = []
            for task_id, _, resource_lines, proc_summary in results:
                lines = log_history[task_id]
                section = f"=== Task {task_id} ({len(lines)} log lines accumulated) ===\n"
                section += "\n".join(lines[-50:]) or "(no logs yet)"
                if resource_lines:
                    section += f"\nHost resources: {resource_lines[-1]}"
                if proc_summary:
                    section += f"\nProcesses: {proc_summary}"
                sections.append(section)

            portfolio = "\n\n".join(sections)
            status_line = (
                f"Check {check_num}/{max_checks} | "
                f"Active: {active_tasks} | "
                f"Converged: {converged_tasks} | "
                f"Stopped: {stopped_tasks}"
            )

            decision_result = await ctx.sample(
                f"{status_line}\n\n{portfolio}",
                system_prompt=(
                    f"You are autonomously monitoring HPS simulation jobs.\n"
                    f"Criteria: {criteria}\n\n"
                    f"Assess each active task's convergence trend from its log output "
                    f"and resource usage. Decide which tasks to stop (diverging or stalled) "
                    f"and which have converged. Reply DONE only when all active tasks "
                    f"are either converged or stopped."
                ),
                result_type=_JobDecision,
                max_tokens=512,
            )

            last_decision = decision_result.result
            logger.info("Check %d: %s", check_num, last_decision.assessment)

            # Abort tasks the LLM flagged (only when auto_abort is enabled).
            for task_id in last_decision.stop:
                if task_id in active_tasks:
                    if auto_abort:
                        try:
                            pid = project_ids.get(task_id)
                            if pid:
                                await asyncio.to_thread(_abort_task, client, task_id, pid)
                            active_tasks.remove(task_id)
                            stopped_tasks.append(task_id)
                        except Exception as e:
                            logger.warning("Failed to abort task %s: %s", task_id, e)
                    else:
                        # Advisory mode — record the recommendation but leave the job running.
                        stopped_tasks.append(f"{task_id} (recommended stop)")

            # Remove converged tasks from active monitoring.
            for task_id in last_decision.converged:
                if task_id in active_tasks:
                    active_tasks.remove(task_id)
                    converged_tasks.append(task_id)

            if last_decision.status == "DONE":
                break

        # Build final summary.
        mode = "advisory" if not auto_abort else "auto-abort"
        parts = [f"Monitoring complete after {check_num} check(s) [{mode} mode]."]
        if converged_tasks:
            parts.append(f"Converged: {', '.join(converged_tasks)}")
        if stopped_tasks:
            label = "Recommended to stop" if not auto_abort else "Stopped (aborted)"
            parts.append(f"{label}: {', '.join(stopped_tasks)}")
        if active_tasks:
            parts.append(f"Still active (max_checks reached): {', '.join(active_tasks)}")
        if last_decision and last_decision.recommendations:
            parts.append(f"\nRecommendations:\n{last_decision.recommendations}")

        return "\n".join(parts)

    except Exception as e:
        logger.error("orchestrate_convergence failed: %s", e)
        return f"Error: {e}"
