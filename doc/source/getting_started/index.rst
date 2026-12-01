.. _ref_getting_started:

Getting started
===============

This section describes how to install PyHPS MCP in user mode.
If you are interested in contributing to PyHPS MCP, see
:ref:`contribute` for information on installing in developer mode.

.. toctree::
  :hidden:

  authentication

Installation
------------

To use `pip <https://pypi.org/project/pip/>`_ to install PyHPS MCP,
run this command:

.. code:: bash

    pip install pyhps-mcp

PyHPS (``ansys-hps-client``) is installed automatically as a dependency; you do
not need to install or select a PyHPS version separately. Optional features can
depend on the APIs exposed by the installed PyHPS build.

Alternatively, to install the latest version from this library's
`GitHub repository <https://github.com/ansys-internal/pyhps-mcp/>`_,
run these commands:

.. code:: bash

    git clone https://github.com/ansys-internal/pyhps-mcp
    cd pyhps-mcp
    pip install .

Client setup (Copilot and Gemini)
---------------------------------

After configuring your MCP client, start PyHPS MCP over stdio or as a local
HTTP server. The server can start before HPS authentication; see
:ref:`getting_started_http` for that workflow.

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
environment. Configure your MCP client to use ``uvx`` and retrieve the server
from GitHub:

.. code:: text

    uvx --from git+https://github.com/ansys-internal/pyhps-mcp pyhps-mcp

GitHub Copilot (VS Code)
^^^^^^^^^^^^^^^^^^^^^^^^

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

Authentication
--------------

For connection workflows, OIDC and API-key authentication, and token-storage
options, see :doc:`authentication`.


Verification
------------

After configuration, start a chat in your client and ask it to call one of
the available tools. If the product backend is still starting, retry after
a few seconds.

Use HPS with prompts
--------------------

After connection, the server loads the saved token and lets the pyhps client
refresh it as needed. You can work with HPS by describing the task in natural language
instead of writing authentication or HPS client code. For example, ask your
MCP client:

* ``Check whether I am connected to HPS and show the authenticated user.``
* ``Explain which HPS projects and tools are available to me.``
* ``Help me find the project I should use for this analysis.``
* ``Show me how to submit a job for this project, but do not run it yet.``

The assistant can guide you through the next steps and use the available HPS
tools once the server is authenticated. It cannot enter your SSO credentials
or approve the browser login on your behalf; complete that one-time sign-in in
the browser opened by the login flow.
