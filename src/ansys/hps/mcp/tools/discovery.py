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

Provides ``list_tools`` (read-only discovery) and ``enable_tools``
(activation) so that LLMs can find and unlock tools on demand.
"""

import json
from typing import Optional

from ansys.common.mcp.logging_config import get_logger
from fastmcp.server import Context
from fastmcp.tools.base import Tool

from ansys.hps.mcp import app

logger = get_logger(__name__)

# Tools that are part of the discovery system itself — excluded from results.
_DISCOVERY_TOOLS = {"list_tools", "enable_tools"}


async def _get_all_tools(ctx: Context) -> list[Tool]:
    """Return all registered tools (including disabled ones) from the provider."""
    from fastmcp.server.providers.aggregate import AggregateProvider

    server = ctx.fastmcp
    return list(await AggregateProvider.list_tools(server))


def _matches_query(tool: Tool, query: str) -> bool:
    """Check if a tool's name or description matches a search query.

    Uses case-insensitive substring matching. Each whitespace-separated
    token must appear in either the tool name or description.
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
async def list_tools(
    ctx: Context,
    query: Optional[str] = None,
    tags: Optional[list[str]] = None,
) -> str:
    """List available tools that can be enabled.

    This is read-only — it does NOT enable anything.
    Use ``enable_tools`` to activate the tools you need.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    query : str, optional
        Keyword search over tool names and descriptions.
    tags : list[str], optional
        Filter by tag.  Known tags: ``projects``, ``templates``,
        ``evaluators``, ``execute``, ``docs``, ``status``.

    Returns
    -------
    str
        JSON list of tools with name, description, and tags.
    """
    all_tools = await _get_all_tools(ctx)
    candidates = [t for t in all_tools if t.name not in _DISCOVERY_TOOLS]

    matched = candidates
    if query:
        matched = [t for t in matched if _matches_query(t, query)]
    if tags:
        tag_set = set(tags)
        matched = [t for t in matched if _matches_tags(t, tag_set)]

    result = {
        "tools": [_tool_info(t) for t in matched],
        "total_available": len(candidates),
        "hint": "Call enable_tools(tags=[...]) to activate tools before using them.",
    }
    return json.dumps(result, indent=2)


@app.tool(tags={"core"})
async def enable_tools(
    ctx: Context,
    tags: list[str],
) -> str:
    """Enable tools by tag so you can call them.

    You MUST call this before using any non-core tool.
    After calling this, the enabled tools become available immediately.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    tags : list[str]
        Tags to enable.  Known tags: ``projects``, ``templates``,
        ``evaluators``, ``execute``, ``docs``, ``status``.

    Returns
    -------
    str
        JSON object listing the tools that were enabled.
    """
    all_tools = await _get_all_tools(ctx)
    candidates = [t for t in all_tools if t.name not in _DISCOVERY_TOOLS]

    tag_set = set(tags)
    matched = [t for t in candidates if _matches_tags(t, tag_set)]

    if not matched:
        return json.dumps({
            "enabled": [],
            "error": f"No tools found for tags: {tags}. "
            f"Known tags: projects, templates, evaluators, execute, docs, status.",
        })

    tool_names = {t.name for t in matched}
    await ctx.enable_components(names=tool_names, components={"tool"})
    logger.info("Enabled %d tools: %s", len(tool_names), tool_names)

    return json.dumps({
        "enabled": [_tool_info(t) for t in matched],
        "count": len(matched),
    }, indent=2)
