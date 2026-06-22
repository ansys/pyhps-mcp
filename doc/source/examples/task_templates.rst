Retrieving Task Definition Templates
=====================================

This example demonstrates how to retrieve task definition templates from the HPS server.

Overview
--------

Task definition templates define the structure and requirements for tasks in HPS.
This example shows how to fetch and work with these templates.

Prerequisites
-------------

To use this example, you need:

- An HPS server running and accessible
- Valid HPS credentials configured
- The server must have task definition templates available

Connecting and Retrieving Templates
------------------------------------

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
            # Enable all tools
            await client.call_tool("enable_tools", {})
            print("Tools enabled")

            # Retrieve task definition templates
            result = await client.call_tool(
                "call_tool",
                {"name": "get_templates"}
            )

            # Process results
            print(f"Retrieved templates: {result}")

    if __name__ == "__main__":
        asyncio.run(main())

Understanding the Response
~~~~~~~~~~~~~~~~~~~~~~~~~~

The response from ``get_templates`` will contain template definitions. Each template
typically includes:

- Template name
- Description
- Input parameters
- Output structure
- Requirements and constraints

Working with Templates
----------------------

Once you have the templates, you can:

1. **List available templates** - See what templates exist
2. **Examine template structure** - Understand required fields
3. **Create tasks from templates** - Use templates to define tasks
4. **Validate task definitions** - Ensure tasks match template requirements

Error Handling
~~~~~~~~~~~~~~

If HPS is not available or configured, you may see:

.. code-block:: text

    Failed to create HPS client: 400 Client Error: invalid_request
    The server will start without an HPS connection.

In this case:

- The MCP server will still function with core tools
- Template retrieval won't be available
- Configure HPS credentials to enable full functionality

Configuration
-------------

Set HPS connection details via environment variables:

**Linux/macOS:**

.. code-block:: bash

    export HPS_URL=https://localhost:8443
    export HPS_USERNAME=your_username
    export HPS_PASSWORD=your_password

**Windows PowerShell:**

.. code-block:: powershell

    $env:HPS_URL = "https://localhost:8443"
    $env:HPS_USERNAME = "your_username"
    $env:HPS_PASSWORD = "your_password"

See Also
--------

- :doc:`tool_management` - Learn about tool management
- :doc:`basic_connection` - Basic server connection
- `HPS Documentation <https://hps.docs.pyansys.com/>`_
Tool Management
===============

This example demonstrates the hybrid visibility pattern for managing tools.

Overview
--------

PyHPS MCP uses a "hybrid visibility" pattern to manage tool availability:

- **On startup**: Only core tools are visible (minimal set)
- **After enabling**: Additional tools become available
- **Immediate invocation**: Tools can be called immediately without waiting for refreshes

Why This Pattern?
~~~~~~~~~~~~~~~~~

This design provides:

- **Fast startup**: Quick initialization with essential tools
- **On-demand features**: Advanced tools only available when needed
- **Clean interface**: Reduces clutter when not needed
- **Immediate use**: No turn-boundary delays for tool invocation

The Hybrid Visibility Pattern
-----------------------------

Step 1: List Core Tools
~~~~~~~~~~~~~~~~~~~~~~~~

When you first connect, only core tools are available:

.. code-block:: python

    tools = await client.list_tools()
    # Returns: [list_docs, get_doc, list_tools, enable_tools, call_tool, ...]

Step 2: Enable Hidden Tools
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Call the ``enable_tools()`` function to unlock additional tools:

.. code-block:: python

    await client.call_tool("enable_tools", {})
    # Now hidden tools become available

Step 3: Use All Tools
~~~~~~~~~~~~~~~~~~~~~

All tools are now available for immediate use:

.. code-block:: python

    result = await client.call_tool("call_tool", {"name": "get_templates"})
    # Hidden tools can now be invoked immediately

Complete Example
----------------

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
            # Step 1: See core tools
            tools = await client.list_tools()
            print(f"Startup tools: {len(tools)}")
            for tool in tools:
                print(f"  - {tool.name}")

            # Step 2: Enable hidden tools
            print("\nEnabling tools...")
            await client.call_tool("enable_tools", {})
            print("Tools enabled!")

            # Step 3: List all tools
            tools = await client.list_tools()
            print(f"\nAvailable tools after enabling: {len(tools)}")
            for tool in tools:
                print(f"  - {tool.name}")

    if __name__ == "__main__":
        asyncio.run(main())

Core Tools Always Available
---------------------------

These tools are always available on startup:

``list_docs``
    List available documentation topics

``get_doc``
    Retrieve documentation for a specific topic

``list_tools``
    List available tools

``enable_tools``
    Enable additional hidden tools

``call_tool``
    Call any registered tool by name

``execute_python_code``
    Execute arbitrary Python code

``get_hps_status``
    Get the status of the HPS connection

See Also
--------

- :doc:`basic_connection` - How to connect to the server
- :doc:`task_templates` - Retrieve task definition templates
