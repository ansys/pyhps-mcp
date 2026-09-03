Using the server from chat
==========================

This page shows what working with PyHPS MCP actually looks like once it is
connected to an assistant such as GitHub Copilot or Gemini.

The examples in :doc:`../examples/index` drive the server directly from Python,
which is useful for testing and for embedding the server in your own code.
In normal use you never call a tool yourself: you describe what you want in
plain language, and the assistant selects and calls the tools for you.

Before you start
----------------

Configure your MCP client to launch the server, as described in
:doc:`copilot_gemini`. The server needs the address and credentials of your
HPS instance, so pass them on the command line:

.. code-block:: bash

    pyhps-mcp --url <url> --username <username> --password <password>

To have a client configuration block generated for you, run:

.. code-block:: bash

    pyhps-mcp config --client vscode --mode production

``--client`` also accepts ``lmstudio`` and ``opencode``. Use ``--mode dev`` to
run the server from a local checkout instead of an installed release.

How the assistant finds tools
-----------------------------

Only ``core``-tagged tools are visible when the server starts. This keeps the
initial tool list short so the model is not overwhelmed. The remaining tools
are grouped under these tags:

``projects``, ``templates``, ``evaluators``, ``objects``, ``execute``,
``docs``, ``status``

The assistant works through this in two steps:

1. ``list_tools`` browses what exists, grouped by tag. It does not activate
   anything.
2. ``enable_tools`` activates a group so it can be called. Called with no
   arguments it enables everything; called with tags it enables only those
   groups.

You do not normally have to mention this. If the assistant claims a
capability is unavailable, ask it to enable the relevant group, for example
"Enable the project tools and try again."

A typical session
-----------------

The following prompts show the usual progression. The right-hand column is
what runs behind the scenes, so you can recognize it in the client's tool log.

.. list-table::
   :header-rows: 1
   :widths: 55 45

   * - What you ask
     - What the assistant calls
   * - "Is the HPS server reachable?"
     - ``get_hps_status``
   * - "What can you do with HPS?"
     - ``list_tools``
   * - "List the projects on HPS."
     - ``enable_tools``, then ``get_projects``
   * - "Show only the active projects, newest first."
     - ``get_projects`` with filters and sorting
   * - "Which evaluators are registered, and are any idle?"
     - ``get_evaluators``, ``analyze_resources``
   * - "What task definition templates are available?"
     - ``get_task_definition_templates``
   * - "Delete the project named test-run."
     - ``get_projects``, then ``delete_projects``

Because the tools accept filters directly, you can push detail into the
request rather than post-processing the answer yourself. For example,
"List the projects that have failed jobs, and return only the id and name"
maps onto the ``eval_status`` and ``fields`` arguments of ``get_projects``.

When there is no dedicated tool
-------------------------------

Some operations, such as creating job definitions, uploading files, or
submitting jobs, have no dedicated tool. For these the assistant falls back to
``execute_python_code``, which runs a script with an authenticated HPS client
already available as ``client``.

This is powerful, so treat it accordingly:

- Ask to see the code before it runs if the operation changes or deletes data.
- Prefer a dedicated tool when one exists. The fallback is a last resort.

Tips
----

- Name things exactly. Project and template names are matched on partial text
  and ignore case, so a vague name can match more than you expect.
- Ask for a dry run first on destructive requests, then confirm.
- If answers look stale, restart the MCP session in your client so the server
  reconnects to HPS.
- Start the server with ``--debug`` when you need to see which calls are being
  made and why one failed.
