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

"""PyHPS real-time monitoring guide (REST and WebSocket)."""

MONITORING_TEXT = r"""
# Real-Time Monitoring

HPS streams live log and file-tail data from evaluators through a monitor
service, accessible via REST and WebSocket.

## Endpoints

| Transport | Path |
|-----------|------|
| REST log query | `GET /hps/monitor/api/log` |
| WebSocket subscribe | `wss://<host>/hps/monitor/ws/topics` |

The WebSocket endpoint requires an authenticated upgrade request.  Pass the
access token either in the subscribe command payload (``"token"`` field) or as
a ``Bearer`` header on the HTTP upgrade request.

## MonitorClient

``ansys.hps.mcp.tools.monitoring.MonitorClient`` wraps both transports:

```python
from ansys.hps.mcp.tools.monitoring import MonitorClient, build_filter_templates

mc = MonitorClient(
    base_url="https://localhost:8443/hps",
    token=client.access_token,
    timeout_seconds=10,
)

# REST: query stored log entries
logs = mc.query_logs({"limit": 100, "level": "error"})

# WebSocket: subscribe and receive one response packet
ws_url = "wss://localhost:8443/hps/monitor/ws/topics"
cmd = {
    "type": "command",
    "action": "subscribe",
    "topics": [{"project_id": "<project-id>"}],
    "backlog": {"limit": 200},
}
responses = mc.send_ws_command(ws_url=ws_url, command=cmd, max_messages=1)
```

## Tag Schema

Every message carries a ``tags`` dict.  Use tag key/value pairs as topic
filters — the server delivers only messages whose tags are a superset of the
filter dict.

### Common tags

| Tag | Example value | Description |
|-----|---------------|-------------|
| `client_type` | `ansys.rep.evaluator.file_tail` | Source component |
| `project_id` | `033VuakQuwRxisKgOy54nW` | HPS project ID |
| `task_id` | `033VubFI0m4PYEREddzbN1` | Task being monitored |
| `evaluator_name` | `local-b320…` | Evaluator that ran the task |
| `host` | `SNPS-wk6Ei0B77o` | Hostname of the evaluator |
| `file_path` | `console_output.txt` | File being tailed |
| `level` | `info` | Log severity |

For metric messages, common additional tags include:

| Tag | Example value | Description |
|-----|---------------|-------------|
| `type` | `metric` | Metric payload classification |
| `statistic` | `process_tree` | Metric name (for example process tree / CPU / memory) |
| `job_id` | `033VubF0mSlFOiWFMJD5UA` | HPS job ID |

### client_type values

| Value | Meaning |
|-------|---------|
| `ansys.rep.evaluator.file_tail` | Live output lines from a monitored file |
| `ansys.rep.evaluator` | Evaluator state-machine transitions |
| `ansys.rep.jms` | Job management service internal logs |
| `ansys.rep.scaling` | RMS autoscaling decisions |
| `ansys.rep.housekeeper` | Cleanup / housekeeping tasks |

For process and resource metrics, use the evaluator metric stream client type:

| Value | Meaning |
|-------|---------|
| `ansys.rep.evaluator` | Evaluator metrics stream (CPU, memory, process tree, etc.) |

## Scoped WebSocket Subscription

To receive only messages for a specific project (any solver):

```python
import ssl
import json
import websocket

ssl._create_default_https_context = ssl._create_unverified_context

def _create_conn(url, *args, **kwargs):
    if url.startswith("wss://"):
        kwargs.setdefault("sslopt", {"cert_reqs": ssl.CERT_NONE})
    return websocket.create_connection(url, *args, **kwargs)

websocket.create_connection = _create_conn

ws = websocket.create_connection(
    "wss://localhost:8443/hps/monitor/ws/topics",
    timeout=120,
    sslopt={"cert_reqs": ssl.CERT_NONE},
)

subscribe_cmd = {
    "type": "command",
    "action": "subscribe",
    "topics": [{
        "client_type": "ansys.rep.evaluator.file_tail",
        "project_id": "<project-id>",
    }],
    "backlog": {"limit": 200},
    "token": "<access-token>",
}

ws.send(json.dumps(subscribe_cmd))

while True:
    pkt = json.loads(ws.recv())
    for msg in pkt.get("messages", []):
        tags = msg.get("tags", {})
        print(f"[{tags.get('file_path', '')}] {msg.get('message', '')}")
```

The ``file_path`` tag identifies which monitored output file each line came
from — for example ``console_output.txt``, ``fluent-YYYYMMDD-HHMMSS.trn``,
``outlet_temp-rfile_2_1.out``.

## Metrics Subscription (CPU / Memory / Process Tree)

Metrics are published on the same WebSocket endpoint with ``type="metric"``.

There are two main metric types: **process tree** (process hierarchy and details) and
**host_resources** (CPU, memory, disk). Use the following topic filter patterns:

### Process Tree Metrics

```python
process_tree_topic = {
    "client_type": "ansys.rep.evaluator",
    "type": "metric",
    "statistic": "process_tree",
    # Use task_id only for process-tree subscriptions:
    "task_id": "<task-id>",
}
```

### Host Resources Metrics (CPU / Memory)

```python
host_resources_topic = {
    "client_type": "ansys.rep.evaluator",
    "type": "metric",
    "statistic": "host_resources",
    # Optional scope reducers:
    # "project_id": "<project-id>",
    # "job_id": "<job-id>",
    # "task_id": "<task-id>",
}
```

### Example: Subscribe and stream

```python
subscribe_cmd = {
    "type": "command",
    "action": "subscribe",
    "topics": [host_resources_topic],  # or use process_tree_topic
    "backlog": {"limit": 200},
    "token": "<access-token>",
}

ws.send(json.dumps(subscribe_cmd))
while True:
    pkt = json.loads(ws.recv())
    for msg in pkt.get("messages", []):
        print(json.dumps(msg))
```

For process-tree subscriptions, filter with ``task_id`` only.

## Proven Patterns (Validated)

The following patterns were validated in live runs and are recommended as
defaults.

### 1) Process-tree metrics: exact topic shape

Use this exact filter for process trees:

```python
{
        "client_type": "ansys.rep.evaluator",
        "type": "metric",
        "statistic": "process_tree",
        "task_id": "<task-id>",
}
```

Notes:
- ``client_type`` must be ``ansys.rep.evaluator`` (not ``rep-evaluator``).
- For process_tree, ``task_id``-only scoping is the most reliable approach.

### 2) Convergence data source

Convergence/residual values come from file-tail streams, not process-tree
metrics and often not generic lifecycle logs.  The exact file extensions and
formats are solver-dependent.

Use:

```python
{
        "client_type": "ansys.rep.evaluator.file_tail",
        "project_id": "<project-id>",
}
```

Then parse numeric solver lines from files like:
- ``console_output.txt``
- ``fluent-*.trn``
- ``Auto-generated-transcript.trn``
- monitor output files (for example ``*-rfile_*.out``)

Other common solver/output file patterns include:
- ``*.out``
- ``*.mntr``
- ``*.err``

### 3) Multi-design-point monitoring

For side-by-side DP comparison:
- Subscribe project-wide to ``ansys.rep.evaluator.file_tail``.
- Group series by ``task_id`` / ``job_id`` and optionally detected DP labels
    in line content.
- Build one faceted Plotly chart (one panel per DP/job stream).

### 4) Pending jobs and delayed data

It is normal to see no data while jobs are ``pending`` or early ``prolog``.
Recommendations:
- Wait for transition to ``running`` before concluding streams are empty.
- Keep a wait/attach phase in monitor scripts.
- Emit periodic heartbeat logs so long quiet windows are not mistaken for hangs.

### 5) Error monitoring channel

To detect runtime failures early, run a parallel watcher on
``ansys.rep.evaluator.file_tail`` and scan lines for fatal/error patterns
(``error``, ``fatal``, ``exception``, ``segmentation fault``, etc.).

## Filtering Helpers

``build_filter_templates`` returns ready-to-use REST and WebSocket command
skeletons for a given set of tag field names:

```python
from ansys.hps.mcp.tools.monitoring import build_filter_templates

templates = build_filter_templates(["project_id", "client_type"])
# templates["rest"]      → {"path": "/dcs/monitor/api/log", "query_params": {...}}
# templates["websocket"] → {"path": "...", "command": {...}}
```

## SSL / Self-Signed Certificates

Production HPS deployments typically use self-signed certificates.  Disable
verification only for internal / development environments:

```python
import ssl
ssl._create_default_https_context = ssl._create_unverified_context
# For websocket-client: pass sslopt={"cert_reqs": ssl.CERT_NONE}
```

## Required Dependency

``websocket-client`` must be installed for WebSocket support:

```bash
uv add websocket-client
# or
pip install websocket-client
```
"""
