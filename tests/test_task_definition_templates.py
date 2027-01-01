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

"""Tests for task definition template tools."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

import ansys.hps.mcp.tools.task_definition_templates as template_tools
from ansys.hps.mcp.tools.task_definition_templates import (
    _build_elicit_model,
    _build_files_model,
    _fmt_param,
    _fmt_param_group,
    _fmt_task_definition_template,
    _get_param_attr,
    _merge,
    get_task_definition_templates,
)


def _assert_elicitation_schema_is_non_nullable(model: type) -> None:
    """Assert a generated elicitation model avoids nullable/anyOf schema fields."""
    schema_json = json.dumps(model.model_json_schema())
    assert '"anyOf"' not in schema_json
    assert '"null"' not in schema_json


@pytest.fixture()
def mock_ctx():
    """Create a mock MCP context with a fake HPS client."""
    ctx = MagicMock()
    ctx.fastmcp._lifespan_result.client = MagicMock()
    return ctx


@pytest.fixture()
def mock_jms_cls():
    """Replace the JMS API with a local mock for a single test."""
    original = template_tools.JmsApi
    mock = MagicMock()
    template_tools.JmsApi = mock
    yield mock
    template_tools.JmsApi = original


class TestMerge:
    """Unit tests for the _merge() helper."""

    def test_normal_defaults_included(self):
        """Parameters with plain default values are included."""

        class Param:
            def __init__(self, default):
                self.default = default

        raw = {"mode": Param("solution"), "double_precision": Param(True)}
        result = _merge(raw, None)
        assert result == {"mode": "solution", "double_precision": True}

    def test_none_default_included(self):
        """None is a valid default and must not be dropped."""

        class Param:
            def __init__(self, default):
                self.default = default

        raw = {"additional_args": Param(None)}
        result = _merge(raw, None)
        assert "additional_args" in result
        assert result["additional_args"] is None

    def test_marshmallow_missing_skipped(self):
        """Parameters whose default is marshmallow.missing are excluded."""
        from marshmallow import missing

        class Param:
            def __init__(self, default):
                self.default = default

        raw = {"mode": Param("solution"), "unset": Param(missing)}
        result = _merge(raw, None)
        assert "mode" in result
        assert "unset" not in result

    def test_overrides_win(self):
        """Caller overrides take precedence over template defaults."""

        class Param:
            def __init__(self, default):
                self.default = default

        raw = {"mode": Param("solution"), "dimension": Param("3d")}
        result = _merge(raw, {"mode": "meshing"})
        assert result["mode"] == "meshing"
        assert result["dimension"] == "3d"

    def test_dict_params(self):
        """Dict-style params (as returned by JSON loading) are handled."""
        raw = {"mode": {"default": "solution"}, "additional_args": {"default": None}}
        result = _merge(raw, None)
        assert result["mode"] == "solution"
        assert result["additional_args"] is None

    def test_empty_raw(self):
        """Empty / missing raw returns an empty dict."""
        assert _merge(None, None) == {}
        assert _merge({}, None) == {}

    def test_result_is_json_serializable(self):
        """Merged result must always be JSON-serializable (no marshmallow sentinels)."""
        from marshmallow import missing

        class Param:
            def __init__(self, default):
                self.default = default

        raw = {
            "mode": Param("solution"),
            "flag": Param(True),
            "none_val": Param(None),
            "unset": Param(missing),
        }
        result = _merge(raw, None)
        json.dumps(result)  # must not raise


class TestGetTaskDefinitionTemplates:
    """Verify that query_params are forwarded to JmsApi.get_task_definition_templates."""

    def test_query_params_forwarded(self, mock_jms_cls, mock_ctx):
        """Arbitrary query_params are merged into the API call."""
        mock_jms_cls.return_value.get_task_definition_templates.return_value = []

        get_task_definition_templates(
            mock_ctx,
            query_params={
                "name.icontains": "sim",
                "sort": "-creation_time",
                "limit": 10,
                "active": True,
            },
        )

        call_kwargs = mock_jms_cls.return_value.get_task_definition_templates.call_args[1]
        assert call_kwargs["name.icontains"] == "sim"
        assert call_kwargs["sort"] == "-creation_time"
        assert call_kwargs["limit"] == 10
        assert call_kwargs["active"] is True

    def test_template_response_includes_template_metadata(self, mock_jms_cls, mock_ctx):
        """Template results provide metadata for follow-on creation workflows."""
        template = MagicMock()
        template.id = "template-1"
        template.name = "Fluent"
        template.version = "2025 R1"
        template.description = "Run Fluent"
        template.software_requirements = []
        template.use_execution_script = True
        template.input_files = []
        template.resource_requirements = None
        template.execution_context = None
        template.environment = None
        mock_jms_cls.return_value.get_task_definition_templates.return_value = [template]

        result = json.loads(get_task_definition_templates(mock_ctx, name="Fluent", limit=1))

        assert result["templates"][0]["name"] == "Fluent"
        assert result["templates"][0]["description"] == "Run Fluent"
        mock_jms_cls.return_value.get_task_definition_templates.assert_called_once_with(
            **{"name.icontains": "Fluent", "limit": 1}
        )


class TestBuildElicitModel:
    """Tests for _build_elicit_model."""

    def test_string_field_with_default(self):
        """String params produce str fields with the correct default."""
        raw = {"mode": {"default": "solution", "type": "string", "description": "Solver mode"}}
        M = _build_elicit_model(raw)
        assert M is not None
        m = M()
        assert m.mode == "solution"

    def test_bool_field(self):
        """Bool params produce bool fields."""
        raw = {"double_precision": {"default": True, "type": "bool"}}
        M = _build_elicit_model(raw)
        assert M is not None
        m = M()
        assert m.double_precision is True

    def test_integer_field_is_inferred_from_default(self):
        """Integer defaults produce integer fields when metadata is absent."""
        M = _build_elicit_model({"num_cores": {"default": 4}})

        assert M is not None
        assert M.model_fields["num_cores"].annotation is int
        assert M().num_cores == 4

    def test_float_field_is_inferred_from_default(self):
        """Float defaults produce float fields when metadata is absent."""
        M = _build_elicit_model({"tolerance": {"default": 0.001}})

        assert M is not None
        assert M.model_fields["tolerance"].annotation is float
        assert M().tolerance == 0.001

    def test_choices_supply_a_description_when_one_is_missing(self):
        """Value lists describe valid choices without requiring a base description."""
        M = _build_elicit_model({"mode": {"default": "solve", "value_list": ["solve", "mesh"]}})

        assert M is not None
        assert M.model_fields["mode"].description == "Valid values: solve, mesh."

    def test_enum_field_from_value_list(self):
        """Params with value_list include choices in the description instead of using Literal."""
        raw = {
            "mode": {
                "default": "solution",
                "type": "string",
                "description": "Solver mode.",
                "value_list": ["solution", "meshing"],
            }
        }
        M = _build_elicit_model(raw)
        assert M is not None
        # Type is plain str (not Literal) so elicitation schema validation passes
        assert M.model_fields["mode"].annotation is str
        # Choices are embedded in the description
        assert "solution" in M.model_fields["mode"].description
        assert "meshing" in M.model_fields["mode"].description

    def test_none_default_becomes_empty_str(self):
        """Params with None default become plain str fields with empty-string default.

        Optional/anyOf types are rejected by MCP elicitation schema validation, so
        null-defaulted params use str with default="" instead.
        """
        raw = {"additional_args": {"default": None, "type": "string"}}
        M = _build_elicit_model(raw)
        assert M is not None
        m = M()
        assert m.additional_args == ""
        assert M.model_fields["additional_args"].annotation is str
        _assert_elicitation_schema_is_non_nullable(M)

    def test_marshmallow_missing_default_becomes_empty_str(self):
        """Params whose default is marshmallow.missing become str fields with empty-string default."""
        from marshmallow import missing

        class Param:
            def __init__(self, default):
                self.default = default

        raw = {"mode": Param("solution"), "unset": Param(missing)}
        M = _build_elicit_model(raw)
        assert M is not None
        assert "mode" in M.model_fields
        assert "unset" in M.model_fields
        assert M().unset == ""
        assert M.model_fields["unset"].annotation is str
        _assert_elicitation_schema_is_non_nullable(M)

    def test_empty_raw_returns_none(self):
        """Empty or missing raw returns None."""
        assert _build_elicit_model(None) is None
        assert _build_elicit_model({}) is None

    def test_model_json_serializable(self):
        """Default-filled model instance must be JSON-serialisable."""
        raw = {
            "mode": {"default": "solution", "type": "string"},
            "dp": {"default": True, "type": "bool"},
            "cores": {"default": 4, "type": "int"},
        }
        M = _build_elicit_model(raw)
        assert M is not None
        json.dumps(M().model_dump())  # must not raise


def test_format_parameter_dict_removes_empty_values():
    """Dict parameter metadata excludes values that cannot be used by callers."""
    result = _fmt_param({"default": "solve", "description": None, "type": ""})

    assert result == {"default": "solve"}


def test_format_parameter_group_accepts_dicts():
    """Dict parameter groups preserve each parameter's usable metadata."""
    result = _fmt_param_group({"num_cores": {"default": 4, "type": "int"}})

    assert result == {"num_cores": {"default": 4, "type": "int"}}


