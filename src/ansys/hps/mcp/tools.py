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

"""MCP tools for PyHPS MCP server.

Each function decorated with ``@app.tool()`` is exposed as an MCP tool.
The ``ctx`` parameter provides access to the application context (and thus
to the live HPS client and command history).

How to add a tool
-----------------
1. Define a Python function with type-annotated parameters.
2. Add a NumPy-style docstring — the summary line becomes the tool description
   visible to the AI assistant.
3. Decorate it with ``@app.tool()``.
4. Access the HPS client via::

       app_context = ctx.fastmcp._lifespan_result
       client = app_context.client

Notes
-----
Import this module in ``__main__.py`` (already done) to register all tools
with the server before it starts.
"""

from fastmcp.server import Context

from ansys.common.mcp.logging_config import get_logger

from ansys.hps.mcp import app

logger = get_logger(__name__)


@app.tool()
def get_product_status(ctx: Context) -> str:
    """Return the current status of the HPS connection.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).

    Returns
    -------
    str
        Status message describing whether the HPS client is connected.
    """
    app_context = ctx.fastmcp._lifespan_result

    if app_context.client is None:
        return (
            "HPS client is not connected. "
            "Check that HPS_URL, HPS_USERNAME, and HPS_PASSWORD are configured."
        )

    return (
        f"HPS client is connected to {app_context.client.url} "
        f"as user '{app_context.client.username}'."
    )
