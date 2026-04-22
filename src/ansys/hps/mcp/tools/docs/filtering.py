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

"""HPS filtering, sorting and pagination guide."""

FILTERING_TEXT = r"""
# PyHPS Filtering, Sorting & Pagination

All `get_*` methods accept `**query_params` passed directly to the REST API.

## Operators

Syntax: `field.operator=value`. No operator means equals.
Multiple filters combine with AND. Dot-suffixed keys need `**{}` unpacking.

| Suffix       | Meaning            | Example                                      |
|--------------|--------------------|----------------------------------------------|
| *(none)*     | equals             | `eval_status="evaluated"`                    |
| `.ne`        | not equal          | `**{"eval_status.ne": "pending"}`            |
| `.lt`        | less than          | `**{"fitness.lt": 1.8}`                      |
| `.le`        | less than or equal | `**{"fitness.le": 1.8}`                      |
| `.gt`        | greater than       | `**{"fitness.gt": 0.5}`                      |
| `.ge`        | greater or equal   | `**{"fitness.ge": 0.5}`                      |
| `.in`        | in list            | `**{"eval_status.in": "evaluated,failed"}`   |
| `.contains`  | substring          | `**{"name.contains": "sim"}`                 |
| `.icontains` | substring (no case)| `**{"name.icontains": "SIM"}`                |

Pass a Python list for in-list: `eval_status=["prolog", "running"]`.

Nested properties are supported: `**{"task_definition.resource_requirements.platform": "windows"}`.

## Fields, Sorting, Pagination

```python
# Field selection (id always included)
get_jobs(fields="id,name,eval_status")
get_jobs(fields=["id", "values"])
get_jobs(fields="all")              # default when Client(all_fields=True)

# Sorting: - prefix = descending, default = creation_time
get_jobs(sort="name")
get_jobs(sort="-creation_time")
get_jobs(sort=["-creation_time", "name"])
get_jobs(sort="-values.temperature")  # sort by param value

# Pagination
get_jobs(limit=10, offset=20)
```

## Example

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