def test_parameter_attribute_ignores_marshmallow_missing():
    """Missing metadata is normalized to None before model generation."""
    from marshmallow import missing

    class Param:
        description = "Solver mode"
        type = missing

    assert _get_param_attr(Param(), "type") is None
    assert _get_param_attr(Param(), "description") == "Solver mode"


def test_format_task_definition_template_returns_minimal_metadata():
    """Templates without optional fields return only their core metadata."""
    template = MagicMock()
    template.id = "template-1"
    template.name = "Fluent"
    template.version = "2025 R1"
    template.software_requirements = []
    template.description = None
    template.use_execution_script = False
    template.input_files = []
    template.resource_requirements = None
    template.execution_context = None
    template.environment = None

    result = _fmt_task_definition_template(template)

    assert result == {
        "id": "template-1",
        "name": "Fluent",
        "version": "2025 R1",
        "use_execution_script": False,
    }


def test_format_task_definition_template_includes_software_and_input_files():
    """Optional software and input-file metadata is preserved when supplied."""
    software = SimpleNamespace(name="Fluent", versions=["2025 R1"])
    input_file = SimpleNamespace(
        name="case.cas",
        evaluation_path="input/case.cas",
        type="application/octet-stream",
        description="Fluent case file",
        required=True,
    )
    template = SimpleNamespace(
        id="template-1",
        name="Fluent",
        version="2025 R1",
        software_requirements=[software],
        description="Run Fluent",
        use_execution_script=True,
        input_files=[input_file],
        resource_requirements=None,
        execution_context=None,
        environment=None,
    )

    result = _fmt_task_definition_template(template)

    assert result["software_requirements"] == [{"name": "Fluent", "versions": ["2025 R1"]}]
    assert result["input_files"] == [
        {
            "name": "case.cas",
            "evaluation_path": "input/case.cas",
            "type": "application/octet-stream",
            "description": "Fluent case file",
            "required": True,
        }
    ]


