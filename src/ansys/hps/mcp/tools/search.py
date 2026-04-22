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

"""Tool search and discovery for the PyHPS MCP server.

Provides ``search_tools`` so that LLMs can discover and enable tools
on demand, keeping the initial tool list small and focused.
"""

import json
from typing import Optional

from ansys.common.mcp.logging_config import get_logger
from fastmcp.server import Context
from fastmcp.tools.base import Tool

from ansys.hps.mcp import app

logger = get_logger(__name__)


async def _get_all_tools(ctx: Context) -> list[Tool]:
    """Return all registered tools (including disabled ones) from the provider.

    Calls the aggregate provider's ``list_tools`` which applies transforms
    but does **not** filter by enabled/visibility state.
    """
    from fastmcp.server.providers.aggregate import AggregateProvider

    server = ctx.fastmcp
    return list(await AggregateProvider.list_tools(server))


def _matches_query(tool: Tool, query: str) -> bool:
    """Check if a tool's name or description matches a search query.

    Uses case-insensitive substring matching. The query is treated as a
    simple keyword search — each whitespace-separated token must appear
    in either the tool name or description.
    """
    searchable = f"{tool.name} {tool.description or ''}".lower()
    tokens = query.lower().split()
    return all(token in searchable for token in tokens)


def _matches_tags(tool: Tool, tags: set[str]) -> bool:
    """Check if a tool has at least one of the requested tags."""
    return bool(tool.tags & tags)


def _tool_info(tool: Tool) -> dict:
    """Format a tool's metadata for the search result."""
    return {
        "name": tool.name,
        "description": tool.description or "",
        "tags": sorted(tool.tags),
    }


@app.tool(tags={"core"})
async def search_tools(
    ctx: Context,
    query: Optional[str] = None,
    tags: Optional[list[str]] = None,
    enable: bool = True,
) -> str:
    """Search for available tools by keyword or tag and optionally enable them.

    This server uses **hybrid visibility**: only core tools are visible
    initially.  Use this tool to discover and activate additional tools
    for the current session.

    When called with no arguments, returns all available tools grouped
    by tag.

    Examples::

        search_tools()                          # list all tools
        search_tools(tags=["templates"])         # enable template tools
        search_tools(tags=["projects"])          # enable project tools
        search_tools(query="evaluator")          # search by keyword

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    query : str, optional
        Keyword search over tool names and descriptions.  All
        whitespace-separated tokens must appear (case-insensitive).
    tags : list[str], optional
        Filter by tag.  Returns tools that have **at least one** of the
        given tags.  Known tags: ``projects``, ``templates``,
        ``evaluators``, ``execute``, ``docs``, ``status``.
    enable : bool, optional
        If ``True`` (default), matching tools are automatically enabled
        for this session so the LLM can call them immediately.  Set to
        ``False`` to list tools without enabling them.

    Returns
    -------
    str
        JSON object with ``matched_tools`` (list) and ``enabled``
        (bool) keys.

    """
    all_tools = await _get_all_tools(ctx)

    # Exclude the search_tools tool itself from results
    candidates = [t for t in all_tools if t.name != "search_tools"]

    matched = candidates
    if query:
        matched = [t for t in matched if _matches_query(t, query)]
    if tags:
        tag_set = set(tags)
        matched = [t for t in matched if _matches_tags(t, tag_set)]

    if enable and matched:
        tool_names = {t.name for t in matched}
        await ctx.enable_components(names=tool_names, components={"tool"})
        logger.info("Enabled %d tools for session: %s", len(tool_names), tool_names)

    result = {
        "matched_tools": [_tool_info(t) for t in matched],
        "enabled": enable and bool(matched),
        "total_available": len(candidates),
    }
    return json.dumps(result, indent=2)
