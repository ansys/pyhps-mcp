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

"""HPS multi-step workflow context tool."""

from ansys.hps.mcp import app

MULTI_STEP_TEXT = r"""
# PyHPS Multi-Step Workflows — Passing Data Between Tasks

## Overview

A job can contain **multiple task definitions** that run in sequence or in
parallel.  Data is passed between tasks through **shared files** and
**parameter mappings**.

## execution_level Controls Ordering

- Tasks with the **same** `execution_level` run **in parallel**.
- Tasks with **different** `execution_level` values run **sequentially**
  (lower levels first).
- All tasks at level 0 must complete before level 1 starts, etc.

## How Files Flow Between Tasks

A file registered in the project can appear as:
- `input_file_ids` of a task definition — downloaded before execution.
- `output_file_ids` of a task definition — uploaded after execution.

To pass data from step 1 to step 2, make the file an **output** of the
level-0 task and an **input** of the level-1 task.  The evaluator
automatically makes completed output files available as inputs to the
next level.

## execution_command Placeholders

The `execution_command` string supports placeholders:

| Placeholder               | Expands to                                  |
|---------------------------|---------------------------------------------|
| `%executable%`            | Path to the software executable             |
| `%file:file_name%`        | Path to a registered file (by name)         |
| `%param:param_name%`      | Value of a parameter                        |

Example: `"%executable% %file:eval_script% %file:input_data% 0"`

## Complete Multi-Step Example

This example sets up 3 sequential tasks, each reading a JSON input and
producing text + JSON output.  Each task's execution script (`eval.py`)
reads its input file, does some computation, and writes results.

```python
from ansys.hps.client import JmsApi
from ansys.hps.client.jms import (
    File,
    IntParameterDefinition,
    Job,
    JobDefinition,
    ParameterMapping,
    Project,
    ProjectApi,
    ResourceRequirements,
    Software,
    SuccessCriteria,
    TaskDefinition,
)

jms_api = JmsApi(client)
project = jms_api.create_project(Project(name="Multi-Step Example", active=True))
project_api = ProjectApi(client, project.id)

num_steps = 3

# --- Files ---
files = []
for i in range(num_steps):
    # Input JSON for this step
    files.append(
        File(
            name=f"td{i}_input",
            evaluation_path=f"td{i}_input.json",
            type="application/json",
            src="input.json",
        )
    )
    # Evaluation script (same script reused for each step)
    files.append(
        File(
            name=f"td{i}_pyscript",
            evaluation_path="eval.py",
            type="text/plain",
            src="eval.py",
        )
    )
    # Output text (collected + monitored)
    files.append(
        File(
            name=f"td{i}_results",
            evaluation_path=f"td{i}_results.txt",
            type="text/plain",
            collect=True,
            monitor=True,
        )
    )
    # Output JSON (collected, used for parameter extraction)
    files.append(
        File(
            name=f"td{i}_results_json",
            evaluation_path=f"td{i}_results.json",
            type="application/json",
            collect=True,
        )
    )

files = project_api.create_files(files)
file_ids = {f.name: f.id for f in files}

# --- Parameters (per step) ---
params = []
mappings = []
for i in range(num_steps):
    step_params = [
        IntParameterDefinition(name=f"period{i}", lower_limit=1, upper_limit=5, mode="input"),
        IntParameterDefinition(name=f"duration{i}", lower_limit=1, upper_limit=30, mode="input"),
        IntParameterDefinition(name=f"steps{i}", mode="output"),
    ]
    step_params = project_api.create_parameter_definitions(step_params)
    params.extend(step_params)

    # Map input params to the input JSON file
    mappings.append(
        ParameterMapping(
            key_string='"period"',
            tokenizer=":",
            parameter_definition_id=step_params[0].id,
            file_id=file_ids[f"td{i}_input"],
        )
    )
    mappings.append(
        ParameterMapping(
            key_string='"duration"',
            tokenizer=":",
            parameter_definition_id=step_params[1].id,
            file_id=file_ids[f"td{i}_input"],
        )
    )
    # Map output param from the result JSON
    mappings.append(
        ParameterMapping(
            key_string='"steps"',
            tokenizer=":",
            parameter_definition_id=step_params[2].id,
            file_id=file_ids[f"td{i}_results_json"],
        )
    )

mappings = project_api.create_parameter_mappings(mappings)

# --- Task Definitions (one per step, sequential via execution_level) ---
task_defs = []
for i in range(num_steps):
    cmd = f"%executable% %file:td{i}_pyscript% %file:td{i}_input% {i}"
    task_defs.append(
        TaskDefinition(
            name=f"td{i}_py_eval",
            execution_command=cmd,
            execution_level=i,  # sequential: 0, 1, 2
            software_requirements=[Software(name="Python", version="3.10")],
            resource_requirements=ResourceRequirements(num_cores=0.5, memory=100 * 1024 * 1024),
            max_execution_time=60.0,
            input_file_ids=[file_ids[f"td{i}_pyscript"], file_ids[f"td{i}_input"]],
            output_file_ids=[file_ids[f"td{i}_results"], file_ids[f"td{i}_results_json"]],
            store_output=True,
            success_criteria=SuccessCriteria(return_code=0, require_all_output_files=True),
        )
    )
task_defs = project_api.create_task_definitions(task_defs)

# --- Job Definition ---
job_def = project_api.create_job_definitions(
    [
        JobDefinition(
            name="multi_step_job",
            active=True,
            parameter_definition_ids=[p.id for p in params],
            parameter_mapping_ids=[m.id for m in mappings],
            task_definition_ids=[td.id for td in task_defs],
        )
    ]
)[0]

# --- Jobs ---
jobs = project_api.create_jobs(
    [
        Job(
            name=f"Job.{i}",
            values={f"period{s}": 2, f"duration{s}": 10 for s in range(num_steps)},
            eval_status="pending",
            job_definition_id=job_def.id,
        )
        for i in range(5)
    ]
)
```

## Passing Output Files as Input to the Next Step

When tasks at different execution levels share a file (one produces it,
the next consumes it), the evaluator handles the handoff automatically:

```python
# Step 1 produces "intermediate.json"
td_step1 = TaskDefinition(
    name="step_1",
    execution_level=0,
    output_file_ids=[fids["intermediate"]],
    ...
)

# Step 2 consumes "intermediate.json"
td_step2 = TaskDefinition(
    name="step_2",
    execution_level=1,
    input_file_ids=[fids["intermediate"], fids["step2_script"]],
    ...
)
```

The file's `evaluation_path` determines the filename on disk.  Both tasks
see `intermediate.json` in their working directory.

## Updating Task Files at Runtime

You can update which files a task uses **after** creation by modifying
`input_file_ids` and `output_file_ids` on the task objects:

```python
tasks = project_api.get_tasks(job_id=job.id)
for task in tasks:
    # Replace input files
    task.input_file_ids = [new_input_file.id, new_script_file.id]
    # Add extra output files
    task.output_file_ids = [original_output.id, new_extra_output.id]
project_api.update_tasks(tasks)
```

## Parallel vs Sequential

```python
# All 3 tasks run in PARALLEL (same level)
td_a = TaskDefinition(name="a", execution_level=0, ...)
td_b = TaskDefinition(name="b", execution_level=0, ...)
td_c = TaskDefinition(name="c", execution_level=0, ...)

# Tasks run SEQUENTIALLY (different levels)
td_first = TaskDefinition(name="first", execution_level=0, ...)
td_second = TaskDefinition(name="second", execution_level=1, ...)
td_third = TaskDefinition(name="third", execution_level=2, ...)

# Mixed: a+b in parallel, then c after both finish
td_a = TaskDefinition(name="a", execution_level=0, ...)
td_b = TaskDefinition(name="b", execution_level=0, ...)
td_c = TaskDefinition(name="c", execution_level=1, ...)
```
""".strip()


@app.tool()
def get_context_multi_task() -> str:
    """Return a guide on multi-step HPS workflows and passing data between tasks.

    Covers execution_level ordering, file sharing between sequential tasks,
    execution_command placeholders, parameter mappings per step, and
    updating task files at runtime.

    Returns
    -------
    str
        Markdown-formatted multi-step workflow guide.

    """
    return MULTI_STEP_TEXT
