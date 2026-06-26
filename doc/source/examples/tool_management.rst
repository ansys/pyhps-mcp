Tool Management
===============

This page explains the hybrid tool visibility model used by PyHPS MCP.

Overview
--------

On startup, only core tools are exposed. Additional tools can be enabled at runtime
using the ``enable_tools`` tool.

Typical Flow
------------

1. List startup tools.
2. Call ``enable_tools``.
3. Re-list tools and call newly enabled tools.

Example
-------

.. code-block:: python

    import asyncio
    from fastmcp import Client
    from ansys.hps.mcp import app
    import ansys.hps.mcp.tools  # noqa: F401

    app.enable(tags={"core"}, only=True, components={"tool"})


    async def main():
        client = Client(app)
        async with client:
            tools = await client.list_tools()
            print(f"Startup tools: {len(tools)}")

            await client.call_tool("enable_tools", {})

            tools = await client.list_tools()
            print(f"Tools after enable: {len(tools)}")


    if __name__ == "__main__":
        asyncio.run(main())
