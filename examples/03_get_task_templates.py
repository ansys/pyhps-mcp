"""Example 3: Getting Task Definition Templates

This example demonstrates how to retrieve task definition templates
from the HPS server.

Prerequisites:
    - HPS server running at https://localhost:8443 (or set HPS_URL environment variable)
    - Valid HPS credentials
    - HPS server must have task definition templates configured

Usage:
    python examples/03_get_task_templates.py

Note:
    This example requires HPS to be properly configured and running.
    If HPS is not available, an error will be displayed.
"""

import asyncio

from fastmcp import Client

from ansys.hps.mcp import app

# Register all tools
import ansys.hps.mcp.tools  # noqa: F401

# Apply the hybrid visibility gate (same as __main__.py)
app.enable(tags={"core"}, only=True, components={"tool"})


async def main():
    """Get task definition templates from HPS."""
    client = Client(app)

    async with client:
        # First, enable all tools
        print("[1] Enabling tools...")
        try:
            await client.call_tool("enable_tools", {})
            print("✓ Tools enabled")
        except Exception as e:
            print(f"✗ Error enabling tools: {e}")
            print("  HPS server may not be available or configured.")
            return

        # Now retrieve task definition templates
        print("\n[2] Calling get_templates...")
        print("-" * 50)
        try:
            result = await client.call_tool("call_tool", {"name": "get_templates"})

            # Display results
            print(f"✓ Result type: {type(result)}")
            if isinstance(result, dict):
                for key, value in result.items():
                    print(f"  {key}: {value}")
            else:
                print(f"  {result}")
        except Exception as e:
            print(f"✗ Error retrieving templates: {e}")
            print("  This may indicate HPS server is not available or get_templates tool is not available.")


if __name__ == "__main__":
    asyncio.run(main())
