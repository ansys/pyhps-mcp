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

"""Execution of arbitrary Python code with access to the HPS client."""

from ansys.common.mcp.logging_config import get_logger
from ansys.common.mcp.tools import execute_python_code as _common_execute
from fastmcp.server import Context

from ansys.hps.mcp import app

logger = get_logger(__name__)


@app.tool(tags={"core", "execute"})
async def execute_python_code(ctx: Context, code: str, timeout: int = 300) -> str:
    """Execute a Python script with the HPS client available as ``client``.

    This is a **fallback tool**. Prefer dedicated tools when they can fulfil
    the request. Use this only for operations not covered by other tools,
    such as creating job definitions, task definitions, uploading files,
    or submitting jobs.

    The ``client`` variable is pre-injected and already authenticated, and
    follows the server selected with ``connect_to_hps``.
    All ``ansys.hps.client`` imports are available. Use
    ``list_docs`` and ``get_doc`` first to learn the API.

    The call waits until the script finishes or ``timeout`` seconds elapse.

    """
    logger.info("Executing user code (%d chars)", len(code))

    result = await _common_execute(ctx, code, timeout=timeout)

    # Trim very long output to avoid blowing up the context window.
    max_len = 50_000
    if len(result) > max_len:
        result = result[:max_len] + f"\n\n... (truncated, {len(result)} total chars)"

    return result
