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
---------------------------------

After installing the package, configure your MCP client to launch the server.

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

Authenticate with HPS
---------------------

OIDC browser login
^^^^^^^^^^^^^^^^^^

The recommended first-time setup is an OIDC browser login. In GitHub Copilot
Chat, use a prompt such as:

.. code:: text

  Help me authenticate with HPS at https://hps.example.com/hps using the
  keyring backend. Replace the URL with my HPS deployment URL if needed.
  Open the browser-based OIDC login and wait for me to complete SSO. Do not
  ask me to provide or paste my password or tokens.

Copilot can run the one-time login command for you with the selected backend.
The login opens the HPS sign-in page and uses authorization code + PKCE.
PyHPS stores only the refresh-token data, never the password. ``keyring`` is
the default storage backend and uses the operating system credential manager
(Windows Credential Manager, macOS Keychain, or Linux Secret Service).

For a local HPS server with a development certificate, use a prompt such as:

.. code:: text

  Help me authenticate with local HPS at https://localhost:8443/hps using
  the keyring backend. This is a development server with a self-signed
  certificate, so use the insecure TLS option. Open the browser-based OIDC
  login and wait for me to complete SSO.

Alternative token storage
^^^^^^^^^^^^^^^^^^^^^^^^^

For environments without a usable keyring, ask Copilot to use pyhps's
encrypted or permission-protected disk backend:

.. code:: text

  Help me authenticate with HPS at https://hps.example.com/hps using the
  disk backend. Open the browser-based OIDC login and wait for me to
  complete SSO. Do not ask me to provide or paste my password or tokens.

The disk location is managed by pyhps (``%USERPROFILE%\\.ansys\\hps`` on
Windows and ``~/.ansys/hps`` on Unix-like systems). To use a non-default OIDC
issuer or client, ask Copilot to include the appropriate ``--issuer`` or
``--client-id`` option.

Automation and compatibility
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

The following inputs remain available for automation and non-OIDC deployments:
``--username``/``--password``, ``--access-token``, ``--refresh-token``,
``--api-key``, ``--client-secret``, and the corresponding ``HPS_*`` environment
variables. Explicit command-line values take precedence over environment
variables, which take precedence over saved pyhps tokens.

Verification
------------

After configuration, start a chat in your client and ask it to call one of
the available tools. If the product backend is still starting, retry after
a few seconds.

Use HPS with prompts
--------------------

After login, the server loads the saved token and lets the pyhps client refresh
it as needed. You can work with HPS by describing the task in natural language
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
