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

"""Object type registry for generic CRUD tools.

Maps ``object_type`` string names to PyHPS model classes and available
CRUD operations, enabling a single set of tools to manage all
project-scoped resource types.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import inspect
from typing import Any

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

# ParameterDefinition base is needed for get/delete (polymorphic)
from ansys.hps.client.jms.resource.parameter_definition import ParameterDefinition


@dataclass
class ObjectTypeInfo:
    """Metadata for a single object type."""

    model_class: type
    ops: set[str] = field(default_factory=lambda: {"get", "create", "update", "delete"})
    subtypes: dict[str, type] | None = None


_PARAM_DEF_SUBTYPES: dict[str, type] = {
    "float": FloatParameterDefinition,
    "int": IntParameterDefinition,
    "bool": BoolParameterDefinition,
    "string": StringParameterDefinition,
}

OBJECT_TYPE_REGISTRY: dict[str, ObjectTypeInfo] = {
    "jobs": ObjectTypeInfo(model_class=Job),
    "job_definitions": ObjectTypeInfo(model_class=JobDefinition),
    "task_definitions": ObjectTypeInfo(model_class=TaskDefinition),
    "files": ObjectTypeInfo(model_class=File),
    "tasks": ObjectTypeInfo(model_class=Task, ops={"get", "update"}),
    "algorithms": ObjectTypeInfo(model_class=Algorithm),
    "parameter_definitions": ObjectTypeInfo(
        model_class=ParameterDefinition,
        subtypes=_PARAM_DEF_SUBTYPES,
    ),
    "parameter_mappings": ObjectTypeInfo(model_class=ParameterMapping),
    "job_selections": ObjectTypeInfo(model_class=JobSelection),
}


def get_type_info(object_type: str) -> ObjectTypeInfo:
    """Look up an object type, raising ``ValueError`` for unknown types."""
    info = OBJECT_TYPE_REGISTRY.get(object_type)
    if info is None:
        valid = ", ".join(sorted(OBJECT_TYPE_REGISTRY))
        raise ValueError(f"Unknown object_type '{object_type}'. Valid types: {valid}")
    return info


def describe_fields(object_type: str) -> dict[str, Any]:
    """Return schema field metadata for *object_type*.

    Returns a dict with ``object_type``, ``fields`` (list of field
    descriptors), ``available_ops``, and optionally ``subtypes``.
    """
    info = get_type_info(object_type)

    result: dict[str, Any] = {
        "object_type": object_type,
        "available_ops": sorted(info.ops),
    }

    if info.subtypes:
        result["subtypes"] = {}
        for subtype_key, subtype_cls in info.subtypes.items():
            result["subtypes"][subtype_key] = _extract_fields(subtype_cls)
    else:
        result["fields"] = _extract_fields(info.model_class)

    return result


def _extract_fields(cls: type) -> list[dict[str, str]]:
    """Extract field info from a model class's ``__init__`` signature."""
    sig = inspect.signature(cls.__init__)
    fields = []
    for name, param in sig.parameters.items():
        if name in ("self", "kwargs"):
            continue
        annotation = param.annotation
        type_str = (
            annotation.__name__
            if isinstance(annotation, type)
            else str(annotation)
            if annotation != inspect.Parameter.empty
            else "Any"
        )
        fields.append({"name": name, "type": type_str})
    return fields


def resolve_model_class(info: ObjectTypeInfo, data: dict) -> type:
    """Determine the correct model class for a data dict.

    For types with subtypes (e.g. ``parameter_definitions``), looks at
    the ``type`` key to pick the right subclass.
    """
    if info.subtypes:
        type_key = data.get("type")
        if type_key is None:
            valid = ", ".join(sorted(info.subtypes))
            raise ValueError(
                f"'type' field is required for parameter_definitions. "
                f"Valid values: {valid}"
            )
        cls = info.subtypes.get(type_key)
        if cls is None:
            valid = ", ".join(sorted(info.subtypes))
            raise ValueError(
                f"Unknown parameter type '{type_key}'. Valid values: {valid}"
            )
        return cls
    return info.model_class