def test_format_task_definition_template_includes_schema_parameter_groups():
    """Schema objects are formatted into resource and execution parameter groups."""
    resource_param = SimpleNamespace(default=4, description=None, type="int", value_list=None)
    execution_param = SimpleNamespace(
        default="solve", description="Solver mode", type="string", value_list=["solve", "mesh"]
    )
    template = SimpleNamespace(
        id="template-1",
        name="Fluent",
        version="2025 R1",
        software_requirements=[],
        description=None,
        use_execution_script=False,
        input_files=[],
        resource_requirements=SimpleNamespace(num_cores=resource_param),
        execution_context=SimpleNamespace(mode=execution_param),
        environment=None,
    )

    result = _fmt_task_definition_template(template)

    assert result["resource_requirements_params"] == {"num_cores": {"default": 4, "type": "int"}}
    assert result["execution_context_params"]["mode"]["choices"] == ["solve", "mesh"]


def test_create_and_update_task_definition_templates(mock_jms_cls, mock_ctx):
    template = SimpleNamespace(
        id="template-1",
        name="Fluent",
        version="2025 R1",
        software_requirements=[],
        description=None,
        use_execution_script=False,
        input_files=[],
        resource_requirements=None,
        execution_context=None,
        environment=None,
    )
    api = mock_jms_cls.return_value
    api.create_task_definition_templates.return_value = [template]
    api.update_task_definition_templates.return_value = [template]
    payload = {"name": "Fluent", "version": "2025 R1"}

    created = json.loads(template_tools.create_task_definition_templates(mock_ctx, [payload]))
    updated = json.loads(template_tools.update_task_definition_templates(mock_ctx, [payload]))

    assert created[0]["id"] == updated[0]["id"] == "template-1"
    assert api.create_task_definition_templates.call_args.args[0][0].name == "Fluent"
    assert api.update_task_definition_templates.call_args.args[0][0].name == "Fluent"


