Retrieving Task Definition Templates
=====================================

This example demonstrates how to discover and inspect task definition templates
from a chat assistant connected to the HPS MCP server.

Overview
--------

Task definition templates define the structure and requirements for tasks in HPS.
The assistant can find the templates, explain their fields, and help prepare the
next request without requiring a Python MCP client script.

Prerequisites
-------------

To use this example, you need:

- An HPS server running and accessible
- Valid HPS credentials configured
- The server must have task definition templates available

Prompt Workflow
---------------

Ask the assistant to find the available templates:

.. code-block:: text

    Enable the templates tools and list the task definition templates available
    in HPS. For each one, show its name, version, software requirements, and
    required input files. Include the description when HPS provides one.

The assistant enables the ``templates`` group and calls
``get_task_definition_templates``.

To inspect one template in more detail, continue with:

.. code-block:: text

    For the template named <template-name>, explain the required inputs, optional
    fields, expected outputs, and any constraints. Do not create or submit a task.

Once you know the required fields, ask for a draft without changing HPS:

.. code-block:: text

    Based on the <template-name> requirements, draft a task definition for <brief
    description>. Show me the proposed definition and identify missing values;
    do not submit it.

Understanding the Response
~~~~~~~~~~~~~~~~~~~~~~~~~~

The response from ``get_task_definition_templates`` contains template
definitions. Depending on the template and the HPS data, it may include:

- Template ID, name, and version
- Software requirements and supported versions
- Required input files, including their names and descriptions
- Resource, execution-context, and environment parameters
- A description, when one is defined by HPS

Working with Templates
----------------------

Once you have the templates, you can ask the assistant to:

1. **List available templates** - See what templates exist
2. **Explain a template** - Understand required fields
3. **Draft a task definition** - Prepare values without submitting anything
4. **Validate task definitions** - Check that the definition matches requirements

Error Handling
~~~~~~~~~~~~~~

If HPS is not available or configured, you may see:

.. code-block:: text

    Failed to create HPS client: 400 Client Error: invalid_request
    The server will start without an HPS connection.

In this case:

- The MCP server will still function with core tools
- Template retrieval will not be available
- Configure HPS credentials to enable full functionality

See Also
--------

- :doc:`tool_management` - Learn about tool management
- :doc:`basic_connection` - Verify the server connection
- `HPS Documentation <https://hps.docs.pyansys.com/>`_
