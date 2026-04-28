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

"""HPS task definition templates and execution scripts guide."""

TASK_DEF_TEMPLATES_TEXT = r"""
# PyHPS Templates & Execution Scripts

## Task Definition Templates

Server-side blueprints for common software (MAPDL, Fluent, CFX, LS-DYNA, Python, etc.).
Each template defines software requirements, resource defaults, execution config,
and input/output file definitions.

### Listing & Querying Templates

The best way to explore available templates is via the available tools.
These can be enabled with `enable_tools(tags="templates")`.
Following that, use the `get_task_definition_templates` tool to query existing templates:

    get_task_definition_templates()
    get_task_definition_templates(name="Fluent")
    get_task_definition_templates(name="MAPDL", fields=["id", "name", "version"], limit=10)
    get_task_definition_templates(include_params=True)  # include execution_context and environment params

As a fallback or for advanced use, you can query templates directly through the JmsApi:

```python
from ansys.hps.client import JmsApi

jms_api = JmsApi(client)
templates = jms_api.get_task_definition_templates()

for t in templates:
    print(t.name, t.version, [s.name for s in t.software_requirements])
```

### Applying a Template

The templates can be applied using the apply_task_definition_templates tool, it might have to be enabled first with `enable_tools(tags="templates")`.

As a fallback the task definition templates can be applied directly through the JmsApi by copying the template's execution script into the project and then creating a task definition that references that execution script:

```python
from ansys.hps.client.jms import (
    ProjectApi,
    Software,
    TaskDefinition,
    ResourceRequirements,
)

project_api = ProjectApi(client, project.id)

# 1. Find matching template
templates = jms_api.get_task_definition_templates()
template = next(
    t
    for t in templates
    if t.software_requirements[0].name == "Ansys Mechanical APDL"
    and "2024 R2" in t.software_requirements[0].versions
)

# 2. Copy execution script into project
exec_script = project_api.copy_execution_script(template)

# 3. Merge environment and execution_context defaults
environment = {k: v.default for k, v in (template.environment or {}).items()}
execution_context = {
    k: v.default for k, v in (template.execution_context or {}).items()
}

# 4. Create task definition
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

### Template CRUD

```python
jms_api.create_task_definition_templates([template])
jms_api.update_task_definition_templates([template])
jms_api.delete_task_definition_templates([template])
jms_api.copy_task_definition_templates([template])  # clone
```

### Default Execution Scripts

Copy a named default script (not from a template) into a project:

```python
exec_file = project_api.copy_default_execution_script("fluent-v2024-exec_fluent.py")
```

## Execution Scripts vs Commands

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
