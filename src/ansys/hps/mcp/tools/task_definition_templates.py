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

"""HPS task definition template tools."""

import json
from pathlib import PurePath
from typing import Any, List, Optional, Union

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
from marshmallow import missing
from pydantic import Field, create_model

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import CLIENT_NOT_CONNECTED, get_client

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
    """Format template parameter groups into a params dict."""
    if not raw or raw is missing:
        return None
    if isinstance(raw, dict):
        items = raw.items()
    else:
        # Schema object (such as TemplateResourceRequirements) — iterate non-missing attrs
        items = ((k, v) for k, v in vars(raw).items() if v is not missing)  # type: ignore[assignment]
    return {k: _fmt_param(v) for k, v in items}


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
    if template_raw and template_raw is not missing:
        if isinstance(template_raw, dict):
            items = template_raw.items()
        else:
            # Schema object — iterate over non-missing attributes
            items = ((k, v) for k, v in vars(template_raw).items() if v is not missing)  # type: ignore[assignment]
        for k, v in items:
            if hasattr(v, "default"):
                default_val = v.default
            elif isinstance(v, dict):
                if "default" not in v:
                    continue  # param has no default defined — skip it
                default_val = v.get("default")
            else:
                default_val = v
            # Skip marshmallow.missing sentinel — the param has no usable default.
            # None is preserved: it is a valid explicit default.
            if default_val is missing:
                continue
            merged[k] = default_val
    if overrides:
        merged.update(overrides)
    return merged


def _get_param_attr(v, attr: str) -> Any:
    """Get a named attribute from a param object or dict, returning None for missing sentinels."""
    if hasattr(v, attr):
        val = getattr(v, attr)
        return None if val is missing else val
    if isinstance(v, dict):
        return v.get(attr)
    return None


