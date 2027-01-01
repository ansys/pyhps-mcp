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

"""HPS multi-task workflow guide — passing data between sequential tasks."""

MULTI_TASK_TEXT = r"""
# PyHPS multi-task workflows

## execution_level

- Same `execution_level` → run **in parallel**
- Different levels → run **sequentially** (lower first)
- Level 0 must complete before level 1 starts. Follow the same order for higher levels.

## Passing files between tasks

Make a file the **output** of a level-0 task and **input** of a level-1 task.
The evaluator handles the handoff automatically.

## Placeholders

| Placeholder          | Expands to                          |
|----------------------|-------------------------------------|
| `%executable%`       | Path to the software executable     |
| `%file:file_name%`   | Path to a registered file (by name) |
| `%param:param_name%` | Value of a parameter                |

## Example: Two-step pipeline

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

## Parallel versus sequential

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
