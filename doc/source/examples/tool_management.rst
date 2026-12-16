Tool management
===============

Use this example to work with the hybrid tool visibility model in PyHPS-MCP
through natural-language prompts.

Overview
--------

When the server starts, you see only core MCP tools. You can enable additional
tools at runtime with ``enable_tools``. This keeps the initial tool list
compact for MCP clients.

For HTTP requests without a client identity, ``enable_tools`` and ``call_tool``
enable tools for the whole server rather than only the current session.

Typical flow
------------

1. List startup tools.
2. Call ``enable_tools``.
3. Re-list tools and call newly enabled tools.

Prompt workflow
---------------

Start by asking the assistant what is available:

.. code-block:: text

    List the MCP tools that are currently available. Group the results by
    capability and recommend which group I need to inspect projects.

The assistant calls ``list_tools``. This is a read-only discovery step. It does
not make hidden tools available.

Next, enable only the capability needed for the task:

.. code-block:: text

    Enable the projects tool group, then list active projects sorted by creation time.
    Return only each project's ID, name, and active status.

The assistant calls ``enable_tools(tags="projects")`` and then ``get_projects``.
For a broader investigation, use:

.. code-block:: text

    Enable the evaluator and object tool groups. Show me which evaluator and job
    information is available before making any changes.

Avoid enabling every tool unless the task genuinely spans multiple capabilities.
Keeping tool groups on demand makes the available tool list easier for the assistant
to navigate.