def _build_elicit_model(template_raw) -> Optional[type]:
    """Build a dynamic Pydantic model for ``ctx.elicit()``.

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
    if not template_raw or template_raw is missing:
        return None

    fields: dict[str, Any] = {}
    for k, v in template_raw.items():
        type_str = _get_param_attr(v, "type")
        description = _get_param_attr(v, "description") or ""
        value_list = _get_param_attr(v, "value_list")

        # Extract default; missing and None both produce a blank str field.
        if hasattr(v, "default"):
            default_val = None if v.default is missing else v.default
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


def _fmt_task_definition_template(t) -> dict:
    """Format a TaskDefinitionTemplate into a concise dict."""
    sw = [{"name": s.name, "versions": s.versions} for s in (t.software_requirements or [])]

    d = {"id": t.id, "name": t.name, "version": t.version}
    if sw:
        d["software_requirements"] = sw
    if t.description and t.description is not missing:
        d["description"] = t.description
    d["use_execution_script"] = bool(
        t.use_execution_script and t.use_execution_script is not missing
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

    for attr, key in (
        ("resource_requirements", "resource_requirements_params"),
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
    query_params: Optional[dict] = None,
) -> str:
    """List task definition templates on the HPS server.

    Use ``apply_task_definition_template`` to create a full project from
    a template once you've found the one you want.

    Each template in the output includes ``resource_requirements_params``,
    ``execution_context_params``, and ``environment_params``, Use these
    to discover valid override keys for ``apply_task_definition_template``.

    Parameters
    ----------
    ctx : Context
        MCP server context.
    id : str or list of str, optional
        Filter by template ID. This parameter accepts a single ID string or
        a list of ID strings.
    name : str, optional
        Substring filter on template name (case-insensitive),
        such as ``name="mapdl"``.
    version : str, optional
        Substring filter on version (case-insensitive),
        such as ``"2027 R1"``.
    fields : str or list of str, optional
        Comma-separated fields to return, such as ``"id,name,version"``.
    limit : int, optional
        Maximum number of templates to return.
    query_params : dict, optional
        Any additional query parameters.

    Returns
    -------
    str
        JSON-formatted string containing the list of task definition templates matching the filters,
        or an error message.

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
            params["fields"] = (
                fields if isinstance(fields, list) else [f.strip() for f in fields.split(",")]
            )
        if limit is not None:
            params["limit"] = limit
        if query_params:
            params.update(query_params)
        result_templates = jms_api.get_task_definition_templates(**params)
        result = [_fmt_task_definition_template(t) for t in result_templates]
        return json.dumps(
            {
                "templates": result,
                "next_step": (
                    "To create a project from a template call: "
                    "apply_task_definition_template(id='<id>', project_name='<name>', "
                    "software_version='<version>', num_cores=<N>, num_jobs=<N>, "
                    "input_files={'<key>': '/local/path'}). "
                    "Pass hardware overrides in resource_requirements={...}, "
                    "solver overrides in execution_context={...}, "
                    "and env-var overrides in environment={...}. "
                    "Populate ALL arguments you already know from the conversation."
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
        self._template: Optional[TaskDefinitionTemplate] = None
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

        self._execution_context = _merge(
            self._template.execution_context,  # type: ignore[union-attr]
            self._execution_context_overrides,
        )
        self._environment = _merge(self._template.environment, self._environment_overrides)  # type: ignore[union-attr]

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
        # Pre-merge resource_requirements from the template so distributed, num_cores, and
        # other settings are applied even if the caller doesn't explicitly set them.
        # Caller overrides win.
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
        project_name_model = create_model(
            "ProjectName",
            project_name=(
                str,
                Field(default=default_name, description="Name for the new HPS project."),
            ),
        )
        try:
            result = await ctx.elicit(
                "What should the project be named?", response_type=project_name_model
            )
            if result.action == "cancel":
                return False
            if result.action == "accept":
                self._project_name = result.data.project_name or default_name  # type: ignore[attr-defined]
        except Exception as e:
            logger.debug(
                "Elicitation not supported by this client (%s); using default project name.", e
            )
            self._project_name = default_name
            self._elicitation_supported = False
        return True

    async def _elicit_num_cores(self, ctx: Context) -> bool:
        """Elicit number of CPU cores if not already specified."""
        if self._num_cores is not None:
            return True
        # Use the template's default num_cores (from resource_requirements) so the
        # pre-filled value in the elicitation dialog is meaningful, not a hardcoded 1.
        template_default = self._resource_requirements.get("num_cores", 1)
        num_cores_model = create_model(
            "NumCores",
            num_cores=(
                int,
                Field(
                    default=template_default, description="Number of CPU cores to allocate per job."
                ),
            ),
        )
        try:
            result = await ctx.elicit(
                "How many CPU cores should be allocated per job?",
                response_type=num_cores_model,
            )
            if result.action == "cancel":
                return False
            if result.action == "accept":
                self._num_cores = result.data.num_cores  # type: ignore[attr-defined]
        except Exception as e:
            logger.debug(
                "Elicitation not supported by this client (%s); using template default "
                "num_cores=%s.",
                e,
                template_default,
            )
            self._num_cores = template_default
            self._elicitation_supported = False
        return True

    async def _elicit_input_files(self, ctx: Context) -> bool:
        """Elicit local paths for required input files not already provided."""
        template_files = {f.name: f for f in (self._template.input_files or [])}  # type: ignore[union-attr]
        template_eval_paths = {
            PurePath(getattr(f, "evaluation_path", None) or f.name).name: f.name
            for f in (self._template.input_files or [])  # type: ignore[union-attr]
        }

        # Pre-populate from files provided by the caller.
        # Accept exact template names, or fall back to local filename/eval_path stem.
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
            for f in (self._template.input_files or [])  # type: ignore[union-attr]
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
            logger.debug(
                "Elicitation not supported by this client (%s); proceeding without file paths.", e
            )
            self._elicitation_supported = False
        return True

    # ------------------------------------------------------------------
    # Steps 5-11 — project creation
    # ------------------------------------------------------------------

    def _resolve_software_version(self) -> None:
        self._sw_name = None
        self._sw_version = self._software_version
        if self._template.software_requirements:  # type: ignore[union-attr]
            req = self._template.software_requirements[0]  # type: ignore[union-attr]
            self._sw_name = req.name
            if self._sw_version is None and req.versions:
                self._sw_version = req.versions[-1]

    def _create_project(self):
        return self._jms_api.create_project(
            Project(name=self._project_name, priority=1, active=True)
        )

    def _copy_execution_script(self, project_api):
        use_exec_script = bool(
            self._template.use_execution_script  # type: ignore[union-attr]
            and self._template.use_execution_script is not missing  # type: ignore[union-attr]
        )
        if not use_exec_script:
            return None
        try:
            return project_api.copy_execution_script(self._template)  # type: ignore[arg-type]
        except Exception as e:
            logger.warning("Could not copy execution script: %s", e)
            return None

    def _create_files(self, project_api) -> tuple[list, list, list]:
        files_to_create = []
        for tf in self._template.input_files or []:  # type: ignore[union-attr]
            ep = getattr(tf, "evaluation_path", None) or tf.name
            files_to_create.append(
                File(
                    name=tf.name,
                    evaluation_path=ep,
                    type=getattr(tf, "type", "application/octet-stream"),
                )
            )
        for tf in self._template.output_files or []:  # type: ignore[union-attr]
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
        for uf in self._elicited_files:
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

        created_files = project_api.create_files(files_to_create) if files_to_create else []
        file_ids = {f.name: f.id for f in created_files}

        template_input_names = {tf.name for tf in (self._template.input_files or [])}  # type: ignore[union-attr]
        template_output_names = {tf.name for tf in (self._template.output_files or [])}  # type: ignore[union-attr]
        user_input_names = {uf["name"] for uf in self._elicited_files}

        input_file_ids = [
            file_ids[n] for n in file_ids if n in template_input_names or n in user_input_names
        ]
        output_file_ids = [file_ids[n] for n in file_ids if n in template_output_names]
        return created_files, input_file_ids, output_file_ids

    def _create_task_definition(
        self, project_api, exec_script_file, input_file_ids, output_file_ids
    ):
        # Build ResourceRequirements: start from template defaults, then apply explicit tool params.
        rr_kwargs = dict(self._resource_requirements)
        # Use elicited/provided num_cores; fall back to template default or 1.
        rr_kwargs["num_cores"] = (
            self._num_cores if self._num_cores is not None else rr_kwargs.get("num_cores", 1)
        )

        td_kwargs: dict[str, Any] = {
            "name": self._template.name,  # type: ignore[union-attr]
            "execution_level": 0,
            "max_execution_time": self._max_execution_time,
            "resource_requirements": ResourceRequirements(**rr_kwargs),
            "input_file_ids": input_file_ids,
            "output_file_ids": output_file_ids,
            "success_criteria": SuccessCriteria(return_code=0),
        }
        if self._sw_name and self._sw_version:
            td_kwargs["software_requirements"] = [
                Software(name=self._sw_name, version=self._sw_version)
            ]
        if exec_script_file:
            td_kwargs["use_execution_script"] = True
            td_kwargs["execution_script_id"] = exec_script_file.id
        elif self._template.execution_command and self._template.execution_command is not missing:
            td_kwargs["execution_command"] = self._template.execution_command
        if self._environment:
            td_kwargs["environment"] = self._environment
        if self._execution_context:
            td_kwargs["execution_context"] = self._execution_context
        return project_api.create_task_definitions([TaskDefinition(**td_kwargs)])[0]

    def _create_job_definition(self, project_api, task_def):
        return project_api.create_job_definitions(
            [
                JobDefinition(
                    name=f"{self._project_name} - JobDef",
                    active=True,
                    task_definition_ids=[task_def.id],
                )
            ]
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

    def _build_summary(
        self, project, task_def, job_def, created_files, exec_script_file, created_jobs
    ) -> str:
        parts = [
            f"Project created: {project.name} (id={project.id})",
            f"Template: {self._template.name}",  # type: ignore[union-attr]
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
    id: Optional[str] = None,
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
    template), files, and optionally jobs ready to submit. Defaults from
    the template are applied automatically. Pass only keys you want to
    override.

    Override keys belong in whichever of ``resource_requirements``,
    ``execution_context``, or ``environment`` they appear under in the
    template. Inspect a template with
    ``get_task_definition_templates(id=...)`` to see
    the exact structure and discover which dictionary each key lives in.

    ``input_files`` is always a dict ``{"key": "/local/path"}``, even for
    a single file. Matching is done by filename.

    Parameters
    ----------
    ctx : Context
        MCP server context.
    id : str, default: None
        Required — ID of the task definition template to apply
        (obtain it from ``get_task_definition_templates``).
    project_name : str, default: None
        Name for the new project. You are prompted if the project
        name is omitted.
    software_version : str, default: None
        Software version to use (such as ``"2024 R2"``).
    num_cores : int, default: None
        CPU cores per job. Equivalent to
        ``resource_requirements={"num_cores": N}``. Prompted if omitted.
    max_execution_time : float, default: 3600.0
        Maximum seconds per job .
    num_jobs : int, default: 0
        Number of jobs to create immediately.
    input_files : dict, default: None
        Dictionary ``{"key": "/local/path"}`` for each required file.
    execution_context : dict, default: None
        Dictionary of solver/application-specific overrides.
    resource_requirements : dict, default: None
        Dictionary of hardware/scheduler overrides.
    environment : dict, default: None
        Dict of environment variable overrides.

    """
    if (client := get_client(ctx)) is None:
        return CLIENT_NOT_CONNECTED

    if not id:
        return (
            "Error: 'id' (template ID) is required. "
            "Call get_task_definition_templates(name='<search>') first to find the "
            "template you want, then pass its 'id' field as the 'id' argument here. "
            "Example: apply_task_definition_template(id='<template-id>', "
            "project_name='My Project', num_cores=4, input_files={'inp': '/path/to/file'})."
        )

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

    Each dictionary must include an ``id`` field plus any fields to modify.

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
