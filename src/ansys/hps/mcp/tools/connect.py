# Copyright (C) 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: Apache-2.0

#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""One-shot, conversational connection to an HPS server."""

from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client import Client
from ansys.hps.client.auth.api.oidc_login import load_tokens
from fastmcp.server import Context
import requests

from ansys.hps.mcp import app
from ansys.hps.mcp.auth import (
    API_KEY_ENV_VAR,
    HPSCredentials,
    create_hps_client,
    login,
    resolve_credentials,
)

logger = get_logger(__name__)

_STORAGE_BACKEND = "keyring"
_CLIENT_ID = "rep-cli"


def _normalize_url(url: str) -> str:
    """Strip a trailing slash so saved and requested URLs compare equal."""
    return url.rstrip("/")


def _certificate_message(url: str) -> str:
    """Build the actionable message returned when TLS verification fails."""
    return (
        f"The server at {url} presented a certificate that could not be verified. "
        "If you trust this server (for example, a local or development instance "
        f"with a self-signed certificate), call connect_to_hps(url={url!r}, "
        "insecure=True) to proceed without certificate verification."
    )


def _try_build_client(
    credentials: HPSCredentials, verify: bool
) -> tuple[Client | None, str | None]:
    """Build an HPS client, returning ``(client, None)`` or ``(None, error_message)``."""
    try:
        client = create_hps_client(credentials, verify=verify)
        return client, None
    except requests.exceptions.SSLError:
        return None, _certificate_message(credentials.url or "")
    except Exception as e:
        return None, f"Failed to connect to {credentials.url}: {e}"


def _oidc_unavailable_message(url: str) -> str:
    """Explain how to connect when the endpoint has no usable OIDC discovery."""
    return (
        f"OIDC discovery at {url} did not return JSON. This endpoint may not support OIDC. "
        f"To try API-key authentication, set {API_KEY_ENV_VAR} in the MCP server's environment "
        "and ask to connect again. Do not send the API key in chat or as a tool argument."
    )


@app.tool(tags={"core"})
def connect_to_hps(ctx: Context, url: str, insecure: bool = False) -> str:
    """Connect to an HPS server in one step.

    This is the preferred way to connect: it reuses a saved OIDC token for the
    given URL if one exists, and opens a browser for SSO login if it does not.
    There is no need to run a separate login command first.

    If the server presents a certificate that cannot be verified (for example,
    a local or development instance with a self-signed certificate), this tool
    returns a message asking you to retry with ``insecure=True`` instead of
    failing outright or requiring you to know about TLS flags in advance.

    Parameters
    ----------
    ctx : Context
        MCP request context used to store the connected HPS client.
    url : str
        Base URL of the HPS server, for example ``https://hps.example.com/hps``.
    insecure : bool
        Disable TLS certificate verification for this connection. Only use
        this after the user confirms they trust the server, typically in
        response to a certificate-verification message from a previous call.

    """
    url = _normalize_url(url)
    verify = not insecure

    tokens = load_tokens(storage=_STORAGE_BACKEND)
    has_matching_token = bool(tokens) and _normalize_url(tokens.get("hps_url") or "") == url

    if has_matching_token:
        credentials = resolve_credentials(
            url=url,
            client_id=_CLIENT_ID,
            token_storage=_STORAGE_BACKEND,
        )
        client, error = _try_build_client(
            credentials,
            verify,
        )
        if client is not None:
            ctx.fastmcp._lifespan_result.client = client
            if credentials.api_key:
                return (
                    f"Connected to {client.url} using API-key authentication from the "
                    "server environment."
                )
            return f"Connected to {client.url} as {client.username} (using saved credentials)."
        if "certificate" in (error or ""):
            return error
        logger.info("Saved credentials for %s did not work (%s); re-authenticating.", url, error)

    try:
        login(
            url,
            storage=_STORAGE_BACKEND,
            open_browser=True,
            client_id=_CLIENT_ID,
            verify_ssl=verify,
        )
    except requests.exceptions.JSONDecodeError:
        credentials = resolve_credentials(url=url, token_storage="memory")
        if not credentials.api_key:
            return _oidc_unavailable_message(url)

        client, _ = _try_build_client(credentials, verify)
        if client is None:
            return (
                f"OIDC discovery at {url} did not return JSON, and API-key authentication failed. "
                f"Check {API_KEY_ENV_VAR} and the HPS URL. The key was not logged."
            )
        ctx.fastmcp._lifespan_result.client = client
        return (
            f"Connected to {client.url} using API-key authentication from the server environment."
        )
    except requests.exceptions.SSLError:
        return _certificate_message(url)
    except Exception as e:
        return f"OIDC login to {url} failed: {e}"

    tokens = load_tokens(storage=_STORAGE_BACKEND)
    if not tokens:
        return f"Login to {url} did not return any tokens. Please try again."

    credentials = resolve_credentials(
        url=url,
        client_id=_CLIENT_ID,
        token_storage=_STORAGE_BACKEND,
    )
    client, error = _try_build_client(credentials, verify)
    if client is None:
        return error

    ctx.fastmcp._lifespan_result.client = client
    return f"Connected to {client.url} as {client.username}."