def test_delete_and_copy_task_definition_templates(mock_jms_cls, mock_ctx):
    api = mock_jms_cls.return_value
    api.get_task_definition_templates.return_value = [SimpleNamespace(id="template-1")]
    api.copy_task_definition_templates.return_value = ["copy-1"]

    deleted = template_tools.delete_task_definition_templates(mock_ctx, ["template-1"])
    copied = json.loads(
        template_tools.copy_task_definition_templates(mock_ctx, ["template-1"], wait=False)
    )

    assert deleted == "Deleted 1 template(s): template-1"
    assert copied == {"copied_template_ids": ["copy-1"]}
    api.delete_task_definition_templates.assert_called_once()
    api.copy_task_definition_templates.assert_called_once_with(
        api.get_task_definition_templates.return_value, wait=False
    )


class TestBuildFilesModel:
    """Tests for _build_files_model."""

    def test_creates_str_fields_for_each_file(self):
        """Each required file produces a str field defaulting to empty string."""
        f1 = MagicMock()
        f1.name = "input"
        f1.evaluation_path = "sim.cas"
        M = _build_files_model([f1])
        assert M is not None
        m = M()
        assert m.input == ""

    def test_empty_list_returns_none(self):
        """Verify that an empty file list returns None."""
        assert _build_files_model([]) is None


