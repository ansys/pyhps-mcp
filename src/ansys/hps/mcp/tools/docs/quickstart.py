# Copyright (C) 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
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

"""PyHPS quickstart guide — MCP tool workflow."""

QUICKSTART_TEXT = r"""
# PyHPS Quickstart

This guide walks through the MCP tools exposed by PyHPS MCP.
**Always prefer calling MCP tools directly** over writing Python code.
For advanced workflows not covered by the tools, see
`get_doc("Python API Reference")`.

Full Ansys HPS documentation:
https://ansyshelp.ansys.com/public/account/secured?returnurl=/Views/Secured/prod_page.html?pn=Ansys%20HPC%20Platform%20Services&prodver=1.3.0&lang=en

## 1. Connect and Check Server Status

Connect to any HPS server; a saved login is reused, otherwise a browser
opens for SSO login:

    connect_to_hps(url="https://hps.example.com/hps")

Verify the HPS backend is reachable:

    get_hps_status()

Returns version info and readiness flags for JMS, RMS, Data Transfer,
and Keycloak services.

## 2. Discover Tools

All tools are visible by default. Browse them grouped by tag:

    list_tools()

If the server was started with `--hide-tools`, only core tools are visible
and the other groups must be enabled first (omit `tags` to enable everything):

    enable_tools()                        # enable ALL tool groups
    enable_tools(tags="templates")        # enable only templates
    enable_tools(tags=["projects", "evaluators"])

Available tags: `projects`, `templates`, `evaluators`, `execute`, `docs`,
`status`, `objects`, `monitor`.

## 3. Create a Project from a Template (Recommended)

Templates are the fastest way to create a fully configured project.

### 3a. Browse Templates

    get_task_definition_templates()
    get_task_definition_templates(name="Fluent")
    get_task_definition_templates(name="MAPDL", fields=["id", "name", "version"])

### 3b. Apply a Template

    apply_task_definition_template(
        id="<id-from-step-3a>",
        project_name="My CFD Project",
        software_version="2024 R2",
        num_cores=4,
        max_execution_time=7200.0,
        input_files={"mesh": "/local/model.cas"},
        resource_requirements={"distributed": True},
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
