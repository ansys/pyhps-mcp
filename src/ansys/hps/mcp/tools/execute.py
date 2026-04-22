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

"""Execute arbitrary Python code with access to the HPS client."""

import asyncio
from contextlib import redirect_stderr, redirect_stdout
from functools import partial
import io
import sys
import traceback

from ansys.common.mcp.logging_config import get_logger
from fastmcp.server import Context

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import get_client

logger = get_logger(__name__)


def _run_code(code: str, client) -> str:
    """Execute *code* in an isolated namespace with ``client`` pre-injected.

    Captures stdout/stderr and returns the combined output.
    On error, returns a simplified error message with a fix suggestion.
    """
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()

    namespace = {"client": client, "__builtins__": __builtins__}

    with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
        try:
            exec(code, namespace)  # noqa: S102
        except Exception as exc:
            tb = traceback.format_exc()
            # Extract the actual error (last line)
            error_line = tb.strip().rsplit("\n", 1)[-1]
            stderr_buf.write(f"ERROR: {error_line}\n")
            # Extract line number from the user's code
            for line in reversed(tb.strip().split("\n")):
                if 'File "<string>"' in line:
                    stderr_buf.write(f"  {line.strip()}\n")
                    break
            stderr_buf.write(
                "\nHint: Check get_doc('Quickstart') for correct API usage. "
                "For templates, use apply_task_definition_template() instead.\n"
            )

    stdout = stdout_buf.getvalue()
    stderr = stderr_buf.getvalue()

    parts = []
    if stdout:
        parts.append(stdout)
    if stderr:
        parts.append(f"--- error ---\n{stderr}")
    return "\n".join(parts) if parts else "(no output)"


@app.tool(tags={"core", "execute"})
async def execute_python_code(ctx: Context, code: str) -> str:
    """Execute a Python script with the HPS client available as ``client``.

    This is a **fallback tool** — prefer dedicated tools (``get_projects``,
    ``get_hps_status``, etc.) when they can fulfil the
    request.  Use this tool only for operations not covered by other tools,
    such as creating job definitions, task definitions, uploading files,
    submitting jobs, or running custom queries.

    The ``client`` variable is pre-injected and already authenticated.
    All ``ansys.hps.client`` imports are available.  Use
    ``list_docs`` / ``get_doc`` first to learn the API.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    code : str
        Python source code to execute.  ``print()`` output is captured
        and returned.

    Returns
    -------
    str
        Combined stdout and stderr from the script execution.

    """
    try:
        client = get_client(ctx)
    except RuntimeError as e:
        return str(e)

    logger.info("Executing user code (%d chars)", len(code))

    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, partial(_run_code, code, client))

    # Trim very long output to avoid blowing up the context window.
    max_len = 50_000
    if len(result) > max_len:
        result = result[:max_len] + f"\n\n... (truncated, {len(result)} total chars)"

    return result
