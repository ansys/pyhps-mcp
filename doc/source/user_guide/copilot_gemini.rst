Using with Copilot and Gemini
=============================

This guide shows how to connect the PyHPS MCP server to both
GitHub Copilot and Gemini clients.

Authentication and startup
--------------------------

Complete the OIDC browser login before starting the MCP server:

.. code-block:: text

  python -m ansys.hps.mcp login --url <hps-url> --storage keyring

The login stores a refresh token in the operating-system keyring. The MCP
server loads that token when it starts, so passwords and tokens do not belong
in the client configuration.

For automation or non-OIDC deployments, explicit credential options such as
``--username`` and ``--password`` are also supported.

Stdio transport
---------------

With stdio, Copilot or Gemini launches and owns the MCP server process. Use
this mode when the client is allowed to start a local MCP process.

The command launched by either client is:

.. code-block:: text

  python -m ansys.hps.mcp run --token-storage keyring

GitHub Copilot (VS Code)
------------------------

Add this configuration to your workspace MCP file (``.vscode/mcp.json``):

.. code-block:: json

    {
      "servers": {
        "pyhps-mcp": {
          "type": "stdio",
          "command": "<path-to-your-venv-python>",
          "args": ["-m", "ansys.hps.mcp", "run", "--token-storage", "keyring"]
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
          "command": "<path-to-your-venv-python>",
          "args": ["-m", "ansys.hps.mcp", "run", "--token-storage", "keyring"],
          "trust": true
        }
      }
    }

  HTTP transport
  --------------

  With HTTP, you start the MCP server separately and the client connects to it.
  Start it after OIDC login:

  .. code-block:: text

    python -m ansys.hps.mcp run --transport http --host 127.0.0.1 --port 8080 --token-storage keyring

  Configure the client with the MCP endpoint:

  .. code-block:: text

    http://127.0.0.1:8080/mcp

  Keep the server process running while using the client. The ``http`` transport
  uses ``/mcp``; the ``sse`` transport uses ``/sse``.

How to use from chat
---------------------

After the MCP server is connected, ask the assistant to call tools.

.. TODO: Add example prompts specific to your product tools. For example:
..
.. - "Run <tool_name> with parameter X."
.. - "Get the current state of the model."

Troubleshooting
---------------

Server does not respond
^^^^^^^^^^^^^^^^^^^^^^^

- Confirm all product prerequisites are met (licenses, services, etc.).
- Confirm ``ansys-product`` is installed in the selected environment.
- Confirm the Python path in your MCP configuration points to the correct virtual environment.

Tool returns a startup/connection error
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

- Check that the product backend launched successfully by reviewing server logs.
- Restart the MCP client session so the server relaunches.
