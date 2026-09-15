Using with Copilot and Gemini
=============================

This guide shows how to connect the PyHPS MCP server to both
GitHub Copilot and Gemini clients.

Start command
-------------

Both clients launch the same MCP server command. For an installed package or a
development checkout, run:

.. code-block:: text

  pyhps-mcp --url <hps-url> --username <username> --password <password>

You can also run without cloning the repository by using ``uvx``:

.. code-block:: text

  uvx --from git+https://github.com/ansys-internal/pyhps-mcp pyhps-mcp --url <hps-url> --username <username> --password <password>

GitHub Copilot (VS Code)
------------------------

Add this configuration to your workspace MCP file (``.vscode/mcp.json``):

.. code-block:: json

    {
      "servers": {
        "pyhps-mcp": {
          "type": "stdio",
          "command": "uvx",
          "args": [
            "--from",
            "git+https://github.com/ansys-internal/pyhps-mcp",
            "pyhps-mcp",
            "--url",
            "<hps-url>",
            "--username",
            "<username>",
            "--password",
            "<password>"
          ]
        }
      },
      "inputs": []
    }

For local development, point VS Code at the checkout instead:

.. code-block:: json

    {
      "servers": {
        "pyhps-mcp": {
          "type": "stdio",
          "command": "uv",
          "args": [
            "run",
            "--directory",
            "<path-to-pyhps-mcp>",
            "pyhps-mcp",
            "--url",
            "<hps-url>",
            "--username",
            "<username>",
            "--password",
            "<password>"
          ]
        }
      },
      "inputs": []
    }

Gemini
------

Add this configuration to ``.gemini/settings.json``:

.. code-block:: json

    {
      "mcpServers": {
        "pyhps-mcp": {
          "command": "uvx",
          "args": [
            "--from",
            "git+https://github.com/ansys-internal/pyhps-mcp",
            "pyhps-mcp",
            "--url",
            "<hps-url>",
            "--username",
            "<username>",
            "--password",
            "<password>"
          ],
          "trust": true
        }
      }
    }

How to use from chat
---------------------

After the MCP server is connected, ask the assistant to call tools.

For example:

- "Check whether HPS is reachable."
- "List the available HPS MCP tools."
- "Enable the project tools and list my active projects."
- "Enable the evaluator tools and show available evaluator resources."
- "Find task definition templates related to Fluent."
- "Create a project from the selected task definition template and ask me for
  any missing inputs."
- "Enable the monitor tools and show the latest logs for task <task-id>."

Most non-core tools are hidden when the server starts. If the assistant cannot
find a capability, ask it to call ``list_tools`` and then enable the relevant
tool group with ``enable_tools``.

Troubleshooting
---------------

Server does not respond
^^^^^^^^^^^^^^^^^^^^^^^

- Confirm all product prerequisites are met (licenses, services, etc.).
- Confirm the HPS URL is reachable from the machine running the MCP server.
- Confirm the HPS username and password are valid.
- Confirm ``uvx`` is available on ``PATH`` or use an absolute path to the
  executable in the MCP configuration.
- For local development, confirm the ``uv run --directory`` path points to the
  PyHPS MCP checkout.

Tool returns a startup/connection error
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

- Check that the HPS deployment is running and accepting requests.
- Confirm that TLS/certificate settings are appropriate for your HPS deployment.
- Restart the MCP client session so the server relaunches.
