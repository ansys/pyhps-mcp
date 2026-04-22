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

"""Optimization workflow guide — running design optimization on existing HPS projects."""

OPTIMIZATION_TEXT = r"""
# Optimization of Existing HPS Projects

This guide describes how to set up and run a design optimization on an
existing HPS project that already has parameterized job definitions,
evaluated jobs, and working evaluators.

## Prerequisites

- An existing HPS project with:
  - A job definition with input parameter definitions (design variables)
  - Output parameter definitions (objectives/constraints)
  - At least one successfully evaluated job (proves the simulation works)
  - Active evaluators that can run the jobs

## Step 1: Discover the Project Structure

```python
from ansys.hps.client.jms import JmsApi, ProjectApi

jms_api = JmsApi(client)
projects = jms_api.get_projects(name="My Project")
project = projects[0]
project_api = ProjectApi(client, project.id)
```

### Identify Design Variables and Outputs

```python
job_defs = project_api.get_job_definitions()
job_def = job_defs[0]
job_def_id = job_def.id

# Get parameter definitions to understand inputs/outputs
param_defs = project_api.get_parameter_definitions()
for p in param_defs:
    print(f"{p.name}: mode={p.mode}, type={p.type}")
    if hasattr(p, 'lower_limit'):
        print(f"  bounds: [{p.lower_limit}, {p.upper_limit}]")
```

Inputs with `mode="input"` are **design variables**.
Outputs with `mode="output"` are **objectives/constraints**.

### Classify Parameter Types

HPS supports several parameter definition types. The optimizer must
handle each type differently:

| Class                        | Python type | Optimizer treatment             |
|------------------------------|-------------|---------------------------------|
| `FloatParameterDefinition`   | `float`     | Continuous **or** discrete (see below) |
| `IntParameterDefinition`     | `int`       | Integer variable with bounds           |
| `BoolParameterDefinition`    | `bool`      | Binary variable (0 or 1)               |
| `StringParameterDefinition`  | `str`       | Categorical / discrete variable        |

**Float parameters can be discrete.** A `FloatParameterDefinition` is
continuous only when it has plain `lower_limit` / `upper_limit` bounds.
It becomes discrete when:
- `value_list` is set — an explicit list of allowed values, or
- `step` is set — values must be multiples of `step` within the bounds.

Inspect the concrete type **and** these attributes to decide how to
encode each parameter for the optimizer:

```python
from ansys.hps.client.jms import (
    FloatParameterDefinition,
    IntParameterDefinition,
    BoolParameterDefinition,
    StringParameterDefinition,
)

continuous_vars = []
integer_vars = []
discrete_vars = []

for p in param_defs:
    if p.mode != "input":
        continue
    if isinstance(p, FloatParameterDefinition):
        if getattr(p, "value_list", None):
            # Explicit set of allowed float values
            discrete_vars.append({
                "name": p.name,
                "choices": p.value_list,
            })
        elif getattr(p, "step", None):
            # Stepped float — generate allowed values from bounds + step
            import numpy as np
            choices = list(np.arange(p.lower_limit, p.upper_limit + p.step, p.step))
            discrete_vars.append({
                "name": p.name,
                "choices": choices,
            })
        else:
            # Truly continuous
            continuous_vars.append({
                "name": p.name,
                "lower": p.lower_limit,
                "upper": p.upper_limit,
                "default": p.default,
            })
    elif isinstance(p, IntParameterDefinition):
        integer_vars.append({
            "name": p.name,
            "lower": p.lower_limit,
            "upper": p.upper_limit,
        })
    elif isinstance(p, BoolParameterDefinition):
        discrete_vars.append({
            "name": p.name,
            "choices": [True, False],
        })
    elif isinstance(p, StringParameterDefinition):
        # String params are typically categorical.
        # Determine allowed values from existing evaluated jobs.
        discrete_vars.append({
            "name": p.name,
            "choices": None,  # populate from data
        })
```

**Key considerations:**

- **Continuous** (`float` without `value_list` or `step`): Use directly
  as real-valued variables with `lower_limit` / `upper_limit` bounds.
  Apply crossover and mutation operators suited for continuous spaces.
- **Discrete float** (`float` with `value_list` or `step`): Treat as a
  finite set of allowed values. Map to integer indices for the optimizer
  and convert back when creating jobs. Use swap/random-reset mutation.
- **Integer** (`int`): Treat as bounded integers. Round or floor after
  mutation. Some optimizers have native integer support.
- **Boolean** (`bool`): Encode as 0/1. Use bit-flip mutation.
- **String / categorical**: Map each allowed value to an integer index
  for the optimizer. Discover allowed values from existing evaluated
  jobs or from domain knowledge. Use swap/random-reset mutation
  rather than arithmetic operators.

```python
# Discover allowed string values from evaluated jobs
for var in discrete_vars:
    if var["choices"] is None:
        seen = set()
        for j in evaluated_jobs:
            if var["name"] in j.values:
                seen.add(j.values[var["name"]])
        var["choices"] = sorted(seen)
```

### Check Existing Evaluated Jobs

```python
jobs = project_api.get_jobs(eval_status="evaluated", fields="all")
print(f"Found {len(jobs)} evaluated jobs")

# Inspect one job's values to see all parameter names
for key, val in jobs[0].values.items():
    print(f"  {key} = {val}")
```

Use existing jobs to understand the design space, feasible ranges,
and correlations between variables and outputs.

## Step 2: Analyze the Design Space

Before optimizing, analyze existing data to understand:
- Which inputs most affect each output (correlation analysis)
- Feasible regions (which designs satisfy constraints)
- Approximate ranges for objectives

```python
# Collect all evaluated results
data = []
for j in jobs:
    v = j.values
    data.append({name: float(v[name]) for name in output_param_names})

# Find best designs by a specific objective
best = min(data, key=lambda d: d["my_objective"])
```

## Step 3: Create New Jobs for Optimization

HPS evaluates designs by creating jobs. An optimization loop:
1. Generates candidate designs (parameter values)
2. Creates jobs with those values
3. Waits for evaluation
4. Reads results and generates next candidates

### Creating a Batch of Jobs

```python
from ansys.hps.client.jms import Job

candidates = [
    {"param_a": 8.5, "param_b": 1.2, ...},
    {"param_a": 9.0, "param_b": 1.5, ...},
]

jobs_to_create = []
for i, values in enumerate(candidates):
    jobs_to_create.append(Job(
        name=f"opt_iter1_{i}",
        values=values,
        eval_status="pending",
        job_definition_id=job_def_id,
    ))

created = project_api.create_jobs(jobs_to_create)
job_ids = [j.id for j in created]
```

**Important:** Set `eval_status="pending"` to submit immediately.
Use descriptive names (e.g., `"opt_gen5_ind12"`) for tracking.

### Waiting for Results

```python
import time

while True:
    jobs = project_api.get_jobs(
        id=job_ids, fields=["id", "eval_status", "values"]
    )
    done = sum(1 for j in jobs
               if j.eval_status in ("evaluated", "eval_failed", "aborted"))
    if done == len(job_ids):
        break
    time.sleep(10)
```

### Reading Results

```python
results = []
for j in jobs:
    if j.eval_status == "evaluated" and j.values:
        results.append({name: float(j.values[name]) for name in output_param_names})
```

## Step 4: Seed from Existing Knowledge

A key advantage of HPS is that all previously evaluated jobs persist.
When starting or restarting an optimization, **reuse all existing results**:

```python
all_evaluated = project_api.get_jobs(
    eval_status="evaluated", fields="all"
)

# Extract design vectors and fitness from all prior evaluations
seed_data = []
for j in all_evaluated:
    v = j.values
    design = {key: float(v[key]) for key in input_param_names}
    outputs = {key: float(v[key]) for key in output_param_names}
    seed_data.append({"design": design, "outputs": outputs})
```

This avoids re-evaluating designs and gives the optimizer a head start.

## Step 5: Handle Edge Cases

### Transient Server Errors

HPS may return transient errors (e.g., database deadlocks) when creating
many jobs simultaneously. Wrap `create_jobs` with retry logic:

```python
for attempt in range(5):
    try:
        created = project_api.create_jobs(jobs_to_create)
        break
    except Exception as e:
        if attempt < 4:
            time.sleep(5 * (attempt + 1))
        else:
            raise
```

### Failed or Aborted Jobs

Some designs may fail (solver divergence, timeout). Treat them as
infeasible with a large penalty rather than crashing:

```python
if j.eval_status in ("eval_failed", "aborted"):
    fitness = 1e6  # large penalty
```

### Discrete Variables

For discrete/categorical parameters (e.g., material type stored as
string), convert between optimizer representation and HPS values:

```python
# HPS stores as string
values["material_id"] = str(int(discrete_value))

# Read back
material_id = int(j.values["material_id"])
```

## Step 6: Retrieving Output Files

Jobs may produce output files (images, reports). To download them:

```python
# Get the task for a specific job
tasks = project_api.get_tasks(job_id=best_job.id)
task = tasks[0]

# Get file objects for the output files
output_files = project_api.get_files(id=task.output_file_ids)

# Download a specific file type
for f in output_files:
    if f.type == "image/jpeg":
        project_api.download_file(f, target_path="best_design.jpg")
```

## Optimization Strategy Tips

- **Start with exploration:** Run a diverse initial sample to understand
  the design space before focusing the optimizer.
- **Reuse everything:** Always seed from all existing evaluated jobs
  when restarting. HPS stores all results persistently.
- **Use penalties for constraints:** Convert constrained optimization to
  unconstrained by adding penalty terms for constraint violations.
- **Name jobs systematically:** Use names like `"EA_g{gen}_i{ind}"` to
  track which generation and individual each job belongs to.
- **Monitor evaluator load:** Evaluators are shared resources. Check
  evaluator status if jobs stay pending for a long time.
- **Batch wisely:** Submit full generations at once rather than one job
  at a time to maximize evaluator utilization.
""".strip()
