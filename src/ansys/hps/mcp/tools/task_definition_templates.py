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
from pathlib import PurePath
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
    TaskDefinitionTemplate,
)
from fastmcp.server import Context

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import fmt, fmt_list, get_client

logger = get_logger(__name__)


def _fmt_param(v) -> dict:
    """Extract param metadata from either an attribute-bearing object or a plain dict."""
    if isinstance(v, dict):
        return {k: val for k, val in v.items() if val not in (None, "")}
    fields = ("default", "description", "type", "value_list")
    aliases = {"value_list": "choices"}
    return {
        aliases.get(f, f): getattr(v, f) for f in fields if getattr(v, f, None) not in (None, "")
    }


def _fmt_param_group(raw) -> Optional[dict]:
    """Format a template's execution_context or environment into a params dict."""
    if not raw or str(raw) == "<marshmallow.missing>":
        return None
    return {k: _fmt_param(v) for k, v in raw.items()}


def _fmt_task_definition_template(t, include_params: bool = False) -> dict:
    """Format a TaskDefinitionTemplate into a concise dict."""
    sw = [{"name": s.name, "versions": s.versions} for s in (t.software_requirements or [])]

    d = {"id": t.id, "name": t.name, "version": t.version}
    if sw:
        d["software_requirements"] = sw
    if t.description and str(t.description) != "<marshmallow.missing>":
        d["description"] = t.description
    d["use_execution_script"] = bool(
        t.use_execution_script and str(t.use_execution_script) != "<marshmallow.missing>"
    )

    input_files = [
        {
            k: v
            for k, v in {
                "name": f.name,
                "evaluation_path": getattr(f, "evaluation_path", None) or None,
                "type": getattr(f, "type", None),
                "description": getattr(f, "description", None) or None,
                "required": getattr(f, "required", True),
            }.items()
            if v is not None
        }
        for f in (t.input_files or [])
    ]
    if input_files:
        d["input_files"] = input_files

    if include_params:
        for attr, key in (
            ("execution_context", "execution_context_params"),
            ("environment", "environment_params"),
        ):
            params = _fmt_param_group(getattr(t, attr, None))
            if params:
                d[key] = params

    return d


