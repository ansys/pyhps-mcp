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

"""HPS object lifecycle guide — updating, deleting, and chaining."""

LIFECYCLE_TEXT = r"""
# PyHPS Object Lifecycle

## Updating

Modify attributes, then call `update_*`. All accept lists, return updated objects.

```python
# Project (singular)
project.name = "Renamed"; project = jms_api.update_project(project)

# Job definitions, task definitions, files, params, mappings (list)
job_def.active = False
job_def = project_api.update_job_definitions([job_def])[0]

task_def.max_execution_time = 300.0
task_def = project_api.update_task_definitions([task_def])[0]

# Re-submit failed jobs
failed = project_api.get_jobs(eval_status="failed")
for j in failed: j.eval_status = "pending"
project_api.update_jobs(failed)

# Abort running jobs
running = project_api.get_jobs(eval_status="running")
for j in running: j.eval_status = "aborted"
project_api.update_jobs(running)

# Re-upload file content
file_obj.src = "/path/to/new_version.py"
project_api.update_files([file_obj])
```

## Deleting

Deleting a project removes **all children** (jobs, tasks, files, definitions).

```python
jms_api.delete_project(project)                    # project + all children
project_api.delete_jobs(jobs_list)                  # specific jobs
project_api.delete_files([file_obj])                # files
project_api.delete_task_definitions([task_def])      # task defs
project_api.delete_job_definitions([job_def])        # job defs
project_api.delete_parameter_definitions([param])    # param defs
project_api.delete_parameter_mappings([mapping])     # mappings
```

## Useful Patterns

```python
# Recreate project (delete + create)
project = jms_api.create_project(Project(name="My Project", active=True), replace=True)

# Copy a project
new_project_id = project_api.copy_project()

# Copy job definitions to another project
project_api.copy_job_definitions([job_def], target_project_id=other.id)
```
""".strip()

