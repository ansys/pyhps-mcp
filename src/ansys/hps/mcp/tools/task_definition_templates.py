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

"""HPS task definition template tools."""

import json
from typing import Optional

from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client import JmsApi
from ansys.hps.client.jms import (
    File,
    Job,
    JobDefinition,
    Project,
    ProjectApi,
    ResourceRequirements,
    Software,
    SuccessCriteria,
    TaskDefinition,
)
from fastmcp.server import Context

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import fmt, fmt_list, get_client

logger = get_logger(__name__)


def _fmt_template(t) -> dict:
    """Format a TaskDefinitionTemplate into a concise dict."""
    sw = []
    for s in t.software_requirements or []:
        sw.append({"name": s.name, "versions": s.versions})

    d = {"id": t.id, "name": t.name, "version": t.version}
    if sw:
        d["software_requirements"] = sw
    if t.description and str(t.description) != "<marshmallow.missing>":
        d["description"] = t.description
    d["use_execution_script"] = bool(
        t.use_execution_script and str(t.use_execution_script) != "<marshmallow.missing>"
    )
    return d


@app.tool(tags={"templates"})
def get_task_definition_templates(
    ctx: Context,
    name: Optional[str] = None,
    limit: int = 50,
) -> str:
    """List available task definition templates on the HPS server.

    Templates are server-side blueprints for common software (MAPDL,
    Fluent, CFX, LS-DYNA, Python, etc.).  Use ``apply_task_definition_template`` to
    create a full project from a template.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    name : str, optional
        Filter by template name (exact match).
    limit : int, optional
        Maximum number of templates to return. Default is ``50``.

    Returns
    -------
    str
        JSON array of templates with id, name, version, and
        software requirements.

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

    try:
        params: dict = {"limit": limit}
        if name is not None:
            params["name"] = name

        templates = JmsApi(client).get_task_definition_templates(**params)
        result = [_fmt_template(t) for t in templates]
        return json.dumps(
            {
                "templates": result,
                "next_step": (
                    "To create a project from a template, use: "
                    "apply_task_definition_template(template_id='<id>', project_name='<name>', num_jobs=N)"
                ),
            },
            indent=2,
            default=str,
        )
    except Exception as e:
        logger.error("get_task_definition_templates failed: %s", e)
        return f"Error: {e}"


@app.tool(tags={"templates"})
def apply_task_definition_template(
    ctx: Context,
    template_id: str,
    project_name: str,
    software_version: Optional[str] = None,
    num_cores: int = 1,
    max_execution_time: float = 3600.0,
    input_files: Optional[list[dict]] = None,
    num_jobs: int = 0,
) -> str:
    """Create a complete HPS project from a task definition template.

    Creates a project with a job definition, task definition (from the
    template), files, and optionally jobs ready to submit.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    template_id : str
        ID of the template (from ``get_task_definition_templates``).
    project_name : str
        Name for the new project.
    software_version : str, optional
        Software version to use (e.g. ``"2024 R2"``).  If not given,
        the first version from the template is used.
    num_cores : int, optional
        Number of CPU cores. Default is ``1``.
    max_execution_time : float, optional
        Maximum execution time in seconds. Default is ``3600``.
    input_files : list[dict], optional
        Input files to upload.  Each dict must have ``name`` (reference
        name), ``evaluation_path`` (filename on evaluator), and ``src``
        (local path to upload).  Optional: ``type`` (MIME, default
        ``text/plain``).  If not provided, only the template's
        predefined files are created.
    num_jobs : int, optional
        Number of jobs to create with ``eval_status="pending"``.
        Default is ``0`` (no jobs).

    Returns
    -------
    str
        Summary of created resources (project ID, task def, job def,
        files, jobs).

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

    try:
        jms_api = JmsApi(client)

        # 1. Fetch template
        templates = jms_api.get_task_definition_templates(id=template_id)
        if not templates:
            return f"Template not found: {template_id}"
        template = templates[0]

        # Resolve software version
        sw_name = None
        sw_version = software_version
        if template.software_requirements:
            sw_req = template.software_requirements[0]
            sw_name = sw_req.name
            if sw_version is None and sw_req.versions:
                sw_version = sw_req.versions[-1]

        # 2. Create project
        project = jms_api.create_project(
            Project(name=project_name, priority=1, active=True),
        )
        project_api = ProjectApi(client, project.id)

        # 3. Copy execution script (if template uses one)
        exec_script_file = None
        use_exec_script = bool(
            template.use_execution_script
            and str(template.use_execution_script) != "<marshmallow.missing>"
        )
        if use_exec_script:
            try:
                exec_script_file = project_api.copy_execution_script(template)
            except Exception as e:
                logger.warning("Could not copy execution script: %s", e)

        # 4. Create files from template definitions + user input files
        files_to_create = []

        # Template input files
        for tf in template.input_files or []:
            files_to_create.append(
                File(
                    name=tf.name,
                    evaluation_path=getattr(tf, "evaluation_path", tf.name),
                    type=getattr(tf, "type", "application/octet-stream"),
                )
            )

        # Template output files
        for tf in template.output_files or []:
            files_to_create.append(
                File(
                    name=tf.name,
                    evaluation_path=getattr(tf, "evaluation_path", tf.name),
                    type=getattr(tf, "type", "application/octet-stream"),
                    collect=getattr(tf, "collect", True),
                    monitor=getattr(tf, "monitor", False),
                )
            )

        # User-provided input files
        for uf in input_files or []:
            files_to_create.append(
                File(
                    name=uf["name"],
                    evaluation_path=uf["evaluation_path"],
                    type=uf.get("type", "text/plain"),
                    src=uf.get("src"),
                )
            )

        created_files = []
        if files_to_create:
            created_files = project_api.create_files(files_to_create)
        file_ids = {f.name: f.id for f in created_files}

        # Separate input/output IDs
        template_input_names = {tf.name for tf in (template.input_files or [])}
        template_output_names = {tf.name for tf in (template.output_files or [])}
        user_input_names = {uf["name"] for uf in (input_files or [])}

        input_file_ids = [
            file_ids[n] for n in file_ids if n in template_input_names or n in user_input_names
        ]
        output_file_ids = [file_ids[n] for n in file_ids if n in template_output_names]

        # 5. Merge template environment & execution_context defaults
        environment = {}
        if template.environment and str(template.environment) != "<marshmallow.missing>":
            for k, v in template.environment.items():
                if hasattr(v, "default"):
                    environment[k] = v.default
                elif isinstance(v, dict):
                    environment[k] = v.get("default")

        execution_context = {}
        if (
            template.execution_context
            and str(template.execution_context) != "<marshmallow.missing>"
        ):
            for k, v in template.execution_context.items():
                if hasattr(v, "default"):
                    execution_context[k] = v.default
                elif isinstance(v, dict):
                    execution_context[k] = v.get("default")

        # 6. Create task definition
        td_kwargs = {
            "name": template.name,
            "execution_level": 0,
            "max_execution_time": max_execution_time,
            "resource_requirements": ResourceRequirements(num_cores=num_cores),
            "input_file_ids": input_file_ids,
            "output_file_ids": output_file_ids,
            "success_criteria": SuccessCriteria(return_code=0),
        }

        if sw_name and sw_version:
            td_kwargs["software_requirements"] = [Software(name=sw_name, version=sw_version)]

        if use_exec_script and exec_script_file:
            td_kwargs["use_execution_script"] = True
            td_kwargs["execution_script_id"] = exec_script_file.id
        elif (
            template.execution_command
            and str(template.execution_command) != "<marshmallow.missing>"
        ):
            td_kwargs["execution_command"] = template.execution_command

        if environment:
            td_kwargs["environment"] = environment
        if execution_context:
            td_kwargs["execution_context"] = execution_context

        task_def = project_api.create_task_definitions([TaskDefinition(**td_kwargs)])[0]

        # 7. Create job definition
        job_def = project_api.create_job_definitions(
            [
                JobDefinition(
                    name=f"{project_name} - JobDef",
                    active=True,
                    task_definition_ids=[task_def.id],
                ),
            ]
        )[0]

        # 8. Create jobs if requested
        created_jobs = []
        if num_jobs > 0:
            jobs = [
                Job(
                    name=f"Job.{i}",
                    eval_status="pending",
                    job_definition_id=job_def.id,
                )
                for i in range(num_jobs)
            ]
            created_jobs = project_api.create_jobs(jobs)

        # Build summary
        parts = [
            f"Project created: {project.name} (id={project.id})",
            f"Template: {template.name}",
        ]
        if sw_name:
            parts.append(f"Software: {sw_name} {sw_version or ''}")
        parts.append(f"Task definition: {task_def.name} (id={task_def.id})")
        parts.append(f"Job definition: {job_def.name} (id={job_def.id})")
        parts.append(f"Files: {len(created_files)}")
        if exec_script_file:
            parts.append(f"Execution script: {exec_script_file.name}")
        if created_jobs:
            parts.append(f"Jobs: {len(created_jobs)} (eval_status=pending)")
        return "\n".join(parts)

    except Exception as e:
        logger.error("apply_task_definition_template failed: %s", e)
        return f"Error: {e}"
