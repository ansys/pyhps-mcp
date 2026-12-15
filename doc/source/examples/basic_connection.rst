Basic connection
================

Use this example to verify your PyHPS-MCP connection with an assistant such as
GitHub Copilot or Gemini.

Overview
--------

PyHPS-MCP provides an MCP interface for Ansys HPS (HPC
Platform Services). After you configure the server in your MCP client,
describe the operation you want in a chat message. The assistant selects and
calls the appropriate tools.

Verify the connection
---------------------

Send this prompt after configuring and starting the MCP server:

.. code-block:: text

    Check whether the HPS server is reachable. Report the connected username,
    JMS, RMS, Data Transfer Service, and authentication status, including the
    version and build date for each service.

The assistant calls ``get_hps_status`` and reports the live response. A healthy
response includes the HPS URL, authenticated user, service versions, build dates,
and readiness information.

Discover capabilities
---------------------

To see what the server can do, send:

.. code-block:: text

    Use the HPS MCP server to list the available tools. Group them by capability
    and tell me which tools are currently hidden.

The assistant calls ``list_tools``. If you want a hidden capability, ask
it to enable the relevant group. For example:

.. code-block:: text

    Enable the project tools, then list the first ten HPS projects with their IDs,
    names, and active status.

The assistant then calls ``enable_tools`` and ``get_projects``.

Next steps
----------

- Learn how to :doc:`enable and manage tools <tool_management>`.
- Learn how to :doc:`retrieve task definition templates <task_templates>`.
- Learn how to get started in `Getting started <../getting_started/index.html>`_.
