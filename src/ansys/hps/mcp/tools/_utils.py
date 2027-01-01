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

"""Shared helpers for PyHPS-MCP tools."""

import json

from fastmcp.server import Context

EVAL_STATUS_VALUES = (
    "inactive",
    "pending",
    "prolog",
    "running",
    "evaluated",
    "failed",
    "aborted",
    "timeout",
)


CLIENT_NOT_CONNECTED = "HPS client not connected. Check configuration and credentials."


def get_client(ctx: Context):
    """Return the HPS client from context, or ``None`` if not connected."""
    return ctx.fastmcp._lifespan_result.client  # type: ignore[union-attr]


def fmt(obj) -> str:
    """Serialize a PyHPS resource object to a compact JSON string."""
    if hasattr(obj, "__dict__"):
        d = {
            k: v
            for k, v in obj.__dict__.items()
            if not k.startswith("_")
            and k != "obj_type"
            and v is not None
            and str(v) != "<marshmallow.missing>"
        }
        return json.dumps(d, default=str)
    return str(obj)


def fmt_list(objects) -> str:
    """Serialise a list of PyHPS-MCP resource objects to a JSON array string."""
    return json.dumps([json.loads(fmt(o)) for o in objects], indent=2, default=str)
