# Copyright (C) 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: Apache-2.0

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

"""Tests for the object type registry and generic CRUD tool helpers."""

from unittest.mock import MagicMock

from ansys.hps.client.jms import (
    Algorithm,
    BoolParameterDefinition,
    File,
    FloatParameterDefinition,
    IntParameterDefinition,
    Job,
    JobDefinition,
    JobSelection,
    ParameterMapping,
    StringParameterDefinition,
    Task,
    TaskDefinition,
)
import pytest

from ansys.hps.mcp.tools._registry import (
    OBJECT_TYPE_REGISTRY,
    describe_fields,
    get_type_info,
    resolve_model_class,
)
import ansys.hps.mcp.tools.objects as objects_tools
from ansys.hps.mcp.tools.objects import create_objects, delete_objects, get_objects, update_objects


@pytest.fixture()
def mock_ctx():
    """Create a mock MCP context with a fake HPS client."""
    ctx = MagicMock()
    ctx.fastmcp._lifespan_result.client = MagicMock()
    return ctx


class TestObjectTypeRegistry:
    """Tests for the OBJECT_TYPE_REGISTRY and get_type_info."""

    def test_all_expected_types_registered(self):
        """Core object types should be in the registry."""
        expected_subset = {
            "jobs",
            "job_definitions",
            "task_definitions",
            "files",
            "tasks",
            "algorithms",
            "parameter_definitions",
            "parameter_mappings",
            "job_selections",
        }
        assert expected_subset.issubset(set(OBJECT_TYPE_REGISTRY.keys()))

    def test_excluded_types_not_registered(self):
        """Projects, templates, and operations should NOT be in the registry."""
        assert "projects" not in OBJECT_TYPE_REGISTRY
        assert "task_definition_templates" not in OBJECT_TYPE_REGISTRY
        assert "operations" not in OBJECT_TYPE_REGISTRY

    def test_get_type_info_valid(self):
        """get_type_info returns correct info for a known type."""
        info = get_type_info("jobs")
        assert info.model_class is Job
        assert "get" in info.ops
        assert "create" in info.ops

    def test_get_type_info_invalid(self):
        """get_type_info raises ValueError for unknown types."""
        with pytest.raises(ValueError, match="Unknown object_type 'widgets'"):
            get_type_info("widgets")

    def test_tasks_limited_ops(self):
        """Tasks should only support get and update."""
        info = get_type_info("tasks")
        assert info.ops == {"get", "update"}
        assert info.model_class is Task

    def test_model_classes_match(self):
        """Verify each registry entry maps to the correct model class."""
        expected_classes = {
            "jobs": Job,
            "job_definitions": JobDefinition,
            "task_definitions": TaskDefinition,
            "files": File,
            "tasks": Task,
            "algorithms": Algorithm,
            "parameter_mappings": ParameterMapping,
            "job_selections": JobSelection,
        }
        for type_name, expected_cls in expected_classes.items():
            info = get_type_info(type_name)
            assert info.model_class is expected_cls, (
                f"{type_name} should map to {expected_cls.__name__}"
            )

    def test_auto_discovered_types_have_ops(self):
        """Every auto-discovered type should have at least one CRUD op."""
        for type_name, info in OBJECT_TYPE_REGISTRY.items():
            assert len(info.ops) > 0, f"{type_name} has no CRUD ops"

    def test_auto_discovered_license_contexts(self):
        """license_contexts should be auto-discovered from the client."""
        assert "license_contexts" in OBJECT_TYPE_REGISTRY

    def test_auto_discovered_task_commands(self):
        """task_commands should be auto-discovered from the client."""
        assert "task_commands" in OBJECT_TYPE_REGISTRY
        info = get_type_info("parameter_definitions")
        assert info.subtypes is not None
        assert set(info.subtypes.keys()) == {"float", "int", "bool", "string"}


class TestResolveModelClass:
    """Tests for resolve_model_class."""

    def test_simple_type(self):
        """For types without subtypes, returns the model class directly."""
        info = get_type_info("jobs")
        assert resolve_model_class(info, {"name": "test"}) is Job

    def test_parameter_definition_float(self):
        """Float parameter definition subtype resolution."""
        info = get_type_info("parameter_definitions")
        assert resolve_model_class(info, {"type": "float"}) is FloatParameterDefinition

    def test_parameter_definition_int(self):
        """Int parameter definition subtype resolution."""
        info = get_type_info("parameter_definitions")
        assert resolve_model_class(info, {"type": "int"}) is IntParameterDefinition

    def test_parameter_definition_bool(self):
        """Bool parameter definition subtype resolution."""
        info = get_type_info("parameter_definitions")
        assert resolve_model_class(info, {"type": "bool"}) is BoolParameterDefinition

    def test_parameter_definition_string(self):
        """String parameter definition subtype resolution."""
        info = get_type_info("parameter_definitions")
        assert resolve_model_class(info, {"type": "string"}) is StringParameterDefinition

    def test_parameter_definition_missing_type(self):
        """Missing type field for parameter_definitions raises ValueError."""
        info = get_type_info("parameter_definitions")
        with pytest.raises(ValueError, match="'type' field is required"):
            resolve_model_class(info, {"name": "test"})

    def test_parameter_definition_invalid_type(self):
        """Invalid type field for parameter_definitions raises ValueError."""
        info = get_type_info("parameter_definitions")
        with pytest.raises(ValueError, match="Unknown subtype 'complex'"):
            resolve_model_class(info, {"type": "complex"})


