# Copyright (C) 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: MIT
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

"""HPS authentication tools.

Provides ``reconnect`` to replace the live HPS client using tokens obtained
by the OIDC device-authorization flow (``oidc_login.py``).
"""

import json
import time
from pathlib import Path
from typing import Optional

from ansys.hps.client import Client
from fastmcp.server import Context

from ansys.hps.mcp import app
from ansys.hps.mcp.tools._utils import get_client

TOKEN_FILE = Path.home() / ".ansys" / "hps_tokens.json"
CLIENT_ID = "rep-cli"
REALM = "rep"


def _token_endpoint(hps_url: str) -> str:
    """Fetch the token endpoint URL from Keycloak's discovery document."""
    import requests

    discovery_url = (
        f"{hps_url.rstrip('/')}/auth/realms/{REALM}/.well-known/openid-configuration"
    )
    r = requests.get(discovery_url, verify=False, timeout=10)
    r.raise_for_status()
    return r.json()["token_endpoint"]


def _refresh_access_token(hps_url: str, refresh_token: str) -> dict:
    """Use the refresh token to obtain a new access token from Keycloak.

    Parameters
    ----------
    hps_url:
        HPS server base URL.
    refresh_token:
        A valid Keycloak refresh token.

    Returns
    -------
    dict
        New token response from Keycloak.

    """
    import requests

    token_url = _token_endpoint(hps_url)
    resp = requests.post(
        token_url,
        data={
            "client_id": CLIENT_ID,
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        },
        verify=False,
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


def _load_tokens(token_file: Path = TOKEN_FILE) -> Optional[dict]:
    """Load tokens from the JSON file written by ``oidc_login.py``.

    Returns
    -------
    dict or None
        Parsed token dict, or ``None`` if the file does not exist.

    """
    if not token_file.exists():
        return None
    return json.loads(token_file.read_text(encoding="utf-8"))


@app.tool(tags={"core", "status"})
def reconnect(ctx: Context, url: Optional[str] = None) -> str:
    """Reconnect to HPS using a saved OIDC token.

    Reads the token saved by ``oidc_login.py`` from ``~/.ansys/hps_tokens.json``.
    If the access token has expired, it is refreshed automatically using the
    stored refresh token.  The live HPS client held by the MCP server is
    replaced with the new authenticated client.

    Run ``oidc_login.py`` first to obtain tokens::

        uv run python oidc_login.py --url https://<host>:8443/hps

    Parameters
    ----------
    url:
        Override the HPS server URL.  If omitted the URL from the saved
        token file is used.

    """
    tokens = _load_tokens()
    if tokens is None:
        return (
            f"No token file found at {TOKEN_FILE}.\n"
            "Run `oidc_login.py --url <hps_url>` first to authenticate via browser."
        )

    hps_url = url or tokens.get("hps_url")
    if not hps_url:
        return "No HPS URL in token file and none provided. Pass `url=` explicitly."

    access_token: Optional[str] = tokens.get("access_token")
    refresh_token: Optional[str] = tokens.get("refresh_token")
    saved_at: float = tokens.get("saved_at", 0.0)
    expires_in: int = tokens.get("expires_in", 300)
    refresh_expires_in: int = tokens.get("refresh_expires_in", 1800)

    now = time.time()
    token_age = now - saved_at

    # Refresh the access token if it has expired (with a 30 s safety margin)
    if token_age >= (expires_in - 30):
        if not refresh_token:
            return (
                "Access token expired and no refresh token available.\n"
                "Run `oidc_login.py` again to re-authenticate."
            )
        if token_age >= (refresh_expires_in - 30):
            return (
                "Both access and refresh tokens have expired.\n"
                "Run `oidc_login.py` again to re-authenticate."
            )
        try:
            new_tokens = _refresh_access_token(hps_url, refresh_token)
        except Exception as e:
            return f"Failed to refresh token: {e}\nRun `oidc_login.py` again."

        access_token = new_tokens["access_token"]
        refresh_token = new_tokens.get("refresh_token", refresh_token)

        # Persist the refreshed tokens
        updated = {
            **tokens,
            "hps_url": hps_url,
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_in": new_tokens.get("expires_in", expires_in),
            "refresh_expires_in": new_tokens.get("refresh_expires_in", refresh_expires_in),
            "saved_at": now,
        }
        TOKEN_FILE.write_text(json.dumps(updated, indent=2), encoding="utf-8")

    try:
        new_client = Client(
            url=hps_url,
            access_token=access_token,
            refresh_token=refresh_token,
            verify=False,
        )
    except Exception as e:
        return f"Failed to create HPS client with saved token: {e}"

    # Replace the live client on the server context
    ctx.fastmcp._lifespan_result.client = new_client

    username = getattr(new_client, "username", "unknown")
    return (
        f"Reconnected to {hps_url} as {username} using OIDC token.\n"
        f"Token age: {int(token_age)}s / {expires_in}s"
    )


@app.tool(tags={"core", "status"})
def refresh_token(ctx: Context, url: Optional[str] = None) -> str:
    """Refresh the HPS access token using the stored refresh token (no browser needed).

    Uses the refresh token saved by ``oidc_login.py`` to silently obtain a new
    access token from Keycloak.  The updated tokens are persisted to disk and the
    live HPS client is replaced.  Call this proactively to avoid expiry interruptions
    — typically every 20-25 minutes when the access token lifetime is 1500s.

    Returns a status message including the new token expiry times so you know
    when to call it again.

    Parameters
    ----------
    url:
        Override the HPS server URL.  If omitted the URL from the saved token
        file is used.

    """
    tokens = _load_tokens()
    if tokens is None:
        return (
            f"No token file found at {TOKEN_FILE}.\n"
            "Run `oidc_login.py --url <hps_url>` first to authenticate via browser."
        )

    hps_url = url or tokens.get("hps_url")
    if not hps_url:
        return "No HPS URL in token file and none provided. Pass `url=` explicitly."

    refresh_tok: Optional[str] = tokens.get("refresh_token")
    if not refresh_tok:
        return (
            "No refresh token stored. Run `oidc_login.py` once to obtain one, "
            "then call this tool to stay authenticated silently."
        )

    saved_at: float = tokens.get("saved_at", 0.0)
    refresh_expires_in: int = tokens.get("refresh_expires_in", 1800)
    now = time.time()
    refresh_age = now - saved_at

    if refresh_age >= (refresh_expires_in - 30):
        return (
            "Refresh token has also expired — a browser login is required.\n"
            "Run `oidc_login.py --url <hps_url>` to re-authenticate."
        )

    try:
        new_tokens = _refresh_access_token(hps_url, refresh_tok)
    except Exception as e:
        return (
            f"Token refresh failed: {e}\n"
            "Run `oidc_login.py` to re-authenticate via browser."
        )

    access_token = new_tokens["access_token"]
    new_refresh = new_tokens.get("refresh_token", refresh_tok)
    new_expires_in: int = new_tokens.get("expires_in", 300)
    new_refresh_expires_in: int = new_tokens.get("refresh_expires_in", refresh_expires_in)

    updated = {
        **tokens,
        "hps_url": hps_url,
        "access_token": access_token,
        "refresh_token": new_refresh,
        "expires_in": new_expires_in,
        "refresh_expires_in": new_refresh_expires_in,
        "saved_at": now,
    }
    TOKEN_FILE.write_text(json.dumps(updated, indent=2), encoding="utf-8")

    try:
        new_client = Client(
            url=hps_url,
            access_token=access_token,
            refresh_token=new_refresh,
            verify=False,
        )
    except Exception as e:
        return f"Tokens refreshed and saved, but failed to rebuild HPS client: {e}"

    ctx.fastmcp._lifespan_result.client = new_client

    access_valid_until = int(new_expires_in)
    refresh_valid_until = int(new_refresh_expires_in)
    return (
        f"Token refreshed successfully (no browser required).\n"
        f"Access token valid for {access_valid_until}s "
        f"(call refresh_token again in ~{max(access_valid_until - 60, 60)}s).\n"
        f"Refresh token valid for {refresh_valid_until}s.\n"
        f"Tokens saved to {TOKEN_FILE}."
    )
