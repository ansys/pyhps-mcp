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
from typing import Any, Optional

from marshmallow import missing as _MISSING
from pydantic import Field, create_model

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
    if not raw or raw is _MISSING:
        return None
    return {k: _fmt_param(v) for k, v in raw.items()}


def _merge(template_raw, overrides: Optional[dict]) -> dict:
    """Merge template parameter defaults with caller overrides.

    Extracts the ``default`` value from each template parameter (whether it is
    an attribute-bearing object or a plain dict) and skips any parameter whose
    default is the ``marshmallow.missing`` sentinel to avoid serialization
    errors.  Caller *overrides* take precedence over template defaults.

    ``template_raw`` may be a plain ``dict`` (execution_context, environment)
    or a schema object (TemplateResourceRequirements) — both are handled.
    """
    merged = {}
    if template_raw and template_raw is not _MISSING:
        if isinstance(template_raw, dict):
            items = template_raw.items()
        else:
            # Schema object — iterate over non-missing attributes
            items = (
                (k, v) for k, v in vars(template_raw).items() if v is not _MISSING
            )
        for k, v in items:
            if hasattr(v, "default"):
                default_val = v.default
            elif isinstance(v, dict):
                default_val = v.get("default")
            else:
                default_val = v
            # Skip marshmallow.missing sentinel — the param has no defined default
            if default_val is _MISSING:
                continue
            merged[k] = default_val
    if overrides:
        merged.update(overrides)
    return merged


def _get_param_attr(v, attr: str) -> Any:
    """Get a named attribute from a param object or dict, returning None for missing sentinels."""
    if hasattr(v, attr):
        val = getattr(v, attr)
        return None if val is _MISSING else val
    if isinstance(v, dict):
        return v.get(attr)
    return None


def _build_elicit_model(template_raw) -> Optional[type]:
    """Build a dynamic Pydantic model for ``ctx.elicit()`` from template execution_context/environment params.

    MCP elicitation only supports flat primitive types (str, int, float, bool) — no
    Optional/anyOf or complex types.  The rules applied here are:

    - Params with a non-null default use their natural type (bool/int/float/str) and
      the default is pre-filled.
    - Params with a null default OR no defined default (marshmallow.missing) use ``str``
      with an empty-string default so the field renders as a blank text input.
    - When a ``value_list`` is present, the valid choices are appended to the description
      so the user knows what values are accepted (Literal types are not used because
      they are not supported by elicitation schema validation).

    Returns ``None`` when there are no params to collect.
    """
    if not template_raw or template_raw is _MISSING:
        return None

    fields: dict[str, Any] = {}
    for k, v in template_raw.items():
        type_str = _get_param_attr(v, "type")
        description = _get_param_attr(v, "description") or ""
        value_list = _get_param_attr(v, "value_list")

        # Extract default; _MISSING and None both produce a blank str field.
        if hasattr(v, "default"):
            default_val = None if v.default is _MISSING else v.default
        elif isinstance(v, dict):
            default_val = v.get("default")
        else:
            default_val = None

        # Determine Python type from metadata or the default value.
        # Do NOT use Literal — it is rejected by MCP elicitation schema validation.
        if type_str == "bool" or isinstance(default_val, bool):
            field_type: Any = bool
        elif type_str == "int" or (
            isinstance(default_val, int) and not isinstance(default_val, bool)
        ):
            field_type = int
        elif type_str == "float" or isinstance(default_val, float):
            field_type = float
        else:
            field_type = str

        # Append valid choices to the description so the user sees them in the form.
        if value_list:
            choices_hint = f"Valid values: {', '.join(str(c) for c in value_list)}."
            description = f"{description} {choices_hint}".strip() if description else choices_hint

        fkw: dict[str, Any] = {}
        if description:
            fkw["description"] = description

        if default_val is None:
            # Use empty string so the field renders as a blank (non-nullable) text input.
            fields[k] = (str, Field(default="", **fkw))
        else:
            fields[k] = (field_type, Field(default=default_val, **fkw))

    if not fields:
        return None
    return create_model("ExecutionContextParams", **fields)


def _build_files_model(input_files: list) -> Optional[type]:
    """Build a dynamic Pydantic model for eliciting local paths for required input files.

    Each required file becomes an optional ``str`` field (empty string = upload later).
    Returns ``None`` when there are no required files.
    """
    fields: dict[str, Any] = {}
    for f in input_files:
        name = f.name
        ep = getattr(f, "evaluation_path", None) or name
        desc = f"Local path for '{name}'"
        if ep and ep != name:
            desc += f" (evaluator filename: {ep})"
        desc += " — leave blank to upload later via the HPS UI"
        fields[name] = (str, Field(default="", description=desc))

    if not fields:
        return None
    return create_model("InputFiles", **fields)


