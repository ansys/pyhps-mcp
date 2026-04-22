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

"""Tests for tool search and discovery."""

from ansys.hps.mcp.tools.discovery import _matches_query, _matches_tags, _tool_info


class _FakeTool:
    """Minimal stand-in for a FastMCP Tool for unit-testing helper functions."""

    def __init__(self, name: str, description: str = "", tags: set[str] | None = None):
        self.name = name
        self.description = description
        self.tags = tags or set()


class TestMatchesQuery:
    """Tests for the _matches_query helper."""

    def test_single_token_in_name(self):
        """Match a single token found in the tool name."""
        tool = _FakeTool("get_projects", "List HPS projects")
        assert _matches_query(tool, "projects") is True

    def test_single_token_in_description(self):
        """Match a single token found in the tool description."""
        tool = _FakeTool("get_hps_status", "Return the current status of the HPS server")
        assert _matches_query(tool, "status") is True

    def test_multiple_tokens_all_present(self):
        """Match when all tokens appear in name + description."""
        tool = _FakeTool("get_projects", "List HPS projects filtered by name")
        assert _matches_query(tool, "projects name") is True

    def test_multiple_tokens_one_missing(self):
        """Reject when one token is absent from name + description."""
        tool = _FakeTool("get_projects", "List HPS projects")
        assert _matches_query(tool, "projects jobs") is False

    def test_case_insensitive(self):
        """Matching is case-insensitive."""
        tool = _FakeTool("get_HPS_status", "Return STATUS")
        assert _matches_query(tool, "HPS STATUS") is True

    def test_empty_query_matches_all(self):
        """An empty query matches every tool."""
        tool = _FakeTool("anything", "whatever")
        assert _matches_query(tool, "") is True

    def test_no_description(self):
        """Match against name when description is None."""
        tool = _FakeTool("execute_python_code", description=None)
        assert _matches_query(tool, "python") is True

    def test_no_match(self):
        """Return False when no token matches."""
        tool = _FakeTool("get_projects", "List projects")
        assert _matches_query(tool, "evaluator") is False


class TestMatchesTags:
    """Tests for the _matches_tags helper."""

    def test_single_tag_match(self):
        """Match when the tool has the requested tag."""
        tool = _FakeTool("t", tags={"projects", "core"})
        assert _matches_tags(tool, {"projects"}) is True

    def test_multiple_tags_one_matches(self):
        """Match when any of the requested tags is present."""
        tool = _FakeTool("t", tags={"projects"})
        assert _matches_tags(tool, {"projects", "docs"}) is True

    def test_no_tag_match(self):
        """Reject when no requested tag is present."""
        tool = _FakeTool("t", tags={"projects"})
        assert _matches_tags(tool, {"docs"}) is False

    def test_empty_tool_tags(self):
        """Reject when the tool has no tags."""
        tool = _FakeTool("t", tags=set())
        assert _matches_tags(tool, {"core"}) is False


class TestToolInfo:
    """Tests for the _tool_info helper."""

    def test_formats_correctly(self):
        """Return dict with name, description, and sorted tags."""
        tool = _FakeTool("get_projects", "List HPS projects", {"projects", "core"})
        info = _tool_info(tool)
        assert info["name"] == "get_projects"
        assert info["description"] == "List HPS projects"
        assert info["tags"] == ["core", "projects"]  # sorted

    def test_empty_description(self):
        """Fall back to empty string for missing description."""
        tool = _FakeTool("test_tool", tags={"core"})
        info = _tool_info(tool)
        assert info["description"] == ""


class TestToolTagAssignment:
    """Verify that all existing tools have the expected tags assigned."""

    async def test_all_tools_are_tagged(self):
        """Every tool registered on the app should have at least one tag."""
        from fastmcp.server.providers.aggregate import AggregateProvider

        from ansys.hps.mcp import app
        import ansys.hps.mcp.tools  # noqa: F401

        tools = list(await AggregateProvider.list_tools(app))
        for tool in tools:
            assert tool.tags, f"Tool '{tool.name}' has no tags assigned"

    async def test_core_tools_exist(self):
        """Core tools should include list_tools, enable_tools, call_tool, get_hps_status, and list_docs."""
        from fastmcp.server.providers.aggregate import AggregateProvider

        from ansys.hps.mcp import app
        import ansys.hps.mcp.tools  # noqa: F401

        tools = list(await AggregateProvider.list_tools(app))
        core_tools = {t.name for t in tools if "core" in t.tags}
        assert "list_tools" in core_tools
        assert "enable_tools" in core_tools
        assert "call_tool" in core_tools
        assert "get_hps_status" in core_tools
        assert "list_docs" in core_tools
