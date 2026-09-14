.. _ref_getting_started:

Getting started
===============

This section describes how to install PyHPS MCP in user mode.
If you are interested in contributing to PyHPS MCP, see
:ref:`contribute` for information on installing in developer mode.

Installation
------------

To use `pip <https://pypi.org/project/pip/>`_ to install PyHPS MCP,
run this command:

.. code:: bash

    pip install pyhps-mcp

Alternatively, to install the latest version from this library's
`GitHub repository <https://github.com/ansys-internal/pyhps-mcp/>`_,
run these commands:

.. code:: bash

    git clone https://github.com/ansys-internal/pyhps-mcp
    cd pyhps-mcp
    pip install .

Client setup (Copilot and Gemini)
----------------------------------

The no-clone setup uses ``uvx``, which is included with the `uv
<https://docs.astral.sh/uv/>`_ tool. Install uv first if it is not already
available:

.. code-block:: powershell

  winget install --id=astral-sh.uv -e

Alternatively, install it with PowerShell:

.. code-block:: powershell

  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

Restart the terminal after installation and verify that ``uvx --version``
works. You can then launch PyHPS MCP without installing it into a virtual
environment.
Configure your MCP client to use ``uvx`` and retrieve the server from GitHub:

.. code:: text

    uvx --from git+https://github.com/ansys-internal/pyhps-mcp pyhps-mcp

GitHub Copilot (VS Code)
^^^^^^^^^^^^^^^^^^^^^^^^^

1. Open or create ``.vscode/mcp.json`` in your workspace.
2. Add a server entry for ``pyhps-mcp``.
3. Set ``command`` to ``uvx`` and use these arguments:

  .. code-block:: text

    ["--from", "git+https://github.com/ansys-internal/pyhps-mcp", "pyhps-mcp"]

Example:

.. code-block:: json

    {
      "servers": {
        "pyhps-mcp": {
          "type": "stdio",
          "command": "uvx",
          "args": [
            "--from",
            "git+https://github.com/ansys-internal/pyhps-mcp",
            "pyhps-mcp"
          ]
        }
      },
      "inputs": []
    }

Gemini
^^^^^^

1. Open or create ``.gemini/settings.json``.
2. Add an MCP server entry named ``pyhps-mcp``.
3. Use ``uvx`` with the same arguments as Copilot.

Example:

.. code-block:: json

    {
      "mcpServers": {
        "pyhps-mcp": {
          "command": "uvx",
          "args": [
            "--from",
            "git+https://github.com/ansys-internal/pyhps-mcp",
            "pyhps-mcp"
          ],
          "trust": true
        }
      }
    }

Verification
^^^^^^^^^^^^

After configuration, start a chat in your client and ask it to call one of
the available tools. If the product backend is still starting, retry after
a few seconds.
