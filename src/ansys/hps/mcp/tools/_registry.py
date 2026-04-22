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

Auto-discovers project-scoped resource types from the PyHPS client's
``Object`` base class and cross-references with ``ProjectApi`` to
determine available CRUD operations.  This means new resource types
added to the PyHPS client are picked up automatically.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import inspect
from typing import Any

import ansys.hps.client.jms as _jms
from ansys.hps.client.jms import ProjectApi

# Resource types managed outside the generic tools — skip them.
_EXCLUDED_REST_NAMES = frozenset({
    "projects",                  # dedicated tools in projects.py
    "task_definition_templates", # dedicated tools in task_definition_templates.py
    "operations",                # JmsApi-only, not project-scoped
})


@dataclass
class ObjectTypeInfo:
    """Metadata for a single object type."""

    model_class: type
    ops: set[str] = field(default_factory=set)
    subtypes: dict[str, type] | None = None


def _all_subclasses(cls: type) -> set[type]:
    """Recursively collect all subclasses of *cls*."""
    result = set()
    for sub in cls.__subclasses__():
        result.add(sub)
        result.update(_all_subclasses(sub))
    return result


def _build_registry() -> dict[str, ObjectTypeInfo]:
    """Auto-discover Object subclasses and build the registry.

    Walks all subclasses of the PyHPS ``Object`` base, filters to those
    with a ``Meta.rest_name`` and at least one CRUD method on
    ``ProjectApi``, and detects polymorphic subtypes (e.g.
    parameter definitions) automatically.
    """
    # Get the Object base from any concrete model's MRO
    Object = _jms.Job.__mro__[1]  # ansys.hps.client.common.base_resource.Object

    # Collect all concrete subclasses grouped by rest_name
    rest_name_to_classes: dict[str, list[type]] = {}
    for cls in _all_subclasses(Object):
        meta = getattr(cls, "Meta", None)
        rest_name = getattr(meta, "rest_name", None) if meta else None
        if rest_name and rest_name not in _EXCLUDED_REST_NAMES:
            rest_name_to_classes.setdefault(rest_name, []).append(cls)

    registry: dict[str, ObjectTypeInfo] = {}

    for rest_name, classes in sorted(rest_name_to_classes.items()):
        # Determine available CRUD ops from ProjectApi
        ops = set()
        for op in ("get", "create", "update", "delete"):
            if hasattr(ProjectApi, f"{op}_{rest_name}"):
                ops.add(op)

        if not ops:
            continue

        # Detect polymorphic subtypes: if multiple classes share a
        # rest_name, the one that is a parent of the others is the base
        # and the rest are subtypes discriminated by their schema's
        # ``type`` field.
        subtypes: dict[str, type] | None = None
        if len(classes) > 1:
            # Find the base class (the one that is an ancestor of others)
            base = None
            children = []
            for cls in classes:
                if any(issubclass(other, cls) and other is not cls for other in classes):
                    base = cls
                else:
                    children.append(cls)

            if base and children:
                subtypes = {}
                for child in children:
                    schema = child.Meta.schema()
                    type_key = schema.dump(child()).get("type")
                    if type_key:
                        subtypes[type_key] = child
                model_class = base
            else:
                # No clear hierarchy — use the first class
                model_class = classes[0]
        else:
            model_class = classes[0]

        registry[rest_name] = ObjectTypeInfo(
            model_class=model_class,
            ops=ops,
            subtypes=subtypes or None,
        )

    return registry


OBJECT_TYPE_REGISTRY: dict[str, ObjectTypeInfo] = _build_registry()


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
                f"'type' field is required for this object type. "
                f"Valid values: {valid}"
            )
        cls = info.subtypes.get(type_key)
        if cls is None:
            valid = ", ".join(sorted(info.subtypes))
            raise ValueError(
                f"Unknown subtype '{type_key}'. Valid values: {valid}"
            )
        return cls
    return info.model_class
