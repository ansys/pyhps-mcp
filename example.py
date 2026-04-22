"""Example: connect to the PyHPS MCP server and call get_templates.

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


async def message_handler(message):
    """Handle server notifications (e.g. tool list changes)."""
    if hasattr(message, "root") and message.root.method == "notifications/tools/list_changed":
        print("  [notification] Tool list changed — new tools available")


async def main():
    # Connect in-process (no subprocess needed)
    client = Client(app, message_handler=message_handler)

    async with client:
        # 1. See what tools are visible on startup
        tools = await client.list_tools()
        print(f"Startup tools ({len(tools)}):")
        for t in tools:
            print(f"  - {t.name}")

        # 2. Enable all hidden tools
        print("\nCalling enable_tools()...")
        result = await client.call_tool("enable_tools", {})
        print(f"  Enabled tools successfully")

        # 3. Refresh tool list after the notification
        tools = await client.list_tools()
        print(f"\nTools after enable ({len(tools)}):")
        for t in tools:
            print(f"  - {t.name}")

        # 4. Call get_templates (will fail without a real HPS connection)
        print("\nCalling get_templates()...")
        try:
            result = await client.call_tool("get_templates", {})
            print(result)
        except Exception as e:
            print(f"  Expected error (no HPS server): {e}")


if __name__ == "__main__":
    asyncio.run(main())
