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

"""Integration tests for tool enablement via the MCP protocol.

These tests use an in-memory MCP client ↔ server connection to verify
that ``enable_tools`` actually makes tools visible to the client.
"""

import json

import pytest
from fastmcp import Client
from fastmcp.server.transforms.visibility import Visibility

from ansys.hps.mcp import app
import ansys.hps.mcp.tools  # noqa: F401 — registers tools


# Non-core tools that should be hidden by default
_NON_CORE_TOOLS = {
    "get_task_definition_templates",
    "apply_task_definition_template",
    "get_projects",
    "get_evaluators",
    "describe_object_type",
    "get_objects",
    "create_objects",
    "update_objects",
    "delete_objects",
}

# Core tools that should always be visible
_CORE_TOOLS = {"list_tools", "enable_tools", "get_hps_status", "execute_python_code", "list_docs"}


@pytest.fixture(autouse=True)
def _apply_core_only_visibility():
    """Apply the same visibility rules as __main__.py for each test.

    Saves and restores transforms so tests don't leak state.
    """
    saved = list(app._transforms)
    app._transforms.clear()
    app.enable(tags={"core"}, only=True, components={"tool"})
    yield
    app._transforms.clear()
    app._transforms.extend(saved)


class TestEnableToolsIntegration:
    """Verify enable_tools makes tools visible through the MCP protocol."""

    async def test_only_core_tools_visible_by_default(self):
        """Non-core tools should be hidden before any enable_tools call."""
        async with Client(app) as client:
            tools = await client.list_tools()
            tool_names = {t.name for t in tools}

            for name in _CORE_TOOLS:
                assert name in tool_names, f"Core tool '{name}' should be visible by default"

            for name in _NON_CORE_TOOLS:
                assert name not in tool_names, (
                    f"Non-core tool '{name}' should be hidden by default"
                )

    async def test_enable_tools_by_tag_makes_tools_visible(self):
        """Calling enable_tools with a tag should make those tools visible."""
        async with Client(app) as client:
            # Before: templates should not be visible
            tools_before = await client.list_tools()
            names_before = {t.name for t in tools_before}
            assert "get_task_definition_templates" not in names_before

            # Enable templates
            result = await client.call_tool("enable_tools", {"tags": "templates"})
            result_data = json.loads(result.content[0].text)
            assert "get_task_definition_templates" in result_data["enabled_tools"]
            assert "apply_task_definition_template" in result_data["enabled_tools"]

            # After: templates should now be visible
            tools_after = await client.list_tools()
            names_after = {t.name for t in tools_after}
            assert "get_task_definition_templates" in names_after, (
                "get_task_definition_templates should be visible after enable_tools(tags='templates')"
            )
            assert "apply_task_definition_template" in names_after, (
                "apply_task_definition_template should be visible after enable_tools(tags='templates')"
            )

    async def test_enable_tools_no_tags_enables_everything(self):
        """Calling enable_tools without tags should enable all tools."""
        async with Client(app) as client:
            # Enable everything
            result = await client.call_tool("enable_tools", {})
            result_data = json.loads(result.content[0].text)
            enabled = set(result_data["enabled_tools"])

            # All non-core tools should have been enabled
            for name in _NON_CORE_TOOLS:
                assert name in enabled, f"'{name}' should be in enabled list"

            # Verify they're actually visible via list_tools
            tools_after = await client.list_tools()
            names_after = {t.name for t in tools_after}
            for name in _NON_CORE_TOOLS:
                assert name in names_after, (
                    f"'{name}' should be visible after enable_tools()"
                )

    async def test_enable_tools_with_invalid_tag_returns_error(self):
        """Calling enable_tools with an unknown tag should return an error."""
        async with Client(app) as client:
            result = await client.call_tool(
                "enable_tools", {"tags": "nonexistent"}, raise_on_error=False
            )
            result_data = json.loads(result.content[0].text)
            assert result_data["enabled"] == []
            assert "error" in result_data
