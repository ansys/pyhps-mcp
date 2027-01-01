# Copyright (C) 2026 - 2027, 2027 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
#
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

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
        print("\n[Step 2] Calling enable_tools()...")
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
