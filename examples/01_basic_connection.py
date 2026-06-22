"""Example 1: Basic MCP Server Connection

This example demonstrates how to connect to the PyHPS MCP server
and list available tools.

Usage:
    python examples/01_basic_connection.py
"""

import asyncio

from fastmcp import Client

from ansys.hps.mcp import app

# Register all tools
import ansys.hps.mcp.tools  # noqa: F401

# Apply the hybrid visibility gate (same as __main__.py)
app.enable(tags={"core"}, only=True, components={"tool"})


async def main():
    """Connect to the MCP server and list available tools."""
    client = Client(app)

    async with client:
        # List available tools
        tools = await client.list_tools()
        print(f"\nAvailable tools ({len(tools)}):")
        print("-" * 50)
        for tool in tools:
            print(f"Tool: {tool.name}")
            if tool.description:
                print(f"  Description: {tool.description}")
            print()


if __name__ == "__main__":
    asyncio.run(main())