@app.tool(tags={"templates"})
def task_definition_templates(
    ctx: Context,
    operation: str,
    name: Optional[str] = None,
    limit: int = 50,
    include_params: bool = False,
    templates: Optional[list[dict]] = None,
    template_ids: Optional[list[str]] = None,
) -> str:
    """Manage task definition templates on the HPS server.

    Use ``apply_task_definition_template`` to create a full project from a template.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    operation : str
        One of ``get``, ``create``, ``update``, ``delete``.
    name : str, optional
        ``get`` only — filter by name (exact match).
    limit : int, optional
        ``get`` only — max results. Default ``50``.
    include_params : bool, optional
        ``get`` only — include execution_context / environment param details.
    templates : list[dict], optional
        ``create`` — list of template dicts (name, version, software_requirements, …).
        ``update`` — list of partial dicts, each with an ``id`` field.
    template_ids : list[str], optional
        ``delete`` — IDs of templates to delete.

    Returns
    -------
    str
        JSON result appropriate to the operation.

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

    try:
        jms_api = JmsApi(client)

        if operation == "get":
            params: dict = {"limit": limit}
            if name is not None:
                params["name"] = name
            result_templates = jms_api.get_task_definition_templates(**params)
            result = [
                _fmt_task_definition_template(t, include_params=include_params)
                for t in result_templates
            ]
            return json.dumps(
                {
                    "templates": result,
                    "next_step": (
                        "To create a project from a template call: "
                        "apply_task_definition_template(template_id='<id>', project_name='<name>', num_jobs=N). "
                        "NOTE: apply_task_definition_template does NOT accept include_params — "
                        "call task_definition_templates(operation='get', include_params=True) first if you need "
                        "to inspect available execution_context / environment overrides."
                    ),
                },
                indent=2,
                default=str,
            )

        elif operation == "create":
            if not templates:
                return "Error: 'templates' is required for the 'create' operation."
            objs = [TaskDefinitionTemplate(**t) for t in templates]
            created = jms_api.create_task_definition_templates(objs)
            return json.dumps(
                [_fmt_task_definition_template(t) for t in created], indent=2, default=str
            )

        elif operation == "update":
            if not templates:
                return "Error: 'templates' is required for the 'update' operation."
            objs = [TaskDefinitionTemplate(**t) for t in templates]
            updated = jms_api.update_task_definition_templates(objs)
            return json.dumps(
                [_fmt_task_definition_template(t) for t in updated], indent=2, default=str
            )

        elif operation == "delete":
            if not template_ids:
                return "Error: 'template_ids' is required for the 'delete' operation."
            objs = jms_api.get_task_definition_templates(id=template_ids)
            if not objs:
                return f"No templates found for IDs: {template_ids}"
            jms_api.delete_task_definition_templates(objs)
            return f"Deleted {len(objs)} template(s): {', '.join(t.id for t in objs)}"

        else:
            return (
                f"Unknown operation '{operation}'. "
                "Valid operations: get, create, update, delete."
            )

    except Exception as e:
        logger.error("task_definition_templates(%s) failed: %s", operation, e)
        return f"Error: {e}"


@app.tool(tags={"templates"})
def copy_task_definition_template(
    ctx: Context,
    template_id: str,
    wait: bool = True,
) -> str:
    """Copy a task definition template on the HPS server.

    Triggers an async copy operation and optionally waits for it to finish.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    template_id : str
        ID of the template to copy.
    wait : bool, optional
        Wait for the copy to complete before returning. Default ``True``.

    Returns
    -------
    str
        JSON object with the ID(s) of the newly created template copy.

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

    try:
        jms_api = JmsApi(client)
        objs = jms_api.get_task_definition_templates(id=template_id)
        if not objs:
            return f"No template found for ID: {template_id}"
        copied = jms_api.copy_task_definition_templates(objs, wait=wait)
        new_ids = copied if isinstance(copied, list) else [copied]
        return json.dumps({"copied_template_ids": new_ids}, indent=2)
    except Exception as e:
        logger.error("copy_task_definition_template failed: %s", e)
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
    execution_context: Optional[dict] = None,
    environment: Optional[dict] = None,
    confirmed: bool = False,
) -> str:
    """Create a complete HPS project from a task definition template.

    Creates a project with a job definition, task definition (from the
    template), files, and optionally jobs ready to submit.

    **Two-step workflow (required):**

    1. Call without ``confirmed=True`` (and without ``include_params`` — that
       belongs to ``get_task_definition_templates``).  The tool returns the
       template's ``input_files``, ``execution_context_params``, and
       ``environment_params``.  For each required input file ask the user to
       supply a local path, or let them confirm they will upload files later.
       Present execution/environment params and ask which values to override.
    2. Call again with ``confirmed=True``, any ``execution_context`` /
       ``environment`` overrides the user requested, and ``input_files`` for
       any files the user provided now (omit or leave empty to skip upload).

    **Do NOT pass** ``include_params`` to this tool — it is not a valid
    argument.  Use ``get_task_definition_templates(include_params=True)`` to
    inspect parameters before calling this tool.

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
        name) and ``src`` (local path to upload).  Optional:
        ``evaluation_path`` (filename on the evaluator — if omitted,
        deduced from the basename of ``src``), ``type`` (MIME, default
        ``text/plain``).  If not provided, only the template's
        predefined files are created.
    num_jobs : int, optional
        Number of jobs to create with ``eval_status="pending"``.
        Default is ``0`` (no jobs).
    execution_context : dict, optional
        Override template execution context parameters (e.g.
        ``{"mode": "meshing", "double_precision": True}``).
    environment : dict, optional
        Override template environment variables (e.g.
        ``{"ANSWAIT": "0"}``).
    confirmed : bool, optional
        Must be ``True`` to actually create the project.  On the first
        call (``False``), the tool returns available parameters for user
        review instead of creating anything.

    Returns
    -------
    str
        Parameter review (first call) or summary of created resources
        (second call with ``confirmed=True``).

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

        # Gate: on first call return available params for user review
        if not confirmed:
            review = _fmt_task_definition_template(template, include_params=True)
            return json.dumps(
                {
                    "status": "review_required",
                    "template": review,
                    "instruction": (
                        "1. If the template has 'input_files', tell the user which files are needed "
                        "and ask: do you want to provide local file paths now, or upload them later via the HPS UI? "
                        "WAIT for the user's answer. Do NOT invent or assume any file paths. "
                        "2. Present execution_context_params and environment_params and ask which "
                        "values they want to override. "
                        "3. Call apply_task_definition_template again with confirmed=True, any chosen "
                        "overrides, and — only if the user explicitly provided paths — "
                        'input_files=[{"name":"<name>","src":"<local_path>"},...]. '
                        "The evaluation_path is deduced from the filename of src if not provided. "
                        "If the user chose to upload later, omit input_files entirely."
                    ),
                },
                indent=2,
                default=str,
            )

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
            ep = getattr(tf, "evaluation_path", None) or tf.name
            files_to_create.append(
                File(
                    name=tf.name,
                    evaluation_path=ep,
                    type=getattr(tf, "type", "application/octet-stream"),
                )
            )

        # Template output files
        for tf in template.output_files or []:
            ep = getattr(tf, "evaluation_path", None) or tf.name
            files_to_create.append(
                File(
                    name=tf.name,
                    evaluation_path=ep,
                    type=getattr(tf, "type", "application/octet-stream"),
                    collect=getattr(tf, "collect", True),
                    monitor=getattr(tf, "monitor", False),
                )
            )

        # User-provided input files
        for uf in input_files or []:
            ep = uf.get("evaluation_path") or (
                PurePath(uf["src"]).name if uf.get("src") else uf["name"]
            )
            files_to_create.append(
                File(
                    name=uf["name"],
                    evaluation_path=ep,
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

        # 5. Merge template defaults with caller overrides for environment and execution_context
        def _merge(template_raw, overrides: Optional[dict]) -> dict:
            merged = {}
            if template_raw and str(template_raw) != "<marshmallow.missing>":
                for k, v in template_raw.items():
                    merged[k] = (
                        v.default
                        if hasattr(v, "default")
                        else (v.get("default") if isinstance(v, dict) else v)
                    )
            if overrides:
                merged.update(overrides)
            return merged

        merged_environment = _merge(template.environment, environment)
        merged_execution_context = _merge(template.execution_context, execution_context)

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

        if merged_environment:
            td_kwargs["environment"] = merged_environment
        if merged_execution_context:
            td_kwargs["execution_context"] = merged_execution_context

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


@app.tool(tags={"templates"})
def create_task_definition_templates(
    ctx: Context,
    templates: list[dict],
) -> str:
    """Create one or more task definition templates on the HPS server.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    templates : list[dict]
        List of template objects to create.  Each dict may include
        ``name``, ``version``, ``description``, ``software_requirements``,
        ``execution_command``, ``use_execution_script``, ``input_files``,
        ``output_files``, ``execution_context``, and ``environment``.

    Returns
    -------
    str
        JSON array of created templates with their assigned IDs.

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

    try:
        jms_api = JmsApi(client)
        objs = [TaskDefinitionTemplate(**t) for t in templates]
        created = jms_api.create_task_definition_templates(objs)
        result = [_fmt_task_definition_template(t) for t in created]
        return json.dumps(result, indent=2, default=str)
    except Exception as e:
        logger.error("create_task_definition_templates failed: %s", e)
        return f"Error: {e}"


