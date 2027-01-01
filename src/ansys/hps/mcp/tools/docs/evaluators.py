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

"""PyHPS evaluators and compute resources guide."""

EVALUATORS_TEXT = r"""
# Evaluators and Compute Resources

HPS compute infrastructure is managed by RMS (Resource Management Service).
Access using ``RmsApi(client)``, which is the same client used for JMS.

## Key Concepts

| Object | Purpose |
|--------|---------|
| **Evaluator** | Compute node that picks up and executes tasks |
| **Scaler** | Node that provisions/scales evaluators dynamically |
| **Compute Resource Set (CRS)** | Collection of resources with available apps, platform, HW specs |
| **Cluster Info** | Cluster topology: queues, nodes, cores/memory per node |

Evaluators register themselves with RMS. Each has a configuration
(working directory, available apps, resource limits, HPC settings).

## RmsApi Usage

```python
from ansys.hps.client import RmsApi

rms_api = RmsApi(client)
```

### List Evaluators

```python
evaluators = rms_api.get_evaluators(limit=50)
for e in evaluators:
    print(e.name, e.host_name, e.platform)

# Filter by platform
linux_evals = rms_api.get_evaluators(platform="linux")

# Get count only
count = rms_api.get_evaluators_count()
```

### Evaluator Configuration

```python
config = rms_api.get_evaluator_configuration(evaluator_id)
# config.resources — CPU, memory, disk, platform, HPC resources
# config.applications — list of installed apps (name, version, path, executable)
# config.working_directory — task execution directory
```

### Scalers

```python
scalers = rms_api.get_scalers(limit=50)
count = rms_api.get_scalers_count()
```

### Compute Resource Sets

```python
crs_list = rms_api.get_compute_resource_sets(limit=50)
crs = rms_api.get_compute_resource_set(crs_id)
# crs.backend — such as KubernetesKedaBackend, OrchestrationInterfacesBackend, and LocalBackend.
# crs.available_resources — Hardwarespecs
# crs.available_applications — installed software
```

### Cluster Info

```python
cluster = rms_api.get_cluster_info(crs_id)
# cluster.queues — list of HPC queues with node groups
# cluster.nodes — list of nodes with memory/cores
```

## Analyze: Match Requirements to Resources

Check if a task's requirements can be satisfied by available evaluators:

```python
from ansys.hps.client.rms.models import (
    AnalyzeRequirements,
    AnalyzeRequiredSoftware,
    AnalyzeResourceRequirements,
)

result = rms_api.analyze(
    AnalyzeRequirements(
        software_requirements=[
            AnalyzeRequiredSoftware(name="Fluent", version="2024 R2")
        ],
        resource_requirements=AnalyzeResourceRequirements(
            num_cores=4, platform="linux"
        ),
    ),
    analytics=True,
)

print(result.analytics.number_matching)  # evaluators matching all requirements
print(result.analytics.number_accessible_assignable_and_matching)  # ready to run
for e in result.evaluators:
    print(e.evaluator_id, e.requirements.has_applications, e.requirements.has_hardware)
```

`analytics` fields: `number_matching`, `number_assignable`,
`number_accessible`, `number_accessible_assignable_and_matching`.

Each evaluator/scaler in the response includes `requirements` with booleans:
`has_platform`, `has_hardware`, `has_applications`, `has_custom`, `accessible`, `assignable`.
""".strip()
