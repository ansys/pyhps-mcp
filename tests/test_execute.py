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

"""Tests for the Python execution fallback tool."""

from unittest.mock import AsyncMock, MagicMock

import ansys.hps.mcp.tools.execute as execute_tools
from ansys.hps.mcp.tools.execute import execute_python_code


async def test_execute_python_code_truncates_large_output():
    """Large execution responses are limited to a manageable size."""
    mock_execute = AsyncMock(return_value="x" * 50_001)
    ctx = MagicMock()

    original_execute = execute_tools._common_execute
    execute_tools._common_execute = mock_execute
    try:
        result = await execute_python_code(ctx, "print('hello')")
    finally:
        execute_tools._common_execute = original_execute

    assert result.endswith("... (truncated, 50001 total chars)")
    mock_execute.assert_awaited_once_with(ctx, "print('hello')", timeout=300)


def test_hps_python_session_waits_for_silent_code():
    """Output after more than 1.2 s of silence is still returned."""
    from ansys.hps.mcp.server import HPSPythonSession

    session = HPSPythonSession()
    session.start()
    try:
        result = session.execute("import time; time.sleep(2); print('done')", timeout=10)
        follow_up = session.execute("print('next')", timeout=10)
    finally:
        session.stop()

    assert result["stdout"] == "done"
    assert follow_up["stdout"] == "next"
