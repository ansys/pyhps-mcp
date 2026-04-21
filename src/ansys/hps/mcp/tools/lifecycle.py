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

"""HPS object lifecycle context tool — updating, deleting, and chaining."""

from ansys.hps.mcp import app

LIFECYCLE_TEXT = r"""
# PyHPS Object Lifecycle — Updating, Deleting, and Chaining Tasks

## Updating Objects

Fetch objects, modify attributes, then call the matching `update_*` method.
Update methods accept a list and return the updated objects.

```python
# Update a project
project.name = "Renamed Project"
project.priority = 5
project = jms_api.update_project(project)

# Update job definitions
job_def.active = False
job_def = project_api.update_job_definitions([job_def])[0]

# Update task definitions
task_def.max_execution_time = 300.0
task_def = project_api.update_task_definitions([task_def])[0]

# Re-submit failed jobs (change eval_status)
failed_jobs = project_api.get_jobs(eval_status="failed")
for j in failed_jobs:
    j.eval_status = "pending"
project_api.update_jobs(failed_jobs)

# Abort running jobs
running = project_api.get_jobs(eval_status="running")
for j in running:
    j.eval_status = "aborted"
project_api.update_jobs(running)

# Update files (re-upload content)
file_obj.src = "/path/to/new_version.py"
project_api.update_files([file_obj])

# Update parameter definitions
param.upper_limit = 200.0
project_api.update_parameter_definitions([param])

# Update parameter mappings
mapping.tokenizer = "="
project_api.update_parameter_mappings([mapping])

# Update tasks
task.eval_status = "pending"
project_api.update_tasks([task])
```

## Deleting Objects

Delete methods accept a list of objects (or a single object for projects).
**Deleting a project removes all its children** (jobs, tasks, files, definitions).

```python
# Delete a project and everything inside it
jms_api.delete_project(project)

# Delete specific jobs
jobs_to_remove = project_api.get_jobs(eval_status="failed")
project_api.delete_jobs(jobs_to_remove)

# Delete files
project_api.delete_files([file_obj])

# Delete task definitions
project_api.delete_task_definitions([task_def])

# Delete job definitions
project_api.delete_job_definitions([job_def])

# Delete parameter definitions
project_api.delete_parameter_definitions([param])

# Delete parameter mappings
project_api.delete_parameter_mappings([mapping])
```

## Chaining Tasks — Passing Files Between Steps

To chain tasks sequentially, use different `execution_level` values and share
file IDs.  A file that is the **output** of one task can be the **input** of
the next:

```python
# Shared intermediate file — written by step 1, read by step 2
files = project_api.create_files(
    [
        File(name="script1", evaluation_path="step1.py", type="text/plain", src="step1.py"),
        File(name="script2", evaluation_path="step2.py", type="text/plain", src="step2.py"),
        File(
            name="intermediate",
            evaluation_path="intermediate.json",
            type="application/json",
        ),
        File(
            name="final_output",
            evaluation_path="result.json",
            type="application/json",
            collect=True,
        ),
    ]
)
fids = {f.name: f.id for f in files}

td1 = TaskDefinition(
    name="step_1",
    execution_level=0,
    execution_command="%executable% %file:script1%",
    input_file_ids=[fids["script1"]],
    output_file_ids=[fids["intermediate"]],
    software_requirements=[Software(name="Python", version="3.10")],
    max_execution_time=60.0,
)
td2 = TaskDefinition(
    name="step_2",
    execution_level=1,
    execution_command="%executable% %file:script2%",
    input_file_ids=[fids["script2"], fids["intermediate"]],
    output_file_ids=[fids["final_output"]],
    software_requirements=[Software(name="Python", version="3.10")],
    max_execution_time=60.0,
)
td1, td2 = project_api.create_task_definitions([td1, td2])
```

Step 1 (`execution_level=0`) runs first and writes `intermediate.json`.
Step 2 (`execution_level=1`) runs next and reads `intermediate.json` as input.
Both task definitions are included in the same `JobDefinition.task_definition_ids`.

## Useful Patterns

```python
# Recreate a project (delete existing with same name first)
project = jms_api.create_project(
    Project(name="My Project", active=True), replace=True
)

# Get specific fields for efficiency
jobs = project_api.get_jobs(fields="id,name,eval_status,values")

# Copy a project
new_project_id = project_api.copy_project()

# Copy job definitions
new_ids = project_api.copy_job_definitions(
    [job_def], target_project_id=other_project.id
)
```
""".strip()


@app.tool()
def get_context_object_lifecycle() -> str:
    """Return a guide on updating, deleting, and chaining HPS objects.

    Covers the full lifecycle of HPS resources after creation: modifying
    attributes, re-submitting jobs, deleting resources, and chaining
    task definitions with shared files.

    Returns
    -------
    str
        Markdown-formatted lifecycle guide.

    """
    return LIFECYCLE_TEXT
