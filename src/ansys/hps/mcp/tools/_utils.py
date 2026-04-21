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

"""Shared helpers for PyHPS MCP tools."""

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


def get_client(ctx: Context):
    """Return the HPS client from context, or raise RuntimeError if not connected."""
    client = ctx.fastmcp._lifespan_result.client
    if client is None:
        raise RuntimeError(
            "HPS client is not connected. "
            "Check that HPS_URL, HPS_USERNAME, and HPS_PASSWORD are configured."
        )
    return client


def fmt(obj) -> str:
    """Serialise a pyhps resource object to a compact JSON string."""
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
    """Serialise a list of pyhps resource objects to a JSON array string."""
    return json.dumps([json.loads(fmt(o)) for o in objects], indent=2, default=str)
