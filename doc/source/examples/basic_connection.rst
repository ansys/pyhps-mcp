Basic Connection
================

This example demonstrates how to connect to the PyHPS MCP server and list available tools.

Overview
--------

The PyHPS MCP server provides a Model Context Protocol interface to interact with
Ansys HPS (HPC Platform Services). When you start the server, a set of core tools
are immediately available, and additional tools can be enabled as needed.

Connecting to the Server
------------------------

To connect to the MCP server, you need to:

1. Import the necessary modules
2. Create a client instance
3. Register the tools
4. Use the client to interact with the server

Example Code
~~~~~~~~~~~~

.. code-block:: python

    import asyncio
    from fastmcp import Client
    from ansys.hps.mcp import app

    # Register all tools
    import ansys.hps.mcp.tools

    # Apply the hybrid visibility gate
    app.enable(tags={"core"}, only=True, components={"tool"})


    async def main():
        client = Client(app)
        async with client:
            tools = await client.list_tools()
            print(f"Available tools: {len(tools)}")
            for tool in tools:
                print(f"  - {tool.name}")


    if __name__ == "__main__":
        asyncio.run(main())

What You'll See
~~~~~~~~~~~~~~~

When you run this example, you'll see output like::

    Available tools: 7
      - list_docs
      - get_doc
      - list_tools
      - enable_tools
      - call_tool
      - execute_python_code
      - get_hps_status

These are the core tools that are always available. Additional tools can be enabled
by calling the ``enable_tools()`` function (see :doc:`tool_management`).

Next Steps
----------

- Learn how to :doc:`enable and manage tools <tool_management>`
- See :doc:`how to retrieve task definition templates <task_templates>`
- Check the `Getting Started <../getting_started/index.html>`_ guide
