# Copyright (C) 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
#
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""One-shot, conversational connection to an HPS server."""

from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client import Client
from ansys.hps.client.auth.api.oidc_login import load_tokens
from fastmcp.server import Context
import requests

from ansys.hps.mcp import app
from ansys.hps.mcp.auth import login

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
    url: str, access_token: str | None, refresh_token: str | None, verify: bool
) -> tuple[Client | None, str | None]:
    """Build an HPS client, returning ``(client, None)`` or ``(None, error_message)``."""
    try:
        client = Client(
            url=url,
            access_token=access_token,
            refresh_token=refresh_token,
            client_id=_CLIENT_ID,
            token_storage=_STORAGE_BACKEND,
            verify=verify,
        )
        return client, None
    except requests.exceptions.SSLError:
        return None, _certificate_message(url)
    except Exception as e:
        return None, f"Failed to connect to {url}: {e}"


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
        client, error = _try_build_client(
            url, tokens.get("access_token"), tokens.get("refresh_token"), verify
        )
        if client is not None:
            ctx.fastmcp._lifespan_result.client = client  # type: ignore[union-attr]
            return f"Connected to {client.url} as {client.username} (using saved credentials)."
        if error and "certificate" in error:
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
    except requests.exceptions.SSLError:
        return _certificate_message(url)
    except Exception as e:
        return f"OIDC login to {url} failed: {e}"

    tokens = load_tokens(storage=_STORAGE_BACKEND)
    if not tokens:
        return f"Login to {url} did not return any tokens. Please try again."

    client, error = _try_build_client(
        url, tokens.get("access_token"), tokens.get("refresh_token"), verify
    )
    if client is None:
        return error or "Failed to connect to HPS server"

    ctx.fastmcp._lifespan_result.client = client  # type: ignore[union-attr]
    return f"Connected to {client.url} as {client.username}."
