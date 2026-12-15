Copilot and Gemini setup
========================

Use this page to connect PyHPS-MCP to GitHub Copilot and Gemini.

Authentication and startup
--------------------------

Start the MCP server without HPS credentials. After the client connects, ask
the assistant to connect to HPS:

.. code-block:: text

  Connect me to https://hps.example.com/hps

The ``connect_to_hps`` tool reuses a saved refresh token or opens the browser
for OIDC login when no saved token exists. Passwords and tokens do not belong
in the client configuration.

If TLS verification fails, the assistant explains that the certificate is not
trusted and asks for confirmation before retrying with verification turned off.

For automation or non-OIDC deployments, explicit credential options such as
``--username`` and ``--password`` are available.

STDIO transport
---------------

When you use STDIO, your MCP client launches and owns the server process. Use
this mode when your client can start a local MCP process.

Run this command in either client:

.. code-block:: text

  python -m ansys.hps.mcp run --token-storage keyring

You can also run without cloning the repository by using ``uvx``:

.. code-block:: text

  uvx --from git+https://github.com/ansys/pyhps-mcp ansys-hps-mcp

GitHub Copilot (VS Code)
------------------------

Add this configuration to your workspace MCP file (``.vscode/mcp.json``):

.. code-block:: json

    {
      "servers": {
        "ansys-hps-mcp": {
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
        "ansys-hps-mcp": {
          "command": "<path-to-your-venv-python>",
          "args": ["-m", "ansys.hps.mcp", "run", "--token-storage", "keyring"],
          "trust": true
        }
      }
    }

HTTP transport
--------------

With HTTP, you start the MCP server separately, and your client connects to it.
Start the server before you connect to HPS:

.. code-block:: text

  python -m ansys.hps.mcp run --transport http --http-host 127.0.0.1 --http-port 8080 --token-storage keyring

Configure the client with the MCP endpoint:

.. code-block:: text

  http://127.0.0.1:8080/mcp

Keep the server process running while you use the client. The HTTP transport
uses the ``/mcp`` endpoint.

Use manual command-line login for automation and for clients that do not expose
the ``connect_to_hps`` tool:

.. code-block:: text

  python -m ansys.hps.mcp login --url <hps-url> --storage keyring

Chat usage
----------

After the MCP server connects, ask the assistant to call tools.

Use prompts such as:

- ``Check whether HPS is reachable.``
- ``List available MCP tools.``
- ``Enable project tools and list active projects.``
- ``Enable evaluator tools and show available evaluator resources.``
- ``Find task definition templates related to Fluent.``
- ``Create a project from the selected task definition template and ask for
  any missing inputs.``
- ``Enable monitor tools and show the latest logs for task <task-id>.``

Most non-core tools are hidden when the server starts. If the assistant cannot
find a capability, ask it to call ``list_tools`` and then enable the relevant
tool group with ``enable_tools``.

Troubleshooting
---------------

Server response issues
^^^^^^^^^^^^^^^^^^^^^^

- Confirm all product prerequisites, including licenses and services, are met.
- Confirm the HPS URL is reachable from the machine running the MCP server.
- Confirm the HPS username and password are valid.
- Confirm ``uvx`` is available on ``PATH`` or use an absolute path to the
  executable in the MCP configuration.
- Confirm the ``uv run --directory`` path points to the PyHPS-MCP checkout for
  local development.

Startup or connection errors
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

- Confirm the HPS deployment is running and accepting requests.
- Confirm that TLS/certificate settings are appropriate for your HPS deployment.
- Restart the MCP client session so the server relaunches.