class TestDescribeFields:
    """Tests for describe_fields."""

    def test_describe_jobs(self):
        """Describe jobs returns fields and ops."""
        result = describe_fields("jobs")
        assert result["object_type"] == "jobs"
        assert "get" in result["available_ops"]
        assert "create" in result["available_ops"]
        assert "fields" in result
        field_names = [f["name"] for f in result["fields"]]
        assert "name" in field_names
        assert "eval_status" in field_names

    def test_describe_tasks_ops(self):
        """Describe tasks shows only get and update ops."""
        result = describe_fields("tasks")
        assert result["available_ops"] == ["get", "update"]

    def test_describe_parameter_definitions_has_subtypes(self):
        """Describe parameter_definitions returns subtypes instead of fields."""
        result = describe_fields("parameter_definitions")
        assert "subtypes" in result
        assert "fields" not in result
        assert "float" in result["subtypes"]
        float_fields = result["subtypes"]["float"]
        field_names = [f["name"] for f in float_fields]
        assert "name" in field_names
        assert "default" in field_names

    def test_describe_unknown_type(self):
        """Describe unknown type raises ValueError."""
        with pytest.raises(ValueError, match="Unknown object_type"):
            describe_fields("nonexistent")


class TestDictsToModels:
    """Tests for the _dicts_to_models helper."""

    def test_simple_model_instantiation(self):
        """Dicts are converted to model instances."""
        from ansys.hps.mcp.tools.objects import _dicts_to_models

        info = get_type_info("jobs")
        result = _dicts_to_models(info, [{"name": "Job.0", "eval_status": "pending"}])
        assert len(result) == 1
        assert isinstance(result[0], Job)
        assert result[0].name == "Job.0"
        assert result[0].eval_status == "pending"

    def test_parameter_definition_subtype_routing(self):
        """Parameter definitions are routed to correct subtypes."""
        from ansys.hps.mcp.tools.objects import _dicts_to_models

        info = get_type_info("parameter_definitions")
        result = _dicts_to_models(
            info,
            [
                {"type": "float", "name": "param_a", "mode": "input", "default": 1.5},
                {"type": "int", "name": "param_b", "mode": "output"},
            ],
        )
        assert len(result) == 2
        assert isinstance(result[0], FloatParameterDefinition)
        assert result[0].name == "param_a"
        assert result[0].default == 1.5
        assert isinstance(result[1], IntParameterDefinition)
        assert result[1].name == "param_b"


def test_get_objects_forwards_query_options(mock_ctx):
    """Fields, pagination, and custom filters are forwarded to HPS."""
    mock_project_api_cls = MagicMock()
    mock_fmt = MagicMock(return_value="formatted")
    mock_project_api_cls.return_value.get_jobs.return_value = [MagicMock()]

    original_project_api = objects_tools.ProjectApi
    original_fmt_list = objects_tools.fmt_list
    objects_tools.ProjectApi = mock_project_api_cls
    objects_tools.fmt_list = mock_fmt
    try:
        result = get_objects(
            mock_ctx,
            "project-1",
            "jobs",
            fields="id, name",
            limit=10,
            offset=5,
            query_params={"eval_status": "running"},
        )
    finally:
        objects_tools.ProjectApi = original_project_api
        objects_tools.fmt_list = original_fmt_list

    assert result == "formatted"
    mock_project_api_cls.return_value.get_jobs.assert_called_once_with(
        eval_status="running", fields=["id", "name"], limit=10, offset=5
    )
    mock_fmt.assert_called_once()


def test_create_objects_reports_api_failures(mock_ctx):
    """HPS creation failures are returned without raising from the tool."""
    mock_project_api_cls = MagicMock()
    mock_project_api_cls.return_value.create_jobs.side_effect = RuntimeError("HPS unavailable")

    original_project_api = objects_tools.ProjectApi
    objects_tools.ProjectApi = mock_project_api_cls
    try:
        result = create_objects(
            mock_ctx,
            "project-1",
            "jobs",
            [{"name": "job-1", "eval_status": "pending"}],
        )
    finally:
        objects_tools.ProjectApi = original_project_api

    assert result == "Error: HPS unavailable"


