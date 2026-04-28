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
from typing import Any, List, Optional, Union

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
from ansys.hps.mcp.tools._utils import CLIENT_NOT_CONNECTED, fmt, fmt_list, get_client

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
    id: Optional[Union[str, List[str]]] = None,
    name: Optional[str] = None,
    version: Optional[str] = None,
    fields: Optional[Union[str, List[str]]] = None,
    limit: Optional[int] = None,
    include_params: bool = False,
    query_params: Optional[dict] = None,
) -> str:
    """List task definition templates on the HPS server.

    Use ``apply_task_definition_template`` to create a full project from a template.

    To filter the list by name, use the ``name`` argument (this is the *only*
    name-filter argument — there is no ``filter``, ``query``, or ``search``
    parameter). To look up specific templates by ID, use ``id`` (accepts a
    single string or a list of strings — there is no ``ids``, ``template_id``,
    or ``template_ids`` argument).

    Args:
        id: Filter by template ID. Accepts a single ID string or a list of
            ID strings. Use the *same name* (``id``) that
            ``apply_task_definition_template`` uses.
        name: Substring filter on template name (case-insensitive). This is
            the primary name-filter argument; pass the search term here
            (e.g. ``name="mapdl"``).
        version: Filter by version string (substring, case-insensitive), e.g. ``"2027 R1"``.
        fields: Comma-separated fields to return, e.g. ``"id,name,version"``.
        limit: Maximum number of templates to return.
        include_params: When True, include execution_context and environment params.
        query_params: Any additional query parameters.

    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

    try:
        jms_api = JmsApi(client)

        params: dict = {}
        if id is not None:
            params["id"] = id
        if name is not None:
            params["name.icontains"] = name
        if version is not None:
            params["version.icontains"] = version
        if fields is not None:
            params["fields"] = fields if isinstance(fields, list) else [f.strip() for f in fields.split(",")]
        if limit is not None:
            params["limit"] = limit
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
                    "apply_task_definition_template(id='<id>', project_name='<name>', "
                    "software_version='<version>', num_cores=<N>, num_jobs=<N>, "
                    "input_files={'<key>': '/local/path'}). "
                    "Populate ALL arguments you already know from the conversation — "
                    "do not omit project_name, software_version, num_cores, or input_files if the user provided them."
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
        project_name: Optional[str],
        software_version: Optional[str],
        num_cores: Optional[int],
        max_execution_time: float,
        num_jobs: int,
        input_files: Optional[dict],
        execution_context: Optional[dict],
        resource_requirements: Optional[dict],
        environment: Optional[dict],
    ) -> None:
        self._client = client
        self._project_name = project_name
        self._software_version = software_version
        self._num_cores = num_cores
        self._max_execution_time = max_execution_time
        self._num_jobs = num_jobs
        self._provided_input_files = input_files or {}
        self._execution_context_overrides = execution_context or {}
        self._resource_requirements_overrides = resource_requirements or {}
        self._environment_overrides = environment or {}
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

        self._execution_context = _merge(self._template.execution_context, self._execution_context_overrides)
        self._environment = _merge(self._template.environment, self._environment_overrides)

        if not await self._elicit_project_name(ctx):
            return "Project creation cancelled."
        if not await self._elicit_num_cores(ctx):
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
        # applied even if the caller doesn't explicitly set them.  Caller overrides win.
        rr_raw = getattr(self._template, "resource_requirements", None)
        self._resource_requirements = _merge(rr_raw, self._resource_requirements_overrides)

    # ------------------------------------------------------------------
    # Steps 2-4 — interactive elicitation
    # ------------------------------------------------------------------

    async def _elicit_project_name(self, ctx: Context) -> bool:
        """Elicit project name if not already specified; returns False if the user cancels."""
        if self._project_name:
            return True
        default_name = self._template.name if self._template else "My Project"
        ProjectNameModel = create_model(
            "ProjectName",
            project_name=(str, Field(default=default_name, description="Name for the new HPS project.")),
        )
        try:
            result = await ctx.elicit("What should the project be named?", response_type=ProjectNameModel)
            if result.action == "cancel":
                return False
            if result.action == "accept":
                self._project_name = result.data.project_name or default_name
        except Exception as e:
            logger.debug("Elicitation not supported by this client (%s); using default project name.", e)
            self._project_name = default_name
            self._elicitation_supported = False
        return True

    async def _elicit_num_cores(self, ctx: Context) -> bool:
        """Elicit number of CPU cores if not already specified; returns False if the user cancels."""
        if self._num_cores is not None:
            return True
        NumCoresModel = create_model(
            "NumCores",
            num_cores=(int, Field(default=1, description="Number of CPU cores to allocate per job.")),
        )
        try:
            result = await ctx.elicit(
                "How many CPU cores should be allocated per job?",
                response_type=NumCoresModel,
            )
            if result.action == "cancel":
                return False
            if result.action == "accept":
                self._num_cores = result.data.num_cores
        except Exception as e:
            logger.debug("Elicitation not supported by this client (%s); defaulting num_cores=1.", e)
            self._num_cores = 1
            self._elicitation_supported = False
        return True

    async def _elicit_input_files(self, ctx: Context) -> bool:
        """Elicit local paths for required input files not already provided; returns False if the user cancels."""
        template_files = {f.name: f for f in (self._template.input_files or [])}
        template_eval_paths = {
            PurePath(getattr(f, "evaluation_path", None) or f.name).name: f.name
            for f in (self._template.input_files or [])
        }

        # Pre-populate from files provided by the caller.
        # Accept exact template name matches, or fall back to matching by local filename / eval_path stem.
        for key, path in self._provided_input_files.items():
            if not path or not str(path).strip():
                continue
            path = str(path).strip()
            local_basename = PurePath(path).name
            if key in template_files:
                template_name = key
            elif local_basename in template_eval_paths:
                template_name = template_eval_paths[local_basename]
            elif local_basename in template_files:
                template_name = local_basename
            elif len(template_files) == 1:
                # Single-file template — accept whatever key the caller used
                template_name = next(iter(template_files))
            else:
                template_name = key  # best effort
            self._elicited_files.append({"name": template_name, "src": path})

        provided_names = {f["name"] for f in self._elicited_files}
        missing = [
            f
            for f in (self._template.input_files or [])
            if getattr(f, "required", True) and f.name not in provided_names
        ]
        model = _build_files_model(missing)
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
        # Use elicited/provided num_cores; fall back to template default or 1.
        rr_kwargs["num_cores"] = self._num_cores if self._num_cores is not None else rr_kwargs.get("num_cores", 1)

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
            parts.append("Template defaults were applied automatically.")
            parts.append("You can adjust these settings at any time via the HPS UI.")
        return "\n".join(parts)


@app.tool(tags={"templates"})
async def apply_task_definition_template(
    ctx: Context,
    id: str,
    project_name: Optional[str] = None,
    software_version: Optional[str] = None,
    num_cores: Optional[int] = None,
    max_execution_time: float = 3600.0,
    num_jobs: int = 0,
    input_files: Optional[dict] = None,
    execution_context: Optional[dict] = None,
    resource_requirements: Optional[dict] = None,
    environment: Optional[dict] = None,
) -> str:
    """Create a complete HPS project from a task definition template.

    Creates a project with a job definition, task definition (from the
    template), files, and optionally jobs ready to submit.

    A template defines three independent parameter groups, each with its
    own override dict. Pick the right one based on the template's schema
    (use ``get_task_definition_templates(id=..., include_params=True)``
    to inspect):

    - **resource_requirements** — hardware/scheduler settings such as
      ``num_cores``, ``distributed``, ``num_gpus``, ``memory``, ``platform``.
      Example::

          resource_requirements={"distributed": True, "num_gpus": 1}

      Note: ``num_cores`` is also exposed as a dedicated top-level kwarg
      for ergonomics, but you can equivalently set it inside
      ``resource_requirements``.

    - **execution_context** — solver/application-specific parameters
      defined by the template (e.g. for MAPDL: ``mpi_type``,
      ``additional_args``, ``amfg``; for Fluent: ``mode``, ``dimension``,
      ``double_precision``, ``capability_level``). Example::

          execution_context={"mpi_type": "intelmpi", "additional_args": "-foo"}

    - **environment** — environment variables (e.g. ``ANSWAIT``,
      ``SCHEDULER_TIGHT_COUPLING``). Example::

          environment={"ANSWAIT": "1"}

    Defaults from the template are applied automatically; only pass keys
    you actually want to override. There is NO ``extra_params``,
    ``custom_settings``, ``options``, or ``params`` argument — every
    override goes into one of the three dicts above.

    **Always populate all known arguments from the conversation context.**
    Do NOT omit ``project_name``, ``num_cores``, or ``input_files`` if the
    user has already provided that information — pass them directly rather
    than relying on interactive prompts.

    For ``input_files``: this is a *dict* mapping a key to a local path,
    even when only a single file is needed. Pass ``input_files={"any_key":
    "/local/path"}`` — the tool matches by filename automatically. There
    is no singular ``input_file`` argument.

    **Exact parameter names** (do not guess alternatives — there are NO aliases):

    - Software version → ``software_version`` (not ``version``)
    - CPU cores → ``num_cores`` (not ``cores`` or ``num_cpu_cores``)
    - Local input file paths → ``input_files`` (always plural, always a dict)
    - Hardware/scheduler overrides (``distributed``, ``num_gpus``, ...) →
      ``resource_requirements`` dict
    - Solver/application overrides (``mpi_type``, ``mode``, ...) →
      ``execution_context`` dict
    - Environment variables → ``environment`` dict

    Args:
        id: ID of the task definition template to apply.
        project_name: Name for the new project. Pass if known; prompted only if truly omitted.
        software_version: Software version to use (e.g. ``"2024 R2"``).
        num_cores: CPU cores per job. Pass if known; prompted only if truly omitted.
        max_execution_time: Max seconds per job (default 3600).
        num_jobs: Number of jobs to create immediately (default 0).
        input_files: Dict ``{"key": "/local/path"}`` for each required file.
            Use the template file name as key, or any key for single-file templates.
            Always a dict, even for a single file.
        execution_context: Dict of solver/application-specific overrides.
            Keys are template-specific.
        resource_requirements: Dict of hardware/scheduler overrides
            (e.g. ``distributed``, ``num_gpus``, ``memory``).
        environment: Dict of environment variable overrides.

    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

    try:
        return await _TemplateApplicator(
            client=client,
            project_name=project_name,
            software_version=software_version,
            num_cores=num_cores,
            max_execution_time=max_execution_time,
            num_jobs=num_jobs,
            input_files=input_files,
            execution_context=execution_context,
            resource_requirements=resource_requirements,
            environment=environment,
        ).run(ctx, id)
    except Exception as e:
        logger.error("apply_task_definition_template failed: %s", e)
        return f"Error: {e}"



@app.tool(tags={"templates"})
def create_task_definition_templates(
    ctx: Context,
    templates: list[dict],
) -> str:
    """Create one or more task definition templates on the HPS server."""
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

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

    Each dict must include an ``id`` field plus any fields to modify.

    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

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
    """Delete one or more task definition templates from the HPS server."""
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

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
    """Copy one or more task definition templates on the HPS server."""
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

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
