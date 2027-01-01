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

"""PyHPS job and task lifecycle guide."""

JOB_LIFECYCLE_TEXT = r"""
# Job and task lifecycle

## eval_status flow

```
inactive → pending → prolog → running → evaluated
                                      → failed
                                      → timeout
                                      → aborted
```

- `inactive`: Created but not submitted. Set `eval_status="pending"` to submit.
- `pending`: Queued, waiting for an evaluator.
- `prolog`: Evaluator picked it up, preparing the task's working directory.
- `running`: Execution in progress.
- `evaluated`: Completed successfully (success criteria met).
- `failed`: Execution error or success criteria not met.
- `timeout`: Exceeded `max_execution_time`.
- `aborted`: Cancelled by user.

## Querying jobs

```python
# All jobs in a project
jobs = project_api.get_jobs()

# Filter by status
done = project_api.get_jobs(eval_status="evaluated")
active = project_api.get_jobs(eval_status=["pending", "prolog", "running"])
failed = project_api.get_jobs(eval_status="failed")

# With fields, sorting, pagination
jobs = project_api.get_jobs(
    eval_status="evaluated",
    fields=["id", "name", "values", "elapsed_time"],
    sort="-creation_time",
    limit=20,
)
```

## Querying tasks

Each job creates one task per TaskDefinition (per execution level).

```python
tasks = project_api.get_tasks(job_id=job.id)
# task.eval_status — same states as jobs
# task.elapsed_time — execution duration in seconds
# task.evaluator_id — which evaluator ran it
# task.prolog_time, task.running_time — phase durations
```

## Waiting for completion

```python
import time

while True:
    pending = project_api.get_jobs(
        eval_status=["pending", "prolog", "running"],
        fields=["id"],
        limit=1,
    )
    if not pending:
        break
    time.sleep(5)

# Or use sync_jobs (blocks until jobs reach terminal state)
project_api.sync_jobs(jobs)
```

## Re-submitting failed jobs

```python
failed = project_api.get_jobs(eval_status="failed")
for j in failed:
    j.eval_status = "pending"
project_api.update_jobs(failed)
```

## Aborting jobs

Abort by setting the job's `eval_status` to `"aborted"`. The evaluator
detects this and stops the running tasks — there is no direct task-level
abort command.

```python
running = project_api.get_jobs(eval_status=["pending", "prolog", "running"])
for j in running:
    j.eval_status = "aborted"
project_api.update_jobs(running)
```

## Evaluator ownership

Once a task enters `prolog` or `running`, it is fully under the control
of the evaluator. Do **not** attempt to modify tasks or their files
while in these states — changes will be ignored or cause conflicts.
To stop execution, abort the **job** (see above); the evaluator will
handle task cleanup.

## Success criteria

Set on TaskDefinition to define what "evaluated" means:

```python
SuccessCriteria(
    return_code=0,  # process exit code must be 0
    require_all_output_files=True,  # all output files must exist
    required_output_file_ids=[...],  # specific files required
    required_output_parameter_ids=[...],  # specific params must have values
    expressions=["value > 0"],  # custom boolean expressions
)
```

## Copying jobs

Duplicate jobs (for example, to re-run with different parameters):

```python
new_jobs = project_api.copy_jobs(
    jobs=original_jobs,
    wait=True,  # blocks until copy completes
)
```
""".strip()
