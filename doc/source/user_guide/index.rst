.. _ref_user_guide:


User guide
==========

The PyHPS MCP user guide explains:

- What this MCP server does and what it needs to run.
- Which APIs (MCP tools) are currently supported.
- How to connect the server to both GitHub Copilot and Gemini.

What this server provides
--------------------------

PyHPS MCP exposes workflows from
Ansys HPC Platform Services (HPS) through MCP tools.
When connected to an MCP-capable assistant, you can ask the AI to perform
tasks using the registered tools.

Runtime requirements
--------------------

- Python 3.12 or newer.
- Access to a running HPS deployment.
- Valid HPS credentials for the workflows you want to run.
- Network access from the MCP server process to the HPS URL.
- An MCP-capable client, such as GitHub Copilot in VS Code or Gemini.
- ``uv`` for the no-clone ``uvx`` workflow, or a local Python environment with
   PyHPS MCP installed.

Guide contents
--------------

.. toctree::
    :maxdepth: 2

    supported_apis
    copilot_gemini
    chat_usage
