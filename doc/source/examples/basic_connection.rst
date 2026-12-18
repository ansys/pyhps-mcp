Basic Connection
================

This example demonstrates how to verify a PyHPS MCP connection from an assistant
such as GitHub Copilot or Gemini.

Overview
--------

The PyHPS MCP server provides a Model Context Protocol interface to interact with
Ansys HPS (HPC Platform Services). After the server is configured in your MCP
client, describe the operation you want in a chat message. The assistant selects
and calls the appropriate tools.

Verify the Connection
---------------------

Send this prompt after configuring and starting the MCP server:

.. code-block:: text

    Check whether the HPS server is reachable. Report the connected username,
    JMS, RMS, Data Transfer Service, and authentication status, including the
    version and build date for each service.

The assistant calls ``get_hps_status`` and reports the live response. A healthy
response includes the HPS URL, authenticated user, service versions, build dates,
and readiness information.

Discover Capabilities
---------------------

To see what the server can do, send:

.. code-block:: text

    Use the HPS MCP server to list the available tools. Group them by capability
    and tell me which tools are currently hidden.

The assistant calls ``list_tools``. If you want to use a hidden capability, ask
it to enable the relevant group, for example:

.. code-block:: text

    Enable the project tools, then list the first ten HPS projects with their IDs,
    names, and active status.

This causes the assistant to call ``enable_tools`` and then ``get_projects``.

Next Steps
----------

- Learn how to :doc:`enable and manage tools <tool_management>`
- See :doc:`how to retrieve task definition templates <task_templates>`
- Check the `Getting Started <../getting_started/index.html>`_ guide
