HPS job monitoring
==================

Use this example to inspect running HPS tasks and services through
natural-language prompts. The assistant enables monitor tools and calls the
appropriate HPS monitor APIs.

Prerequisites
-------------

Before you use this example, make sure that you have:

- An accessible HPS server
- Valid HPS credentials configured
- A task, task definition, or service with available monitor messages

Monitor WebSocket connections inherit the active HPS client's TLS settings.
If you explicitly approve insecure TLS when connecting to a trusted HPS
deployment, monitoring also uses that setting for the active connection.
Verified connections retain certificate verification, including any configured
CA bundle. Monitoring does not automatically bypass certificate errors.
The ``login --insecure`` command alone does not save this preference for later
connections.

Discover monitor capabilities
-----------------------------

Ask the assistant to discover and enable the monitor tools:

.. code-block:: text

   Enable the HPS monitor tools and tell me what kinds of logs, task metrics,
   and scheduler information I can inspect.

The assistant calls ``enable_tools(tags="monitor")`` and can then use the
monitoring tools. Each request collects a bounded number of messages so it does
not remain open indefinitely.

Inspect available topics
------------------------

To see which monitor filters are available on the connected HPS server, send:

.. code-block:: text

   List the available HPS monitor topics and summarize which filters are useful
   for task logs, evaluator metrics, and service logs.

The assistant calls ``list_monitor_topics``. This is useful when you do not yet
know the exact task or file filter to use.

Read task logs
--------------

Ask for recent output from a task:

.. code-block:: text

   Show me the 20 most recent messages from task <task-id>. Restrict the
   results to console_output.txt and summarize any errors or warnings.

The assistant calls ``get_task_logs`` with the task ID, optional filename,
backlog, and message limit.

Inspect task activity
---------------------

To understand what a task is doing, send:

.. code-block:: text

   Inspect the process-tree activity for task <task-id>. Return up to ten
   snapshots and explain whether the task appears active, idle, or complete.

For host resource usage, ask:

.. code-block:: text

   Show CPU and memory updates for task <task-id> in project <project-id>.
   Collect up to ten updates and summarize resource pressure on the evaluator.

The assistant uses ``get_task_process_tree`` or ``get_task_host_resources`` as
appropriate.

Inspect services and schedulers
-------------------------------

For service diagnostics, ask:

.. code-block:: text

   Show me the latest JMS service monitor messages and identify errors,
   warnings, or signs of a service outage.

For scheduler activity, ask:

.. code-block:: text

   Show the latest scheduler status updates for task definition
   <task-definition-id> and explain changes in scaler instance counts.

The assistant calls ``get_service_logs`` or ``get_scheduler_job_status``. It
uses the HPS monitor WebSocket service through the authenticated MCP session;
you do not need to write a Python client or manage the WebSocket connection.

See also
--------

- Learn about enabling tool groups in :doc:`tool_management`.
- Verify the HPS connection in :doc:`basic_connection`.
- Create projects and tasks from templates in :doc:`task_templates`.