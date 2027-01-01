Task definition template retrieval
==================================

Use this example to discover and inspect task definition templates with a chat
assistant connected to PyHPS-MCP.

Overview
--------

Task definition templates define task structure and requirements in HPS. The
assistant can find templates, explain their fields, and help you prepare the
next request without requiring a Python MCP client script.

Prerequisites
-------------

Before you use this example, make sure that you have:

- An accessible HPS server
- Valid configured HPS credentials
- Available task definition templates on the server

Prompt workflow
---------------

Ask the assistant to find the available templates:

.. code-block:: text

    Enable the templates tool group and list the task definition templates available
    in HPS. For each one, show its name, version, software requirements, and
    required input files. Include the description when HPS provides one.

The assistant enables the ``templates`` group and calls
``get_task_definition_templates``.

Inspect a template
~~~~~~~~~~~~~~~~~~

To inspect one template in more detail, continue with a prompt like this one:

.. code-block:: text

    For the template named <template-name>, explain the required inputs, optional
    fields, expected outputs, and any constraints. Do not create or submit a task.

Once you know the required fields, ask for a draft without changing HPS:

.. code-block:: text

    Based on the <template-name> requirements, draft a task definition for <brief
    description>. Show me the proposed definition and identify missing values;
    do not submit it.

Understand the response
~~~~~~~~~~~~~~~~~~~~~~~

The response from ``get_task_definition_templates`` contains template
definitions. Depending on the template and the HPS data, it can include:

- Template ID, name, and version
- Software requirements and supported versions
- Required input files, including names and descriptions
- Resource, execution-context, and environment parameters
- A description, when HPS defines one

Template workflows
------------------

After you get templates, ask the assistant to:

- List available templates.
- Explain one template.
- Draft a task definition without submitting anything.
- Validate a task definition against template requirements.

Error handling
--------------

If HPS is unavailable or not configured, you might see:

.. code-block:: text

    Failed to create HPS client: 400 Client Error: invalid_request
    The server starts without an HPS connection.

In this case:

- The MCP server starts with core tools only.
- Template retrieval is unavailable.
- Configure HPS credentials to enable full capability.

See also
--------

- Learn about tool management in :doc:`tool_management`.
- Verify the server connection in :doc:`basic_connection`.
- Learn about HPS in the `HPS documentation <https://hps.docs.pyansys.com/>`_.
