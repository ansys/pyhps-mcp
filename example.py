"""Example: connect to the PyHPS MCP server and call get_task_definition_templates.

Demonstrates the hybrid visibility pattern:
  1. Only core tools visible on startup
  2. enable_tools() unlocks hidden tools
  3. call_tool() invokes them immediately (no turn-boundary wait)

Usage:
    uv run python example.py
"""

import asyncio

from fastmcp import Client

from ansys.hps.mcp import app

# Register all tools
import ansys.hps.mcp.tools  # noqa: F401

# Apply the hybrid visibility gate (same as __main__.py)
app.enable(tags={"core"}, only=True, components={"tool"})


async def main():
    """Demonstrate the hybrid visibility pattern."""
    client = Client(app)

    async with client:
        # 1. See what tools are visible on startup
        tools = await client.list_tools()
        print(f"Startup tools ({len(tools)}):")
        for t in tools:
            print(f"  - {t.name}")

        # 2. Enable all hidden tools
        print("\nCalling enable_tools()...")
        await client.call_tool("enable_tools", {})
        print("  Done — tools enabled")

        # 3. Use call_tool proxy to invoke get_templates immediately
        #    (no need to wait for tool list refresh)
        print("\nCalling call_tool('get_templates')...")
        result = await client.call_tool(
            "call_tool",
            {
                "name": "get_templates",
            },
        )
        print(result)


if __name__ == "__main__":
    asyncio.run(main())
