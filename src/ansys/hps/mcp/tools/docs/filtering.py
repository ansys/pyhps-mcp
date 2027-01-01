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

"""HPS filtering, sorting, and pagination guide."""

FILTERING_TEXT = r"""
# Filtering, sorting, and pagination

## MCP tools

Common parameters are explicit top-level arguments on all `get_*` MCP tools:

    get_projects(name="CFD", active=True, limit=20)
    get_task_definition_templates(name="Fluent", fields=["id", "name", "version"], limit=10)
    get_objects(project_id="<id>", object_type="jobs", limit=50, fields="id,name,eval_status")

Use ``query_params`` only for advanced filter operators not covered by explicit arguments:

    get_objects(
        project_id="<id>",
        object_type="jobs",
        query_params={"eval_status.in": "evaluated,failed"},
    )
    get_projects(query_params={"creation_time.gt": "2025-01-01", "sort": "-creation_time"})

## Filter operators (for ``query_params``)

Syntax: `field.operator=value`. No operator means equals. Multiple filters combine with AND.

| Suffix       | Meaning             | Example key/value                          |
|--------------|---------------------|--------------------------------------------|
| *(none)*     | equals              | `"eval_status": "evaluated"`               |
| `.ne`        | not equal           | `"eval_status.ne": "pending"`              |
| `.lt`        | less than           | `"fitness.lt": 1.8`                        |
| `.le`        | less than or equal  | `"fitness.le": 1.8`                        |
| `.gt`        | greater than        | `"fitness.gt": 0.5`                        |
| `.ge`        | greater or equal    | `"fitness.ge": 0.5`                        |
| `.in`        | in list             | `"eval_status.in": "evaluated,failed"`     |
| `.contains`  | substring           | `"name.contains": "sim"`                   |
| `.icontains` | case-insensitive    | `"name.icontains": "SIM"`                  |

## Sort and pagination

| Parameter  | Purpose                                                              |
|------------|----------------------------------------------------------------------|
| `fields`   | Comma-separated fields to return, such as `"id,name,values"`         |
| `limit`    | Max number of results                                                |
| `offset`   | Skip N results (for pagination)                                      |
| `sort`     | Field to sort by; `-` prefix = descending, such as `"-creation_time"`|

## Python API (inside ``execute_python_code`` only)

The underlying PyHPS client methods all take ``**query_params``, so ``fields``,
``limit``, ``sort``, and more are passed as plain kwargs, but only in Python code:

```python
jobs = project_api.get_jobs(
    eval_status="evaluated",
    fields=["id", "name", "values", "elapsed_time"],
    sort="-creation_time",
    limit=10,
    **{"fitness.ge": 0.5},
)
```
""".strip()
