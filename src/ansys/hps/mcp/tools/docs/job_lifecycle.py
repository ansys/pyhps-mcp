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

"""PyHPS job and task lifecycle guide."""

JOB_LIFECYCLE_TEXT = r"""
# Job and Task Lifecycle

## eval_status Flow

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

## Querying Jobs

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

## Querying Tasks

Each job creates one task per TaskDefinition (per execution level).

```python
tasks = project_api.get_tasks(job_id=job.id)
# task.eval_status — same states as jobs
# task.elapsed_time — execution duration in seconds
# task.evaluator_id — which evaluator ran it
# task.prolog_time, task.running_time — phase durations
```

## Waiting for Completion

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

## Re-submitting Failed Jobs

```python
failed = project_api.get_jobs(eval_status="failed")
for j in failed:
    j.eval_status = "pending"
project_api.update_jobs(failed)
```

## Aborting Jobs

Abort by setting the job's `eval_status` to `"aborted"`. The evaluator
detects this and stops the running tasks — there is no direct task-level
abort command.

```python
running = project_api.get_jobs(eval_status=["pending", "prolog", "running"])
for j in running:
    j.eval_status = "aborted"
project_api.update_jobs(running)
```

## Evaluator Ownership

Once a task enters `prolog` or `running`, it is fully under the control
of the evaluator. Do **not** attempt to modify tasks or their files
while in these states — changes will be ignored or cause conflicts.
To stop execution, abort the **job** (see above); the evaluator will
handle task cleanup.

## Success Criteria

Set on TaskDefinition to define what "evaluated" means:

```python
SuccessCriteria(
    return_code=0,                    # process exit code must be 0
    require_all_output_files=True,    # all output files must exist
    required_output_file_ids=[...],   # specific files required
    required_output_parameter_ids=[...],  # specific params must have values
    expressions=["value > 0"],        # custom boolean expressions
)
```

## Copying Jobs

Duplicate jobs (e.g., to re-run with different params):

```python
new_jobs = project_api.copy_jobs(
    jobs=original_jobs,
    wait=True,  # blocks until copy completes
)
```
""".strip()
