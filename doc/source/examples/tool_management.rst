Tool Management
===============

This page explains the tool visibility model used by PyHPS MCP through
natural-language prompts.

Overview
--------

By default, all tools are exposed when the server starts. Start the server with
``--hide-tools`` to expose only core tools at startup; additional tools can then
be enabled at runtime using the ``enable_tools`` tool. This is useful for MCP
clients with small context windows.

When the MCP connection has no session (for example, unauthenticated
MCP 2026-07-28 HTTP connections), ``enable_tools`` and ``call_tool`` enable the
tools for the whole server instead of only the current session.

Typical Flow with ``--hide-tools``
----------------------------------

1. List startup tools.
2. Call ``enable_tools``.
3. Re-list tools and call newly enabled tools.

Prompt Workflow
---------------

Start by asking the assistant what is available:

.. code-block:: text

    List the HPS MCP tools that are currently available. Group the results by
    capability and recommend which group I need to inspect projects.

The assistant calls ``list_tools``. This is a read-only discovery step; it does
not make hidden tools available.

Next, enable only the capability needed for the task:

.. code-block:: text

    Enable the projects tools, then list active projects sorted by creation time.
    Return only each project's ID, name, and active status.

The assistant calls ``enable_tools(tags="projects")`` and then ``get_projects``.
For a broader investigation, use:

.. code-block:: text

    Enable the evaluator and object tools. Show me which evaluator and job
    information is available before making any changes.

Avoid enabling every tool unless the task genuinely spans multiple capabilities.
Keeping groups on demand makes the available tool list easier for the assistant
to navigate.
