Authentication
==============

This page describes how to connect PyHPS MCP to an HPS deployment and how to
configure OIDC or API-key authentication.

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

API-key authentication for non-OIDC deployments
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

If the HPS endpoint does not provide OIDC discovery, ``connect_to_hps`` reports
that discovery returned a non-JSON response. Configure the API key in the MCP
server's environment as ``PYHPS_MCP_API_KEY`` and ask to connect again. The tool
then retries with API-key authentication. The key is not sent in a tool call or
written to token storage.

For a VS Code stdio server, use a password input in ``.vscode/mcp.json`` so VS
Code prompts for the key without storing it in the file:

.. code-block:: json

    {
      "inputs": [
        {
          "type": "promptString",
          "id": "hps-api-key",
          "description": "HPS API key",
          "password": true
        }
      ],
      "servers": {
        "pyhps-mcp": {
          "type": "stdio",
          "command": "uvx",
          "args": [
            "--from",
            "git+https://github.com/ansys-internal/pyhps-mcp",
            "pyhps-mcp"
          ],
          "env": {
            "PYHPS_MCP_API_KEY": "${input:hps-api-key}"
          }
        }
      }
    }

For a VS Code HTTP MCP server, configure the key as a request header using the
password input above:

.. code-block:: json

    {
      "type": "http",
      "url": "http://127.0.0.1:8080/mcp",
      "headers": {
        "X-HPS-API-Key": "${input:hps-api-key}"
      }
    }

VS Code prompts for the key and sends it in the HTTP request header when
``connect_to_hps`` is called. The server does not persist the key; it remains in
the connected client's memory until the server stops. This is intended for a
local, single-user MCP server; the connected HPS client is shared by the server
process, so do not expose this server to other users. For other HTTP MCP clients,
set ``PYHPS_MCP_API_KEY`` in the environment that launches the server.
Do not put the key in chat, an MCP tool argument, a committed configuration
file, or a command-line argument.

Manual OIDC login
-----------------

The command-line tool provides a login command when you want to authenticate
before starting the server, automate setup, or use a client without the
``connect_to_hps`` tool.

OIDC browser login
^^^^^^^^^^^^^^^^^^

Authentication is performed once before the MCP server starts. The login
command opens a browser for the OIDC authorization-code and PKCE flow; complete
SSO in the browser, and PyHPS stores the refresh token.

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

For environments without a usable keyring, run the login command with PyHPS's
encrypted or permission-protected disk backend:

.. code:: bash

  python -m ansys.hps.mcp login --url https://hps.example.com/hps --storage disk

Alternatively, ask Copilot:

.. code:: text

    Run the PyHPS MCP OIDC login command for https://hps.example.com/hps using
    the disk backend. Wait for me to complete SSO in the browser. Do not ask
    me to provide or paste my password or tokens.

The disk location is managed by PyHPS (``%USERPROFILE%\\.ansys\\hps`` on
Windows and ``~/.ansys/hps`` on Unix-like systems). To use a non-default OIDC
issuer or client, include the appropriate ``--issuer`` or ``--client-id``
option.

Automation and compatibility
^^^^^^^^^^^^^^^^^^^^^^^^^^^^

For automation and non-OIDC deployments, the server accepts explicit
``--username``/``--password``, ``--access-token``, ``--refresh-token``,
``--api-key``, and ``--client-secret`` options. Supply these values through
the execution environment's secret-management mechanism; do not commit them to
an MCP configuration file.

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