class TestApplyTaskDefinitionTemplateElicitation:
    """Verify the elicitation flow in apply_task_definition_template."""

    async def test_cancel_aborts_project_creation(self, mock_jms_cls, mock_ctx):
        """Cancelling the num_cores elicitation aborts without creating a project."""
        from ansys.hps.mcp.tools.task_definition_templates import apply_task_definition_template

        fake_template = MagicMock()
        fake_template.name = "Ansys Fluent"
        fake_template.software_requirements = []
        fake_template.input_files = []
        fake_template.output_files = []
        fake_template.execution_context = {}
        fake_template.environment = {}

        mock_jms_cls.return_value.get_task_definition_templates.return_value = [fake_template]

        # Simulate user cancelling the num_cores elicitation
        mock_ctx.elicit = AsyncMock(return_value=MagicMock(action="cancel"))

        result = await apply_task_definition_template(mock_ctx, "tmpl-1", "My Project")

        assert "cancelled" in result.lower()
        mock_jms_cls.return_value.create_project.assert_not_called()

    async def test_accept_uses_elicited_num_cores(self, mock_jms_cls, mock_ctx):
        """Accepting the num_cores elicitation uses the returned value for the task definition."""
        from ansys.hps.mcp.tools.task_definition_templates import apply_task_definition_template

        class FakeParam:
            def __init__(self, default):
                self.default = default

        fake_template = MagicMock()
        fake_template.name = "Ansys Fluent"
        fake_template.software_requirements = []
        fake_template.input_files = []
        fake_template.output_files = []
        fake_template.execution_context = {"mode": FakeParam("solution")}
        fake_template.environment = {}

        mock_jms_cls.return_value.get_task_definition_templates.return_value = [fake_template]

        # First elicitation is num_cores; no input files so no second elicitation.
        num_cores_data = MagicMock()
        num_cores_data.num_cores = 8
        num_cores_data.model_dump.return_value = {"num_cores": 8}
        mock_ctx.elicit = AsyncMock(return_value=MagicMock(action="accept", data=num_cores_data))

        mock_project = MagicMock()
        mock_project.id = "proj-1"
        mock_project.name = "My Project"
        mock_jms_cls.return_value.create_project.return_value = mock_project

        mock_task_def = MagicMock()
        mock_task_def.id = "td-1"
        mock_task_def.name = "Ansys Fluent"

        mock_job_def = MagicMock()
        mock_job_def.id = "jd-1"
        mock_job_def.name = "My Project - JobDef"

        mock_project_api = MagicMock()
        mock_project_api.create_files.return_value = []
        mock_project_api.create_task_definitions.return_value = [mock_task_def]
        mock_project_api.create_job_definitions.return_value = [mock_job_def]

        original_project_api = template_tools.ProjectApi
        template_tools.ProjectApi = MagicMock(return_value=mock_project_api)
        try:
            result = await apply_task_definition_template(mock_ctx, "tmpl-1", "My Project")
        finally:
            template_tools.ProjectApi = original_project_api

        assert "Project created" in result
        td_call = mock_project_api.create_task_definitions.call_args[0][0][0]
        assert td_call.resource_requirements.num_cores == 8
        # Execution context uses template defaults (not elicited)
        assert td_call.execution_context == {"mode": "solution"}

    async def test_provided_input_files_skip_elicitation(self, mock_jms_cls, mock_ctx):
        """Input files provided via the tool param are not prompted for interactively."""
        from ansys.hps.mcp.tools.task_definition_templates import apply_task_definition_template

        fake_file = MagicMock()
        fake_file.name = "input.dat"
        fake_file.required = True
        fake_file.evaluation_path = "input.dat"
        fake_file.type = "text/plain"

        fake_template = MagicMock()
        fake_template.name = "Ansys Fluent"
        fake_template.software_requirements = []
        fake_template.input_files = [fake_file]
        fake_template.output_files = []
        fake_template.execution_context = {}
        fake_template.environment = {}

        mock_jms_cls.return_value.get_task_definition_templates.return_value = [fake_template]

        # Only one elicitation: num_cores (input_files already provided)
        num_cores_data = MagicMock()
        num_cores_data.num_cores = 4
        mock_ctx.elicit = AsyncMock(return_value=MagicMock(action="accept", data=num_cores_data))

        mock_project = MagicMock()
        mock_project.id = "proj-1"
        mock_project.name = "My Project"
        mock_jms_cls.return_value.create_project.return_value = mock_project

        mock_task_def = MagicMock()
        mock_task_def.id = "td-1"
        mock_task_def.name = "Ansys Fluent"
        mock_job_def = MagicMock()
        mock_job_def.id = "jd-1"
        mock_job_def.name = "My Project - JobDef"
        mock_project_api = MagicMock()
        mock_project_api.create_files.return_value = []
        mock_project_api.create_task_definitions.return_value = [mock_task_def]
        mock_project_api.create_job_definitions.return_value = [mock_job_def]

        original_project_api = template_tools.ProjectApi
        template_tools.ProjectApi = MagicMock(return_value=mock_project_api)
        try:
            result = await apply_task_definition_template(
                mock_ctx,
                "tmpl-1",
                "My Project",
                input_files={"input.dat": "/home/user/input.dat"},
            )
        finally:
            template_tools.ProjectApi = original_project_api

        assert "Project created" in result
        # elicit was called exactly once (num_cores only)
        assert mock_ctx.elicit.call_count == 1
