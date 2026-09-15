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

"""Execute arbitrary Python code with access to the HPS client."""

from ansys.common.mcp.logging_config import get_logger
from ansys.common.mcp.tools import execute_python_code as _common_execute
from fastmcp.server import Context

from ansys.hps.mcp import app

logger = get_logger(__name__)


@app.tool(tags={"core", "execute"})
async def execute_python_code(ctx: Context, code: str) -> str:
    """Execute a Python script with the HPS client available as ``client``.

    This is a **fallback tool** — prefer dedicated tools when they can fulfil
    the request. Use this only for operations not covered by other tools,
    such as creating job definitions, task definitions, uploading files,
    or submitting jobs.

    The ``client`` variable is pre-injected and already authenticated.
    All ``ansys.hps.client`` imports are available. Use
    ``list_docs`` / ``get_doc`` first to learn the API.

    """
    logger.info("Executing user code (%d chars)", len(code))

    result = await _common_execute(ctx, code)

    # Trim very long output to avoid blowing up the context window.
    max_len = 50_000
    if len(result) > max_len:
        result = result[:max_len] + f"\n\n... (truncated, {len(result)} total chars)"

    return result