@app.tool(tags={"templates"})
def update_task_definition_templates(
    ctx: Context,
    templates: list[dict],
) -> str:
    """Update one or more existing task definition templates on the HPS server.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    templates : list[dict]
        List of partial template objects to update.  Each dict must
        include an ``id`` field plus any fields to modify.

    Returns
    -------
    str
        JSON array of updated templates.

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

    try:
        jms_api = JmsApi(client)
        objs = [TaskDefinitionTemplate(**t) for t in templates]
        updated = jms_api.update_task_definition_templates(objs)
        result = [_fmt_task_definition_template(t) for t in updated]
        return json.dumps(result, indent=2, default=str)
    except Exception as e:
        logger.error("update_task_definition_templates failed: %s", e)
        return f"Error: {e}"


@app.tool(tags={"templates"})
def delete_task_definition_templates(
    ctx: Context,
    template_ids: list[str],
) -> str:
    """Delete one or more task definition templates from the HPS server.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    template_ids : list[str]
        IDs of the templates to delete.

    Returns
    -------
    str
        Confirmation message.

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

    try:
        jms_api = JmsApi(client)
        templates = jms_api.get_task_definition_templates(id=template_ids)
        if not templates:
            return f"No templates found for IDs: {template_ids}"
        jms_api.delete_task_definition_templates(templates)
        return f"Deleted {len(templates)} template(s): {', '.join(t.id for t in templates)}"
    except Exception as e:
        logger.error("delete_task_definition_templates failed: %s", e)
        return f"Error: {e}"


@app.tool(tags={"templates"})
def copy_task_definition_templates(
    ctx: Context,
    template_ids: list[str],
    wait: bool = True,
) -> str:
    """Copy one or more task definition templates on the HPS server.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    template_ids : list[str]
        IDs of the templates to copy.
    wait : bool, optional
        Wait for the copy operation to complete. Default is ``True``.

    Returns
    -------
    str
        IDs of the newly created template copies.

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

    try:
        jms_api = JmsApi(client)
        templates = jms_api.get_task_definition_templates(id=template_ids)
        if not templates:
            return f"No templates found for IDs: {template_ids}"
        result = jms_api.copy_task_definition_templates(templates, wait=wait)
        new_ids = result if isinstance(result, list) else [result]
        return json.dumps({"copied_template_ids": new_ids}, indent=2)
    except Exception as e:
        logger.error("copy_task_definition_templates failed: %s", e)
        return f"Error: {e}"
