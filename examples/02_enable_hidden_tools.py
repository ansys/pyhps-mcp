# Copyright (C) 2026 - 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: MIT
#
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

"""Example 2: enabling hidden tools.

This example demonstrates the hybrid visibility pattern:

  1. Only core tools are visible on startup.
  2. Call enable_tools() to unlock hidden tools.
  3. Use call_tool() to invoke them immediately.

Prerequisites
-------------
    - HPS server running at https://localhost:8443 (or set HPS_URL environment variable).
    - Valid HPS credentials.

Usage
-----
    python examples/02_enable_hidden_tools.py

Notes
-----
The number of available tools depends on HPS server availability and
authentication status. If HPS is unavailable, only core tools will be shown.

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
        # Step 1: See what tools are visible on startup
        tools = await client.list_tools()
        print(f"\n[Step 1] Startup tools ({len(tools)}):")
        print("-" * 50)
        if tools:
            for tool in tools:
                print(f"  - {tool.name}")
        else:
            print("  (No tools available - HPS server may not be configured)")

        # Step 2: Enable all hidden tools
        print(f"\n[Step 2] Calling enable_tools()...")
        print("-" * 50)
        try:
            result = await client.call_tool("enable_tools", {})
            print(f"✓ Result: {result}")
        except Exception as e:
            print(f"✗ Error calling enable_tools: {e}")
            print("  This is expected if HPS is not configured.")
            return

        # Step 3: Get the list of tools again (now including hidden ones)
        tools = await client.list_tools()
        print(f"\n[Step 3] Available tools after enabling ({len(tools)}):")
        print("-" * 50)
        if tools:
            for tool in tools:
                print(f"  - {tool.name}")
        else:
            print("  (Still no tools available - HPS server may not be configured)")


if __name__ == "__main__":
    asyncio.run(main())
