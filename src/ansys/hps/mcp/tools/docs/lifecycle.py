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

"""HPS object lifecycle guide — updating, deleting, and chaining."""

LIFECYCLE_TEXT = r"""
# PyHPS object lifecycle

## Updating

Modify attributes, then call `update_*`. All accept lists, return updated objects.

```python
# Project (singular)
project.name = "Renamed"
project = jms_api.update_project(project)

# Job definitions, task definitions, files, params, mappings (list)
job_def.active = False
job_def = project_api.update_job_definitions([job_def])[0]

task_def.max_execution_time = 300.0
task_def = project_api.update_task_definitions([task_def])[0]

# Re-submit failed jobs
failed = project_api.get_jobs(eval_status="failed")
for j in failed:
    j.eval_status = "pending"
project_api.update_jobs(failed)

# Abort running jobs
running = project_api.get_jobs(eval_status="running")
for j in running:
    j.eval_status = "aborted"
project_api.update_jobs(running)

# Re-upload file content
file_obj.src = "/path/to/new_version.py"
project_api.update_files([file_obj])
```

## Deleting

Deleting a project removes **all children** (jobs, tasks, files, definitions).

```python
jms_api.delete_project(project)  # project + all children
project_api.delete_jobs(jobs_list)  # specific jobs
project_api.delete_files([file_obj])  # files
project_api.delete_task_definitions([task_def])  # task defs
project_api.delete_job_definitions([job_def])  # job defs
project_api.delete_parameter_definitions([param])  # param defs
project_api.delete_parameter_mappings([mapping])  # mappings
```

## Useful patterns

```python
# Recreate project (delete + create)
project = jms_api.create_project(Project(name="My Project", active=True), replace=True)

# Copy a project
new_project_id = project_api.copy_project()

# Copy job definitions to another project
project_api.copy_job_definitions([job_def], target_project_id=other.id)
```
""".strip()