def _fmt_task_definition_template(t, include_params: bool = False) -> dict:
    """Format a TaskDefinitionTemplate into a concise dict."""
    sw = [{"name": s.name, "versions": s.versions} for s in (t.software_requirements or [])]

    d = {"id": t.id, "name": t.name, "version": t.version}
    if sw:
        d["software_requirements"] = sw
    if t.description and t.description is not _MISSING:
        d["description"] = t.description
    d["use_execution_script"] = bool(
        t.use_execution_script and t.use_execution_script is not _MISSING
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
def get_task_definition_templates(
    ctx: Context,
    query_params: Optional[dict] = None,
    include_params: bool = False,
) -> str:
    """Manage task definition templates on the HPS server.

    Use ``apply_task_definition_template`` to create a full project from a template.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    query_params : dict, optional
        additional query parameters forwarded to ``JmsApi.get_task_definition_templates()``.  Make sure to use offset and limit for pagination.
    include_params : bool, optional
        include execution_context / environment param details.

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

        params: dict = {}
        if query_params:
            params.update(query_params)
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
                    "The tool will interactively ask for execution parameters, environment variables, "
                    "and input file paths — all pre-filled with template defaults."
                ),
            },
            indent=2,
            default=str,
        )
    except Exception as e:
        logger.error("get_task_definition_templates failed: %s", e)
        return f"Error: {e}"

class _TemplateApplicator:
    """Orchestrates creating an HPS project from a task definition template.

    Each logical step of the workflow lives in its own method, making the
    overall flow in :meth:`run` easy to follow at a glance.
    """

    def __init__(
        self,
        client,
        project_name: str,
        software_version: Optional[str],
        num_cores: int,
        max_execution_time: float,
        num_jobs: int,
    ) -> None:
        self._client = client
        self._project_name = project_name
        self._software_version = software_version
        self._num_cores = num_cores
        self._max_execution_time = max_execution_time
        self._num_jobs = num_jobs
        self._jms_api = JmsApi(client)
        # Populated during run()
        self._template = None
        self._execution_context: dict = {}
        self._environment: dict = {}
        self._resource_requirements: dict = {}
        self._elicited_files: list[dict] = []
        self._sw_name: Optional[str] = None
        self._sw_version: Optional[str] = None
        self._elicitation_supported: bool = True

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    async def run(self, ctx: Context, template_id: str) -> str:
        """Execute the full workflow and return a human-readable summary."""
        result = self._fetch_template(template_id)
        if isinstance(result, str):
            return result  # error message

        if not await self._elicit_execution_context(ctx):
            return "Project creation cancelled."
        if not await self._elicit_environment(ctx):
            return "Project creation cancelled."
        if not await self._elicit_input_files(ctx):
            return "Project creation cancelled."

        self._resolve_software_version()

        project = self._create_project()
        project_api = ProjectApi(self._client, project.id)
        exec_script_file = self._copy_execution_script(project_api)
        created_files, input_file_ids, output_file_ids = self._create_files(project_api)
        task_def = self._create_task_definition(
            project_api, exec_script_file, input_file_ids, output_file_ids
        )
        job_def = self._create_job_definition(project_api, task_def)
        created_jobs = self._create_jobs(project_api, job_def)

        return self._build_summary(
            project, task_def, job_def, created_files, exec_script_file, created_jobs
        )

    # ------------------------------------------------------------------
    # Step 1 — fetch template
    # ------------------------------------------------------------------

    def _fetch_template(self, template_id: str):
        templates = self._jms_api.get_task_definition_templates(id=template_id)
        if not templates:
            return f"Template not found: {template_id}"
        self._template = templates[0]
        # Pre-merge resource_requirements from the template so distributed, num_cores, etc. are
        # applied even if the caller doesn't explicitly set them.
        rr_raw = getattr(self._template, "resource_requirements", None)
        self._resource_requirements = _merge(rr_raw, None)

    # ------------------------------------------------------------------
    # Steps 2-4 — interactive elicitation
    # ------------------------------------------------------------------

    async def _elicit_execution_context(self, ctx: Context) -> bool:
        """Elicit execution context params; returns False if the user cancels."""
        self._execution_context = _merge(self._template.execution_context, None)
        model = _build_elicit_model(self._template.execution_context)
        if model is None:
            return True
        try:
            result = await ctx.elicit(
                f"Configure execution parameters for '{self._template.name}' "
                "(defaults are pre-filled — confirm or adjust):",
                response_type=model,
            )
            if result.action == "cancel":
                return False
            if result.action == "accept":
                self._execution_context = result.data.model_dump()
        except Exception as e:
            logger.debug("Elicitation not supported by this client (%s); using template defaults.", e)
            self._elicitation_supported = False
        return True

    async def _elicit_environment(self, ctx: Context) -> bool:
        """Elicit environment variables; returns False if the user cancels."""
        self._environment = _merge(self._template.environment, None)
        model = _build_elicit_model(self._template.environment)
        if model is None:
            return True
        try:
            result = await ctx.elicit(
                f"Configure environment variables for '{self._template.name}' "
                "(defaults are pre-filled — confirm or adjust):",
                response_type=model,
            )
            if result.action == "cancel":
                return False
            if result.action == "accept":
                self._environment = result.data.model_dump()
        except Exception as e:
            logger.debug("Elicitation not supported by this client (%s); using template defaults.", e)
            self._elicitation_supported = False
        return True

    async def _elicit_input_files(self, ctx: Context) -> bool:
        """Elicit local paths for required input files; returns False if the user cancels."""
        required = [
            f for f in (self._template.input_files or []) if getattr(f, "required", True)
        ]
        model = _build_files_model(required)
        if model is None:
            return True
        try:
            result = await ctx.elicit(
                "Provide local file paths for required input files "
                "(leave blank to upload later via the HPS UI):",
                response_type=model,
            )
            if result.action == "cancel":
                return False
            if result.action == "accept":
                for name, path in result.data.model_dump().items():
                    if path and path.strip():
                        self._elicited_files.append({"name": name, "src": path.strip()})
        except Exception as e:
            logger.debug("Elicitation not supported by this client (%s); proceeding without file paths.", e)
            self._elicitation_supported = False
        return True

    # ------------------------------------------------------------------
    # Steps 5-11 — project creation
    # ------------------------------------------------------------------

    def _resolve_software_version(self) -> None:
        self._sw_name = None
        self._sw_version = self._software_version
        if self._template.software_requirements:
            req = self._template.software_requirements[0]
            self._sw_name = req.name
            if self._sw_version is None and req.versions:
                self._sw_version = req.versions[-1]

    def _create_project(self):
        return self._jms_api.create_project(
            Project(name=self._project_name, priority=1, active=True)
        )

    def _copy_execution_script(self, project_api):
        use_exec_script = bool(
            self._template.use_execution_script
            and self._template.use_execution_script is not _MISSING
        )
        if not use_exec_script:
            return None
        try:
            return project_api.copy_execution_script(self._template)
        except Exception as e:
            logger.warning("Could not copy execution script: %s", e)
            return None

    def _create_files(self, project_api) -> tuple[list, list, list]:
        files_to_create = []
        for tf in self._template.input_files or []:
            ep = getattr(tf, "evaluation_path", None) or tf.name
            files_to_create.append(
                File(name=tf.name, evaluation_path=ep, type=getattr(tf, "type", "application/octet-stream"))
            )
        for tf in self._template.output_files or []:
            ep = getattr(tf, "evaluation_path", None) or tf.name
            files_to_create.append(
                File(
                    name=tf.name, evaluation_path=ep,
                    type=getattr(tf, "type", "application/octet-stream"),
                    collect=getattr(tf, "collect", True), monitor=getattr(tf, "monitor", False),
                )
            )
        for uf in self._elicited_files:
            ep = uf.get("evaluation_path") or (
                PurePath(uf["src"]).name if uf.get("src") else uf["name"]
            )
            files_to_create.append(
                File(name=uf["name"], evaluation_path=ep, type=uf.get("type", "text/plain"), src=uf.get("src"))
            )

        created_files = project_api.create_files(files_to_create) if files_to_create else []
        file_ids = {f.name: f.id for f in created_files}

        template_input_names = {tf.name for tf in (self._template.input_files or [])}
        template_output_names = {tf.name for tf in (self._template.output_files or [])}
        user_input_names = {uf["name"] for uf in self._elicited_files}

        input_file_ids = [
            file_ids[n] for n in file_ids if n in template_input_names or n in user_input_names
        ]
        output_file_ids = [file_ids[n] for n in file_ids if n in template_output_names]
        return created_files, input_file_ids, output_file_ids

    def _create_task_definition(self, project_api, exec_script_file, input_file_ids, output_file_ids):
        # Build ResourceRequirements: start from template defaults, then apply explicit tool params.
        rr_kwargs = dict(self._resource_requirements)
        # Explicit tool param always overrides the template's num_cores default.
        rr_kwargs["num_cores"] = self._num_cores

        td_kwargs: dict[str, Any] = {
            "name": self._template.name,
            "execution_level": 0,
            "max_execution_time": self._max_execution_time,
            "resource_requirements": ResourceRequirements(**rr_kwargs),
            "input_file_ids": input_file_ids,
            "output_file_ids": output_file_ids,
            "success_criteria": SuccessCriteria(return_code=0),
        }
        if self._sw_name and self._sw_version:
            td_kwargs["software_requirements"] = [Software(name=self._sw_name, version=self._sw_version)]
        if exec_script_file:
            td_kwargs["use_execution_script"] = True
            td_kwargs["execution_script_id"] = exec_script_file.id
        elif self._template.execution_command and self._template.execution_command is not _MISSING:
            td_kwargs["execution_command"] = self._template.execution_command
        if self._environment:
            td_kwargs["environment"] = self._environment
        if self._execution_context:
            td_kwargs["execution_context"] = self._execution_context
        return project_api.create_task_definitions([TaskDefinition(**td_kwargs)])[0]

    def _create_job_definition(self, project_api, task_def):
        return project_api.create_job_definitions(
            [JobDefinition(name=f"{self._project_name} - JobDef", active=True, task_definition_ids=[task_def.id])]
        )[0]

    def _create_jobs(self, project_api, job_def) -> list:
        if self._num_jobs <= 0:
            return []
        jobs = [
            Job(name=f"Job.{i}", eval_status="pending", job_definition_id=job_def.id)
            for i in range(self._num_jobs)
        ]
        return project_api.create_jobs(jobs)

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------

    def _build_summary(self, project, task_def, job_def, created_files, exec_script_file, created_jobs) -> str:
        parts = [
            f"Project created: {project.name} (id={project.id})",
            f"Template: {self._template.name}",
        ]
        if self._sw_name:
            parts.append(f"Software: {self._sw_name} {self._sw_version or ''}")
        parts.append(f"Task definition: {task_def.name} (id={task_def.id})")
        parts.append(f"Job definition: {job_def.name} (id={job_def.id})")
        parts.append(f"Files: {len(created_files)}")
        if exec_script_file:
            parts.append(f"Execution script: {exec_script_file.name}")
        if created_jobs:
            parts.append(f"Jobs: {len(created_jobs)} (eval_status=pending)")
        if not self._elicitation_supported:
            parts.append("\n⚠️  Interactive configuration was not supported by your MCP client.")
            parts.append("Template defaults were applied automatically:")
            if self._execution_context:
                parts.append(
                    "  Execution context: "
                    + ", ".join(f"{k}={v!r}" for k, v in self._execution_context.items())
                )
            if self._environment:
                parts.append(
                    "  Environment: "
                    + ", ".join(f"{k}={v!r}" for k, v in self._environment.items())
                )
            parts.append("You can adjust these settings at any time via the HPS UI.")
        return "\n".join(parts)


@app.tool(tags={"templates"})
async def apply_task_definition_template(
    ctx: Context,
    template_id: str,
    project_name: str,
    software_version: Optional[str] = None,
    num_cores: int = 1,
    max_execution_time: float = 3600.0,
    num_jobs: int = 0,
) -> str:
    """Create a complete HPS project from a task definition template.

    Creates a project with a job definition, task definition (from the
    template), files, and optionally jobs ready to submit.

    The tool interactively collects configuration via user prompts:

    - **Execution context**: Template parameters pre-populated with defaults
      (e.g. solver mode, precision, MPI type). Confirm or adjust before
      the project is created.
    - **Environment variables**: Template-defined environment overrides,
      shown with their defaults.
    - **Input files**: Local paths for any required template files.
      Leave blank to upload later via the HPS UI.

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
    num_jobs : int, optional
        Number of jobs to create with ``eval_status="pending"``.
        Default is ``0`` (no jobs).

    Returns
    -------
    str
        Summary of created resources, or an abort message if the user
        cancelled.

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

    try:
        return await _TemplateApplicator(
            client=client,
            project_name=project_name,
            software_version=software_version,
            num_cores=num_cores,
            max_execution_time=max_execution_time,
            num_jobs=num_jobs,
        ).run(ctx, template_id)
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
