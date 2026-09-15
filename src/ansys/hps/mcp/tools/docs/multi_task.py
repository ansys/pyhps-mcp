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

"""HPS multi-task workflow guide — passing data between sequential tasks."""

MULTI_TASK_TEXT = r"""
# PyHPS Multi-Task Workflows

## execution_level

- Same `execution_level` → run **in parallel**
- Different levels → run **sequentially** (lower first)
- Level 0 must complete before level 1 starts, etc.

## Passing Files Between Tasks

Make a file the **output** of a level-0 task and **input** of a level-1 task.
The evaluator handles the handoff automatically.

## Placeholders

| Placeholder          | Expands to                          |
|----------------------|-------------------------------------|
| `%executable%`       | Path to the software executable     |
| `%file:file_name%`   | Path to a registered file (by name) |
| `%param:param_name%` | Value of a parameter                |

## Example: 2-Step Pipeline

```python
files = project_api.create_files(
    [
        File(
            name="script1",
            evaluation_path="step1.py",
            type="text/plain",
            src="step1.py",
        ),
        File(
            name="script2",
            evaluation_path="step2.py",
            type="text/plain",
            src="step2.py",
        ),
        File(name="intermediate", evaluation_path="data.json", type="application/json"),
        File(
            name="output",
            evaluation_path="result.json",
            type="application/json",
            collect=True,
        ),
    ]
)
fids = {f.name: f.id for f in files}

td1, td2 = project_api.create_task_definitions(
    [
        TaskDefinition(
            name="step_1",
            execution_level=0,
            execution_command="%executable% %file:script1%",
            software_requirements=[Software(name="Python", version="3.10")],
            input_file_ids=[fids["script1"]],
            output_file_ids=[fids["intermediate"]],
            max_execution_time=60.0,
        ),
        TaskDefinition(
            name="step_2",
            execution_level=1,
            execution_command="%executable% %file:script2%",
            software_requirements=[Software(name="Python", version="3.10")],
            input_file_ids=[fids["script2"], fids["intermediate"]],
            output_file_ids=[fids["output"]],
            max_execution_time=60.0,
        ),
    ]
)
```

Step 1 writes `data.json`, step 2 reads it. Both go in the same
`JobDefinition.task_definition_ids`. The file's `evaluation_path`
determines the filename on disk.

## Parallel vs Sequential

```python
# Parallel (same level)
TaskDefinition(name="a", execution_level=0, ...)
TaskDefinition(name="b", execution_level=0, ...)

# Sequential (different levels)
TaskDefinition(name="first", execution_level=0, ...)
TaskDefinition(name="second", execution_level=1, ...)

# Mixed: a+b parallel, then c
TaskDefinition(name="a", execution_level=0, ...)
TaskDefinition(name="b", execution_level=0, ...)
TaskDefinition(name="c", execution_level=1, ...)
```
""".strip()
