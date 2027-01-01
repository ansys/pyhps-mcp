Client setup
============

Configure an MCP-capable client to launch PyHPS-MCP over STDIO. The no-clone
setup uses ``uvx``, which is included with `uv <https://docs.astral.sh/uv/>`_.
Install uv if it is not already available:

.. code-block:: powershell

  winget install --id=astral-sh.uv -e

Alternatively, install it with PowerShell:

.. code-block:: powershell

  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

Restart your terminal and verify that ``uvx --version`` runs successfully.

Use this command to launch PyHPS-MCP from GitHub:

.. code:: text

    uvx --from git+https://github.com/ansys-internal/pyhps-mcp ansys-hps-mcp

GitHub Copilot (VS Code)
------------------------

1. Open or create ``.vscode/mcp.json`` in your workspace.
2. Add a server entry named ``ansys-hps-mcp``.
3. Set ``command`` to ``uvx`` and use these arguments:

   .. code-block:: text

     ["--from", "git+https://github.com/ansys-internal/pyhps-mcp", "ansys-hps-mcp"]

**Example:**

.. code-block:: json

    {
      "servers": {
        "ansys-hps-mcp": {
          "type": "stdio",
          "command": "uvx",
          "args": [
            "--from",
            "git+https://github.com/ansys-internal/pyhps-mcp",
            "ansys-hps-mcp"
          ]
        }
      },
      "inputs": []
    }

Gemini
------

1. Open or create ``.gemini/settings.json``.
2. Add an MCP server entry named ``ansys-hps-mcp``.
3. Set ``command`` to ``uvx`` and use the same arguments as Copilot.

**Example:**

.. code-block:: json

    {
      "mcpServers": {
        "ansys-hps-mcp": {
          "command": "uvx",
          "args": [
            "--from",
            "git+https://github.com/ansys-internal/pyhps-mcp",
            "ansys-hps-mcp"
          ],
          "trust": true
        }
      }
    }

For HPS authentication and HTTP server setup, see :doc:`authentication`.