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

"""HPS quickstart context tool."""

from ansys.hps.mcp import app

QUICKSTART_TEXT = r"""
# PyHPS Quickstart — Writing Scripts for Ansys HPS

## Overview

Ansys HPC Platform Services (HPS) manages simulation workloads.  The hierarchy is:

    Project → JobDefinition → Jobs (with parameter values)
                ↕                    ↕
          TaskDefinition(s)      Task(s)  (auto-created per job)
                ↕
            File(s)  (input/output, attached to task definitions)

A **Client** object is already connected and available as `client`.

## Key Imports

```python
from ansys.hps.client import JmsApi
from ansys.hps.client.jms import (
    File,
    FloatParameterDefinition,
    IntParameterDefinition,
    StringParameterDefinition,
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
```

## Step-by-Step Workflow

### 1. Create a Project

```python
jms_api = JmsApi(client)
project = jms_api.create_project(Project(name="My Project", priority=1, active=True))
project_api = ProjectApi(client, project.id)
```

`replace=True` can be passed to `create_project()` to delete any existing project
with the same name before creating the new one.

### 2. Upload Files

Files are registered in the project, with optional `src` for upload.
`evaluation_path` is the filename as seen by the evaluator (worker).

```python
files = project_api.create_files(
    [
        File(
            name="input_script",
            evaluation_path="run.py",
            type="text/plain",
            src="/local/path/to/run.py",  # local file to upload
        ),
        File(
            name="results",
            evaluation_path="results.json",
            type="application/json",
            collect=True,  # download after evaluation
            monitor=True,  # stream updates during evaluation
        ),
    ]
)
file_ids = {f.name: f.id for f in files}
```

`type` is a MIME type.  Common values: `text/plain`, `application/json`,
`application/x-python-code`, `image/jpeg`.

Set `collect=True` on output files you want downloaded after evaluation.
Set `monitor=True` on files you want to stream during evaluation.

### 3. Define Parameters

Parameters define the inputs and outputs of each job.

```python
params = project_api.create_parameter_definitions(
    [
        FloatParameterDefinition(
            name="height",
            lower_limit=10,
            upper_limit=100,
            default=30,
            units="in",
            mode="input",
        ),
        FloatParameterDefinition(
            name="weight",
            units="lbs",
            mode="output",
        ),
        IntParameterDefinition(
            name="steps",
            lower_limit=1,
            upper_limit=1000,
            default=100,
            mode="input",
        ),
        StringParameterDefinition(
            name="solver",
            value_list=["fast", "accurate"],
            default='"fast"',
            mode="input",
        ),
    ]
)
```

`mode` is `"input"` or `"output"`.  Input parameters can have
`lower_limit`, `upper_limit`, and `default`.

### 4. Define Parameter Mappings (optional)

Parameter mappings bind parameters to file content using key-value tokenization:

```python
mappings = project_api.create_parameter_mappings(
    [
        ParameterMapping(
            key_string='"height"',
            tokenizer=":",
            parameter_definition_id=params[0].id,
            file_id=file_ids["input_script"],
        ),
    ]
)
```

### 5. Create Task Definitions

A task definition describes one execution step (e.g. one solver run).
**``execution_level`` is mandatory** (the server rejects task definitions without it).

```python
task_def = project_api.create_task_definitions(
    [
        TaskDefinition(
            name="python_eval",
            software_requirements=[Software(name="Python", version="3.10")],
            execution_command="%executable% %file:input_script%",
            execution_level=0,  # 0 = all at same level run in parallel
            max_execution_time=120.0,  # seconds
            resource_requirements=ResourceRequirements(
                num_cores=1,
                memory=250 * 1024 * 1024,  # bytes
                disk_space=50 * 1024 * 1024,  # bytes
            ),
            input_file_ids=[file_ids["input_script"]],
            output_file_ids=[file_ids["results"]],
            success_criteria=SuccessCriteria(
                return_code=0,
                require_all_output_files=True,
            ),
        ),
    ]
)[0]
```

For an **execution script** workflow (script reads/writes params directly):
```python
task_def = TaskDefinition(
    name="python_eval",
    software_requirements=[Software(name="Python", version="3.10")],
    use_execution_script=True,
    execution_script_id=file_ids["exec_script"],
    execution_level=0,
    max_execution_time=60.0,
    input_file_ids=[file_ids["input_script"]],
    success_criteria=SuccessCriteria(
        return_code=0,
        require_all_output_parameters=True,
    ),
)
```

Multiple task definitions with different `execution_level` values run sequentially
(lower levels first).  Same level = parallel.

**Mandatory fields:** `name`, `execution_level`.
Other fields (`software_requirements`, `execution_command`, `max_execution_time`,
`resource_requirements`, `input_file_ids`, `output_file_ids`, `success_criteria`)
are optional but strongly recommended for a working evaluation.

#### Chaining Tasks — Passing Files Between Steps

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
        File(name="final_output", evaluation_path="result.json", type="application/json", collect=True),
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

### 6. Create a Job Definition

A job definition ties together parameters, task definitions, and mappings.

```python
job_def = project_api.create_job_definitions(
    [
        JobDefinition(
            name="JobDefinition.1",
            active=True,
            parameter_definition_ids=[p.id for p in params],
            parameter_mapping_ids=[m.id for m in mappings],  # optional
            task_definition_ids=[task_def.id],
        ),
    ]
)[0]
```

### 7. Create Jobs (Design Points)

Each job is one evaluation with specific input values.
Set `eval_status="pending"` to submit immediately, or omit it (defaults to
`"inactive"` — the job won't be evaluated until you update it to `"pending"`).

```python
jobs = project_api.create_jobs(
    [
        Job(
            name="Job.0",
            values={"height": 50.0, "steps": 200},
            eval_status="pending",
            job_definition_id=job_def.id,
        ),
        Job(
            name="Job.1",
            values={"height": 75.0, "steps": 500},
            eval_status="pending",
            job_definition_id=job_def.id,
        ),
    ]
)
```

### 8. Query Results

```python
# Get jobs with their current status
jobs = project_api.get_jobs(fields="id,name,eval_status,values")

# Filter by eval_status
done = project_api.get_jobs(eval_status="evaluated")
failed = project_api.get_jobs(eval_status="failed")

# Get tasks for a specific job
tasks = project_api.get_tasks(job_id=jobs[0].id)
```

## eval_status Values

| Status     | Meaning                              |
|------------|--------------------------------------|
| inactive   | Not submitted for evaluation         |
| pending    | Queued, waiting for resources        |
| prolog     | Preparing for execution              |
| running    | Currently executing                  |
| evaluated  | Completed successfully               |
| failed     | Evaluation failed                    |
| aborted    | Cancelled by user                    |
| timeout    | Exceeded max_execution_time          |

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

## Useful Patterns

```python
# List all projects
projects = JmsApi(client).get_projects()

# Get a project by name
projects = JmsApi(client).get_projects(name="My Project")

# Recreate a project (delete existing with same name first)
project = jms_api.create_project(Project(name="My Project", active=True), replace=True)

# Get specific fields for efficiency
jobs = project_api.get_jobs(fields="id,name,eval_status,values")
```

## Important Notes

- The `client` variable is pre-connected and ready to use.
- File `src` paths must be accessible from where the MCP server runs.
- `evaluation_path` is relative to the evaluator's working directory.
- Jobs are auto-assigned tasks based on their `job_definition_id`.
- Use `replace=True` on `create_project()` to overwrite existing projects by name.
- Use `fields="id,name,eval_status"` on get queries for efficiency.
""".strip()


@app.tool()
def get_context_quickstart() -> str:
    """Return a quickstart guide for writing Python scripts with the PyHPS client.

    The guide explains the full workflow: creating projects, uploading files,
    defining parameters, task definitions, job definitions, and submitting jobs.

    Returns
    -------
    str
        Markdown-formatted quickstart guide.

    """
    return QUICKSTART_TEXT
