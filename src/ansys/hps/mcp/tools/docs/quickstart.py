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

"""PyHPS quickstart guide — MCP tool workflow."""

QUICKSTART_TEXT = r"""
# PyHPS Quickstart

This guide walks through the MCP tools exposed by PyHPS MCP.
**Always prefer calling MCP tools directly** over writing Python code.
For advanced workflows not covered by the tools, see
`get_doc("Python API Reference")`.

Full Ansys HPS documentation:
https://ansyshelp.ansys.com/public/account/secured?returnurl=/Views/Secured/prod_page.html?pn=Ansys%20HPC%20Platform%20Services&prodver=1.3.0&lang=en

## 1. Check Server Status

Verify the HPS backend is reachable:

    get_hps_status()

Returns version info and readiness flags for JMS, RMS, Data Transfer,
and Keycloak services.

## 2. Discover and Enable Tools

Only core tools are visible at startup. Browse all available tools:

    list_tools()

Enable the groups you need (or omit `tags` to enable everything):

    enable_tools()                        # enable ALL tool groups
    enable_tools(tags="templates")        # enable only templates
    enable_tools(tags=["projects", "evaluators"])

Available tags: `projects`, `templates`, `evaluators`, `execute`, `docs`,
`status`.

## 3. Create a Project from a Template (Recommended)

Templates are the fastest way to create a fully configured project.

### 3a. Browse Templates

    get_task_definition_templates()
    get_task_definition_templates(name="Fluent")
    get_task_definition_templates(name="MAPDL", fields=["id", "name", "version"])
    get_task_definition_templates(include_params=True)  # see all parameters

### 3b. Apply a Template

    apply_task_definition_template(
        template_id="<id-from-step-3a>",
        project_name="My CFD Project",
        software_version="2024 R2",
        num_cores=4,
        max_execution_time=7200.0,
        input_files={"mesh": "/local/model.cas"},
        execution_context_overrides={"distributed": True},
        num_jobs=2,
    )

The tool will interactively prompt for any required input file paths or
`num_cores` that were not supplied. Execution context and environment
variables are taken from the template defaults automatically.

This creates the project, task definition, files, job definition, and
(optionally) jobs in a single call.

## 4. Manage Projects

List projects:

    get_projects()
    get_projects(name="CFD")
    get_projects(active=True, limit=20)
    get_projects(eval_status="running")

Delete projects (cascading — removes all children):

    delete_projects(project_ids=["<project-id>"])

## 5. Check Compute Resources

List registered evaluators (compute nodes):

    get_evaluators()
    get_evaluators(platform="linux")

Verify requirements can be satisfied before creating jobs:

    analyze_resources(
        software_name="Fluent",
        software_version="2024 R2",
        num_cores=4,
        platform="linux",
    )

## 6. Read Documentation

Browse available guides:

    list_docs()

Retrieve a specific guide:

    get_doc("Object Types")
    get_doc("Job and Task Lifecycle")

## Fallback: execute_python_code()

For advanced workflows not covered by the tools above (custom parameter
sweeps, multi-task pipelines, optimization loops), use
`execute_python_code(code=...)` to run arbitrary Python against the HPS
client. The variable `client` is pre-connected.

See `get_doc("Python API Reference")` for the full Python API workflow.

## eval_status Values

inactive, pending, prolog, running, evaluated, failed, aborted, timeout
""".strip()
