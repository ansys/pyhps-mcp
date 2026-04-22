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

"""Tool discovery for the PyHPS MCP server.

Provides ``list_tools`` (read-only discovery), ``enable_tools``
(activation), and ``call_tool`` (invocation) so that LLMs can
find, unlock, and use tools on demand.
"""

import json
from typing import Any, Optional

from ansys.common.mcp.logging_config import get_logger
from fastmcp.server import Context
from fastmcp.server.transforms.visibility import (
    apply_session_transforms,
    is_enabled,
)
from fastmcp.tools.base import Tool

from ansys.hps.mcp import app

logger = get_logger(__name__)

# Tools that are part of the discovery system itself — excluded from results.
_DISCOVERY_TOOLS = {"list_tools", "enable_tools", "call_tool"}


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


def _group_by_tag(tools: list[Tool], enabled_names: set[str]) -> dict[str, list[dict]]:
    """Group tools by tag, returning {tag: [{name, description, enabled}, ...]}."""
    groups: dict[str, list[dict]] = {}
    for t in tools:
        non_core_tags = sorted(t.tags - {"core"})
        for tag in non_core_tags:
            desc = (t.description or "").split(chr(10))[0]
            entry = {
                "name": t.name,
                "description": desc,
                "enabled": t.name in enabled_names,
            }
            groups.setdefault(tag, []).append(entry)
    return dict(sorted(groups.items()))


async def _log_visibility(tools: list[Tool]) -> None:
    """Log current tool visibility state at DEBUG level.

    Applies session-level transforms so the log reflects what the
    MCP client actually sees, not just the global defaults.
    """
    resolved = list(await apply_session_transforms(tools))
    enabled = sorted(t.name for t in resolved if is_enabled(t))
    disabled = sorted(t.name for t in resolved if not is_enabled(t))
    logger.debug("Tool status:")
    logger.debug(f"- Enabled: {', '.join(enabled)}")
    logger.debug(f"- Disabled: {', '.join(disabled)}")


@app.tool(tags={"core"})
async def list_tools(
    ctx: Context,
    query: Optional[str] = None,
    tags: Optional[str | list[str]] = None,
) -> str:
    """Browse available HPS tools grouped by tag.

    This is read-only — it does NOT enable anything.
    Call ``enable_tools`` to activate tools before using them.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    query : str, optional
        Keyword search over tool names and descriptions.
    tags : str or list[str], optional
        Filter by tag (single string or list).
        Known tags: ``projects``, ``templates``,
        ``evaluators``, ``execute``, ``docs``, ``status``,
        ``objects``.

    Returns
    -------
    str
        JSON object with tools grouped by tag.

    """
    all_tools = await _get_all_tools(ctx)
    await _log_visibility(all_tools)
    candidates = [t for t in all_tools if t.name not in _DISCOVERY_TOOLS]

    if isinstance(tags, str):
        tags = [tags]

    matched = candidates
    if query:
        matched = [t for t in matched if _matches_query(t, query)]
    if tags:
        tag_set = set(tags)
        matched = [t for t in matched if _matches_tags(t, tag_set)]

    resolved = list(await apply_session_transforms(matched))
    enabled_names = {t.name for t in resolved if is_enabled(t)}

    result = {
        "tools_by_tag": _group_by_tag(matched, enabled_names),
        "hint": (
            "Disabled tools must be enabled with enable_tools(tags=...) before calling them. "
            "Call enable_tools() with no arguments to enable everything."
        ),
    }
    return json.dumps(result, indent=2)


@app.tool(tags={"core"})
async def enable_tools(
    ctx: Context,
    tags: Optional[str | list[str]] = None,
) -> str:
    """Enable tools so you can call them.

    Call with no arguments to enable ALL tools.
    Call with specific tags to enable only those groups.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    tags : str or list[str], optional
        Tags to enable (single string or list).  Omit to enable everything.
        Known tags: ``projects``, ``templates``,
        ``evaluators``, ``execute``, ``docs``, ``status``,
        ``objects``.

    Returns
    -------
    str
        JSON object listing the tools that were enabled.

    """
    all_tools = await _get_all_tools(ctx)
    candidates = [t for t in all_tools if t.name not in _DISCOVERY_TOOLS]

    if isinstance(tags, str):
        tags = [tags]

    if tags:
        tag_set = set(tags)
        matched = [t for t in candidates if _matches_tags(t, tag_set)]
    else:
        # No tags specified — enable everything.
        matched = candidates

    if not matched:
        return json.dumps(
            {
                "enabled": [],
                "error": f"No tools found for tags: {tags}. "
                f"Known tags: projects, templates, evaluators, execute, docs, status, objects.",
            }
        )

    tool_names = {t.name for t in matched}
    await ctx.enable_components(names=tool_names, components={"tool"})
    logger.info("Enabled %d tools: %s", len(tool_names), ", ".join(tool_names))

    # Log post-enable state
    refreshed = await _get_all_tools(ctx)
    await _log_visibility(refreshed)

    return json.dumps(
        {
            "count": len(matched),
            "enabled_tools": sorted(tool_names),
            "status": "Tools enabled successfully.",
        },
        indent=2,
    )


@app.tool(tags={"core"})
async def call_tool(
    ctx: Context,
    name: str,
    arguments: Optional[dict[str, Any]] = None,
) -> str:
    """Invoke any HPS tool by name.

    Fallback for cases where a tool cannot be called directly.
    Prefer calling tools directly by name whenever possible.

    Parameters
    ----------
    ctx : Context
        MCP request context (injected automatically).
    name : str
        Exact tool name (e.g. ``get_task_definition_templates``, ``apply_task_definition_template``).
    arguments : dict, optional
        Arguments to pass to the tool.  Omit for tools with no args.

    Returns
    -------
    str
        The tool's result.

    """
    all_tools = await _get_all_tools(ctx)
    tool_map = {t.name: t for t in all_tools}

    if name not in tool_map:
        available = sorted(t.name for t in all_tools if t.name not in _DISCOVERY_TOOLS)
        return json.dumps(
            {
                "error": f"Unknown tool: {name}",
                "available_tools": available,
            }
        )

    if name in _DISCOVERY_TOOLS:
        return json.dumps(
            {
                "error": f"Cannot proxy discovery tools. Call {name} directly.",
            }
        )

    tool = tool_map[name]
    logger.info("call_tool: invoking %s(%s)", name, arguments or {})

    # Auto-enable so the tool becomes directly callable on later turns.
    await ctx.enable_components(names={name}, components={"tool"})

    result = await tool.run(arguments or {})

    # tool.run() returns a ToolResult — extract text content
    if hasattr(result, "content"):
        texts = [block.text for block in result.content if hasattr(block, "text")]
        return "\n".join(texts) if texts else str(result)

    return str(result)
