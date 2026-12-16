.. _ref_getting_started:

Getting started
===============

Install and configure PyHPS-MCP, connect it to HPS, and run your first workflow.

.. grid:: 1 2 2 2
  :gutter: 2

  .. grid-item-card:: Installation :material-regular:`download`
    :padding: 2 2 2 2
    :link: installation
    :link-type: doc

    Install PyHPS-MCP with pip or from the source repository.

  .. grid-item-card:: Client setup :material-regular:`settings`
    :padding: 2 2 2 2
    :link: client_setup
    :link-type: doc

    Configure GitHub Copilot in VS Code or Gemini to launch PyHPS-MCP.

  .. grid-item-card:: Authentication :material-regular:`key`
    :padding: 2 2 2 2
    :link: authentication
    :link-type: doc

    Connect with OIDC or API key authentication and manage token storage.

  .. grid-item-card:: Quick start :material-regular:`play_arrow`
    :padding: 2 2 2 2
    :link: quick_start
    :link-type: doc

    Verify the connection and try common HPS prompts.

.. toctree::
  :hidden:

  installation
  client_setup
  authentication
  quick_start

Installation
------------

To use `pip <https://pypi.org/project/pip/>`_ to install PyHPS-MCP,
run this command:

.. code:: bash

    pip install pyhps-mcp

The installer adds PyHPS (``ansys-hps-client``) as a dependency. You do not
need to install or select a PyHPS version separately. Optional features can
depend on the APIs exposed by your installed PyHPS build.

Alternatively, to install the latest version from this library's
`GitHub repository <https://github.com/ansys-internal/pyhps-mcp/>`_,
run these commands:

.. code:: bash

    git clone https://github.com/ansys-internal/pyhps-mcp
    cd pyhps-mcp
    pip install .

Client setup (Copilot and Gemini)
---------------------------------

After you configure your MCP client, start PyHPS-MCP over STDIO or as a local
HTTP server. You can start the server before HPS authentication. See
:ref:`getting_started_http` for that workflow.

The no-clone setup uses ``uvx``, which is included with `uv
<https://docs.astral.sh/uv/>`_. Install uv first if it is not already
available:

.. code-block:: powershell

  winget install --id=astral-sh.uv -e

Alternatively, install it with PowerShell:

.. code-block:: powershell

  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

Restart your terminal after installation and verify that ``uvx --version``
runs successfully. You can then launch PyHPS-MCP without installing it in a
virtual environment. Configure your MCP client to use ``uvx`` and retrieve the server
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

**Example:**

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

**Example:**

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

See :doc:`authentication` for connection workflows, OIDC and API key
authentication, and token-storage options.


Verification
------------

After you configure your client, start a chat and ask it to call one of
the available tools. If the product backend is still starting, retry after
a few seconds.

Use HPS with prompts
--------------------

After you connect, the server loads the saved token and lets the PyHPS client
refresh it as needed. You can work with HPS by describing your task in natural language
instead of writing authentication or HPS client code. For example, you might ask your
MCP client:

* ``Check whether I am connected to HPS and show the authenticated user.``
* ``Explain which HPS projects and tools are available to me.``
* ``Help me find the project I should use for this analysis.``
* ``Show me how to submit a job for this project, but do not run it yet.``

The assistant can guide you through the next steps and use available HPS
tools after authentication completes. It cannot enter your SSO credentials
or approve the browser login on your behalf. Complete that one-time sign-in in
the browser opened by the login flow.