def test_create_objects_creates_and_formats_models(mock_ctx):
    """Create requests send HPS models and format the returned objects."""
    mock_project_api_cls = MagicMock()
    mock_fmt_list = MagicMock(return_value="created")
    mock_project_api_cls.return_value.create_jobs.return_value = [MagicMock()]

    original_project_api = objects_tools.ProjectApi
    original_fmt_list = objects_tools.fmt_list
    objects_tools.ProjectApi = mock_project_api_cls
    objects_tools.fmt_list = mock_fmt_list
    try:
        result = create_objects(
            mock_ctx,
            "project-1",
            "jobs",
            [{"name": "job-1", "eval_status": "pending"}],
        )
    finally:
        objects_tools.ProjectApi = original_project_api
        objects_tools.fmt_list = original_fmt_list

    assert result == "created"
    created = mock_project_api_cls.return_value.create_jobs.call_args.args[0]
    assert created[0].name == "job-1"


def test_update_objects_updates_and_formats_models(mock_ctx):
    """Update requests require IDs and send the corresponding HPS models."""
    mock_project_api_cls = MagicMock()
    mock_fmt_list = MagicMock(return_value="updated")
    mock_project_api_cls.return_value.update_jobs.return_value = [MagicMock()]

    original_project_api = objects_tools.ProjectApi
    original_fmt_list = objects_tools.fmt_list
    objects_tools.ProjectApi = mock_project_api_cls
    objects_tools.fmt_list = mock_fmt_list
    try:
        result = update_objects(
            mock_ctx,
            "project-1",
            "jobs",
            [{"id": "job-1", "name": "renamed", "eval_status": "pending"}],
        )
    finally:
        objects_tools.ProjectApi = original_project_api
        objects_tools.fmt_list = original_fmt_list

    assert result == "updated"
    updated = mock_project_api_cls.return_value.update_jobs.call_args.args[0]
    assert updated[0].id == "job-1"


def test_object_tools_reject_unsupported_operations(mock_ctx):
    """Object types expose only their registered operations."""
    assert "'create' operation is not available" in create_objects(
        mock_ctx, "project-1", "tasks", [{}]
    )
    assert "'delete' operation is not available" in delete_objects(
        mock_ctx, "project-1", "tasks", ["task-1"]
    )


def test_object_tools_require_an_hps_connection():
    """Object operations report a disconnected HPS client before issuing requests."""
    ctx = MagicMock()
    ctx.fastmcp._lifespan_result.client = None

    assert "HPS client not connected" in get_objects(ctx, "project-1", "jobs")
    assert "HPS client not connected" in create_objects(ctx, "project-1", "jobs", [])
    assert "HPS client not connected" in update_objects(ctx, "project-1", "jobs", [])
    assert "HPS client not connected" in delete_objects(ctx, "project-1", "jobs", [])


def test_update_objects_validates_payload_before_calling_hps(mock_ctx):
    """Updates reject empty payloads and objects without IDs."""
    assert update_objects(mock_ctx, "project-1", "jobs", []) == "No objects provided."
    assert (
        update_objects(mock_ctx, "project-1", "jobs", [{"name": "job-1"}])
        == "Each object must include an 'id' field for updates."
    )


def test_object_tools_validate_create_payload_and_object_type(mock_ctx):
    """Create and query requests return validation errors before calling HPS."""
    assert create_objects(mock_ctx, "project-1", "jobs", []) == "No objects provided."
    assert "Unknown object_type 'unknown'" in get_objects(mock_ctx, "project-1", "unknown")


def test_delete_objects_builds_id_only_models(mock_ctx):
    """Deletion uses HPS models containing the requested IDs."""
    mock_project_api_cls = MagicMock()
    original_project_api = objects_tools.ProjectApi
    objects_tools.ProjectApi = mock_project_api_cls
    try:
        result = delete_objects(mock_ctx, "project-1", "jobs", ["job-1"])
    finally:
        objects_tools.ProjectApi = original_project_api

    assert result == "Deleted 1 jobs: job-1"
    deleted = mock_project_api_cls.return_value.delete_jobs.call_args.args[0]
    assert deleted[0].id == "job-1"


def test_delete_objects_reports_api_failures(mock_ctx):
    """HPS deletion failures are returned without raising from the tool."""
    mock_project_api_cls = MagicMock()
    mock_project_api_cls.return_value.delete_jobs.side_effect = RuntimeError("HPS unavailable")

    original_project_api = objects_tools.ProjectApi
    objects_tools.ProjectApi = mock_project_api_cls
    try:
        result = delete_objects(mock_ctx, "project-1", "jobs", ["job-1"])
    finally:
        objects_tools.ProjectApi = original_project_api

    assert result == "Error: HPS unavailable"
