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

"""HPS filtering, sorting and pagination guide."""

FILTERING_TEXT = r"""
# Filtering, Sorting & Pagination

## MCP Tools

Common parameters are explicit top-level arguments on all `get_*` MCP tools:

    get_projects(name="CFD", active=True, limit=20)
    get_task_definition_templates(name="Fluent", fields=["id", "name", "version"], limit=10)
    get_objects(project_id="<id>", object_type="jobs", limit=50, fields="id,name,eval_status")

Use `query_params` only for advanced filter operators not covered by explicit args:

    get_objects(
        project_id="<id>",
        object_type="jobs",
        query_params={"eval_status.in": "evaluated,failed"},
    )
    get_projects(query_params={"creation_time.gt": "2025-01-01", "sort": "-creation_time"})

## Filter Operators (for query_params)

Syntax: `field.operator=value`. No operator means equals. Multiple filters combine with AND.

| Suffix       | Meaning             | Example key / value                        |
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

## Sort & Pagination

| Param    | Purpose                                                      |
|----------|--------------------------------------------------------------|
| `fields` | Comma-separated fields to return, e.g. `"id,name,values"`   |
| `limit`  | Max number of results                                        |
| `offset` | Skip N results (for pagination)                              |
| `sort`   | Field to sort by; `-` prefix = descending, e.g. `"-creation_time"` |

## Python API (inside execute_python_code only)

The underlying PyHPS client methods all take `**query_params`, so `fields`,
`limit`, `sort` etc. are passed as plain kwargs — but only in Python code:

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
