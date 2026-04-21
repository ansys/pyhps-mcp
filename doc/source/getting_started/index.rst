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

After installing the package, configure your MCP client to launch the server
with:

.. code:: text

    python -m ansys.hps.mcp

GitHub Copilot (VS Code)
^^^^^^^^^^^^^^^^^^^^^^^^^

1. Open or create ``.vscode/mcp.json`` in your workspace.
2. Add a server entry for ``pyhps-mcp``.
3. Point ``command`` to your Python executable and set ``args`` to
   ``["-m", "ansys.hps.mcp"]``.

Example:

.. code-block:: json

    {
      "servers": {
        "pyhps-mcp": {
          "type": "stdio",
          "command": "<path-to-python>",
          "args": ["-m", "ansys.hps.mcp"]
        }
      },
      "inputs": []
    }

Gemini
^^^^^^

1. Open or create ``.gemini/settings.json``.
2. Add an MCP server entry named ``pyhps-mcp``.
3. Use the same command and args as Copilot.

Example:

.. code-block:: json

    {
      "mcpServers": {
        "pyhps-mcp": {
          "command": "<path-to-python>",
          "args": ["-m", "ansys.hps.mcp"],
          "trust": true
        }
      }
    }

Verification
^^^^^^^^^^^^

After configuration, start a chat in your client and ask it to call one of
the available tools. If the product backend is still starting, retry after
a few seconds.
