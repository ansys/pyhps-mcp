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

"""HPS task definition templates and execution scripts guide."""

TASK_DEF_TEMPLATES_TEXT = r"""
# PyHPS templates and execution scripts

## Task definition templates

Server-side blueprints for common software (such as MAPDL, Fluent, CFX, LS-DYNA, and Python).
Each template defines software requirements, resource defaults, execution config,
and input/output file definitions.

### List and query templates

The best way to explore available templates is via the available tools.
These can be enabled with `enable_tools(tags="templates")`.
Following that, use the `get_task_definition_templates` tool to query existing templates:

    get_task_definition_templates()
    get_task_definition_templates(name="Fluent")
    get_task_definition_templates(name="MAPDL", fields=["id", "name", "version"], limit=10)
    get_task_definition_templates()  # all templates with their params

As a fallback or for advanced use, you can query templates directly through the JmsApi:

```python
from ansys.hps.client import JmsApi

jms_api = JmsApi(client)
templates = jms_api.get_task_definition_templates()

for t in templates:
    print(t.name, t.version, [s.name for s in t.software_requirements])
```

### Apply a template

The templates can be applied using the apply_task_definition_templates tool. It might
have to be enabled first with `enable_tools(tags="templates")`.

As a fallback, the task definition templates can be applied directly through the JmsApi
by copying the template's execution script into the project and then creating a task
definition that references that execution script:

```python
from ansys.hps.client.jms import (
    ProjectApi,
    Software,
    TaskDefinition,
    ResourceRequirements,
)

project_api = ProjectApi(client, project.id)

# Step 1: Find matching template
templates = jms_api.get_task_definition_templates()
template = next(
    t
    for t in templates
    if t.software_requirements[0].name == "Ansys Mechanical APDL"
    and "2024 R2" in t.software_requirements[0].versions
)

# Step 2: Copy execution script into project
exec_script = project_api.copy_execution_script(template)

# Step 3: Merge environment and execution_context defaults
environment = {k: v.default for k, v in (template.environment or {}).items()}
execution_context = {
    k: v.default for k, v in (template.execution_context or {}).items()
}

# Step 4: Create task definition
task_def = project_api.create_task_definitions(
    [
        TaskDefinition(
            name=template.name,
            software_requirements=[
                Software(
                    name=template.software_requirements[0].name,
                    version="2024 R2",
                )
            ],
            use_execution_script=True,
            execution_script_id=exec_script.id,
            execution_level=0,
            environment=environment,
            execution_context=execution_context,
            resource_requirements=ResourceRequirements(num_cores=4),
        ),
    ]
)[0]
```

### Template create, read, update, delete (CRUD) operations

```python
jms_api.create_task_definition_templates([template])
jms_api.update_task_definition_templates([template])
jms_api.delete_task_definition_templates([template])
jms_api.copy_task_definition_templates([template])  # clone
```

### Default execution scripts

Copy a named default script (not from a template) into a project:

```python
exec_file = project_api.copy_default_execution_script("fluent-v2024-exec_fluent.py")
```

## Execution scripts versus commands

Two ways to define how a task runs:

### execution_command (simple)

Inline command string with placeholders. Good for straightforward runs.

```python
TaskDefinition(
    execution_command="%executable% %file:input_script%", execution_level=0, ...
)
```

### use_execution_script (advanced)

Python class extending `ApplicationExecution`. Gives full control over
parameter I/O, environment, and multi-step logic.

```python
TaskDefinition(
    use_execution_script=True, execution_script_id=exec_file.id, execution_level=0, ...
)
```

The execution script reads/writes parameters via `self.context`:

```python
from ansys.rep.evaluator.task_manager import ApplicationExecution


class MyExecution(ApplicationExecution):
    def execute(self):
        # Read input params
        params = self.context.parameter_values

        # Get software executable
        exe = next(s for s in self.context.software if s["name"] == "Python")[
            "executable"
        ]

        # Run command
        self.run_and_capture_output(f"{exe} script.py", shell=True)

        # Write output params
        self.context.parameter_values.update({"result": 42.0})
```

Key `self.context` attributes:
- `parameter_values` — dict of input/output param values
- `input_files` — list of `{"name", "path", "evaluation_path"}`
- `output_files` — list of output file metadata
- `software` — list of `{"name", "version", "executable"}`
- `environment` — dict of env vars
- `resource_requirements` — resource limits

### When to use which

| | `execution_command` | `execution_script` |
|---|---|---|
| Complexity | Simple single command | Multi-step, custom logic |
| Param I/O | Via file mappings + tokenizers | Direct via `self.context.parameter_values` |
| Use case | Run a solver with input files | Custom param exchange, env setup, chaining |
""".strip()
