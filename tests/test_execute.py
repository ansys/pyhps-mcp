# Copyright (C) 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: Apache-2.0

#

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
    mock_execute.assert_awaited_once_with(ctx, "print('hello')")
