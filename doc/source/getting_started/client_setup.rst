Client setup
============

Configure an MCP-capable client to launch PyHPS MCP over stdio. The no-clone
setup uses ``uvx``, included with the `uv <https://docs.astral.sh/uv/>`_ tool.
Install uv if it is not already available:

.. code-block:: powershell

  winget install --id=astral-sh.uv -e

Alternatively, install it with PowerShell:

.. code-block:: powershell

  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

Restart the terminal and verify that ``uvx --version`` works. The command to
launch PyHPS MCP from GitHub is:

.. code:: text

    uvx --from git+https://github.com/ansys-internal/pyhps-mcp ansys-hps-mcp

GitHub Copilot (VS Code)
------------------------

1. Open or create ``.vscode/mcp.json`` in your workspace.
2. Add a server entry for ``ansys-hps-mcp`` using ``uvx`` and these arguments:

  .. code-block:: text

    ["--from", "git+https://github.com/ansys-internal/pyhps-mcp", "ansys-hps-mcp"]

Example:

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
2. Add an MCP server entry named ``ansys-hps-mcp`` using ``uvx``.

Example:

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

For HPS authentication and HTTP-server setup, see :doc:`authentication`.