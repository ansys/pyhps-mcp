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

Connect to HPS from chat
------------------------

Once the MCP server is connected to your client, ask the assistant to connect
to your HPS deployment:

.. code:: text

  Connect me to https://hps.example.com/hps

The ``connect_to_hps`` tool reuses a saved keyring token for that HPS URL. If
there is no saved token, it opens the browser for OIDC sign-in and saves the
refresh token in the keyring. You do not need to run a separate login command
first.

For a local or development deployment, use the normal prompt first. If the
certificate cannot be verified, the assistant explains the problem and asks
you to confirm before retrying with certificate verification turned off:

.. code:: text

  Connect me to https://localhost:8443/hps

Only confirm insecure TLS for a server you trust, such as a local development
instance with a self-signed certificate.

Manual OIDC login
-----------------

The command-line tool provides a login command when you want to authenticate before
starting the server, automate the setup, or use a client without the
``connect_to_hps`` tool.

OIDC browser login
^^^^^^^^^^^^^^^^^^

Authentication is performed once before the MCP server starts. The login command
opens a browser for the OIDC authorization-code and
PKCE flow; you complete SSO in the browser, and pyhps stores the refresh token.

Run the login command directly, replacing the example URL with your HPS
deployment URL:

.. code:: bash

  python -m ansys.hps.mcp login --url https://hps.example.com/hps --storage keyring

For a local HPS deployment that uses a self-signed certificate, turn off TLS
verification explicitly for the login command:

.. code:: bash

  python -m ansys.hps.mcp login --url https://localhost:8443/hps --storage keyring --insecure

The ``keyring`` backend uses the operating system credential manager (Windows
Credential Manager, macOS Keychain, or Linux Secret Service). PyHPS stores
refresh-token data, never the password, and the MCP server loads the saved
credentials on startup.

As an optional convenience, GitHub Copilot can run the login command for you
if it has permission to run terminal commands. For example, ask Copilot:

.. code:: text

  Run the PyHPS MCP OIDC login command for
  https://hps.example.com/hps using the keyring backend. Wait for me to
  complete SSO in the browser. Do not ask me to provide or paste my password
  or tokens.

The prompt is only an instruction to Copilot to launch the login command. It is
not an MCP tool, and the user must still complete the browser sign-in.

Alternative token storage
^^^^^^^^^^^^^^^^^^^^^^^^^

For environments without a usable keyring, run the login command with pyhps's
encrypted or permission-protected disk backend:

.. code:: bash

  python -m ansys.hps.mcp login --url https://hps.example.com/hps --storage disk

Alternatively, ask Copilot:

.. code:: text

    Run the PyHPS MCP OIDC login command for https://hps.example.com/hps using
    the disk backend. Wait for me to complete SSO in the browser. Do not ask
    me to provide or paste my password or tokens.

The disk location is managed by pyhps (``%USERPROFILE%\\.ansys\\hps`` on
Windows and ``~/.ansys/hps`` on Unix-like systems). To use a non-default OIDC
issuer or client, ask Copilot to include the appropriate ``--issuer`` or
``--client-id`` option.

Automation and compatibility
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

For automation and non-OIDC deployments, the server accepts explicit
``--username``/``--password``, ``--access-token``, ``--refresh-token``,
``--api-key``, and ``--client-secret`` options. These values should be
provided through the execution environment's secret-management mechanism;
do not commit them to an MCP configuration file.

.. _getting_started_http:

HTTP server
-----------

To run PyHPS MCP as a local HTTP server with saved credentials, complete OIDC
login first. Then start the server. The saved keyring token supplies the HPS
URL and credentials:

.. code:: bash

  python -m ansys.hps.mcp run --transport http --http-host 127.0.0.1 --http-port 8080 --token-storage keyring

Configure the client to connect to:

.. code:: text

  http://127.0.0.1:8080/mcp

The HTTP server must remain running while the client uses it. The HPS URL and
the MCP URL are separate: the former identifies the HPS backend, while the
latter identifies the local MCP server. Use ``/sse`` only with the ``sse``
transport; the ``http`` transport uses ``/mcp``.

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
