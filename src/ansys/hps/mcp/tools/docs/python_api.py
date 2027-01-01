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

"""PyHPS Python API reference — fallback for advanced workflows."""

PYTHON_API_TEXT = r"""
# Python API reference

**This is a fallback guide.** Prefer using MCP tools directly (see
`get_doc("Quickstart Guide")`). Use `execute_python_code(code=...)` only
when the dedicated MCP tools do not cover your workflow — for example,
custom parameter sweeps, multi-task pipelines, or fine-grained object
manipulation.

Inside `execute_python_code()`, the variable `client` is pre-connected.
See `get_doc("Object Types")` for type details.

Full Ansys HPS documentation:
https://ansyshelp.ansys.com/public/account/secured?returnurl=/Views/Secured/prod_page.html?pn=Ansys%20HPC%20Platform%20Services&prodver=1.3.0&lang=en

## Imports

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

## Workflow

### Step 1: Create project

```python
jms_api = JmsApi(client)
project = jms_api.create_project(Project(name="My Project", priority=1, active=True))
project_api = ProjectApi(client, project.id)
```

Pass `replace=True` to delete any existing project with the same name first.

### Step 2: Create files

```python
files = project_api.create_files(
    [
        File(
            name="script",
            evaluation_path="run.py",
            type="text/plain",
            src="/local/path/run.py",
        ),
        File(
            name="results",
            evaluation_path="results.json",
            type="application/json",
            collect=True,
            monitor=True,
        ),
    ]
)
file_ids = {f.name: f.id for f in files}
```

`src` = local path to upload. `evaluation_path` = filename on evaluator.
`collect=True` downloads after eval. `monitor=True` streams during eval.

### Step 3: Define parameters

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
        FloatParameterDefinition(name="weight", units="lbs", mode="output"),
    ]
)
```

`mode`: `"input"` or `"output"`. Inputs can have `lower_limit`, `upper_limit`, `default`.

### Step 4: Map parameters (optional)

Bind parameters to file content using key-value tokenization:

```python
mappings = project_api.create_parameter_mappings(
    [
        ParameterMapping(
            key_string='"height"',
            tokenizer=":",
            parameter_definition_id=params[0].id,
            file_id=file_ids["script"],
        ),
    ]
)
```

### Step 5: Define tasks

**`execution_level` is mandatory.** Mandatory fields: `name`, `execution_level`.

```python
task_def = project_api.create_task_definitions(
    [
        TaskDefinition(
            name="python_eval",
            software_requirements=[Software(name="Python", version="3.10")],
            execution_command="%executable% %file:script%",
            execution_level=0,
            max_execution_time=120.0,
            resource_requirements=ResourceRequirements(
                num_cores=1, memory=250 * 1024 * 1024, disk_space=50 * 1024 * 1024
            ),
            input_file_ids=[file_ids["script"]],
            output_file_ids=[file_ids["results"]],
            success_criteria=SuccessCriteria(
                return_code=0, require_all_output_files=True
            ),
        ),
    ]
)[0]
```

### Step 6: Define job

Tie parameters, task definitions, and mappings together:

```python
job_def = project_api.create_job_definitions(
    [
        JobDefinition(
            name="JobDef.1",
            active=True,
            parameter_definition_ids=[p.id for p in params],
            parameter_mapping_ids=[m.id for m in mappings],
            task_definition_ids=[task_def.id],
        ),
    ]
)[0]
```

### Step 7: Create jobs

Each job is one evaluation. `eval_status="pending"` submits immediately;
default `"inactive"` waits until updated.

```python
jobs = project_api.create_jobs(
    [
        Job(
            name="Job.0",
            values={"height": 50.0},
            eval_status="pending",
            job_definition_id=job_def.id,
        ),
        Job(
            name="Job.1",
            values={"height": 75.0},
            eval_status="pending",
            job_definition_id=job_def.id,
        ),
    ]
)
```

### Step 8: Query results

```python
done = project_api.get_jobs(eval_status="evaluated", fields="id,name,values")
tasks = project_api.get_tasks(job_id=done[0].id)
```

## eval_status values

inactive, pending, prolog, running, evaluated, failed, aborted, timeout
""".strip()
