# Copyright (C) 2026 - 2027, 2027 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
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

import os
from pathlib import Path
import tempfile

from ansys.hps.client import Client

try:
    from ansys.hps.client import HpsLite, stop_hps_lite as stop_hps_lite_instance
except ImportError:
    HpsLite = None
    stop_hps_lite_instance = None

from ansys.common.mcp.logging_config import get_logger
from ansys.hps.client.auth.api.oidc_login import load_tokens
from fastmcp.server import Context
import requests

from ansys.hps.mcp import app
from ansys.hps.mcp.auth import (
    API_KEY_ENV_VAR,
    HPSCredentials,
    build_client_code,
    create_hps_client,
    login,
    resolve_credentials,
)

logger = get_logger(__name__)

_STORAGE_BACKEND = "keyring"
_CLIENT_ID = "rep-cli"
_HPS_LITE_UNAVAILABLE_MESSAGE = "HPS-Lite requires a PyHPS client build with HPS-Lite support."
_HPS_LITE_CONNECT_AVAILABLE = HpsLite is not None
_HPS_LITE_STOP_AVAILABLE = stop_hps_lite_instance is not None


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


def _sync_python_client(
    ctx: Context, credentials: HPSCredentials | None, verify: bool | None = None
) -> None:
    """Point ``client`` in the ``execute_python_code`` session at the active connection.

    Passing ``credentials=None`` clears ``client``. Failures are logged and
    raised so a partial connection is not reported as fully successful.
    """
    session = getattr(ctx.fastmcp._lifespan_result, "python_session", None)
    if session is None or not session.is_running():
        return

    secret_path = None
    try:
        if credentials is None:
            code = "client = None"
        else:
            code = build_client_code(credentials, verify=verify)
            if credentials.api_key:
                # Hand the API key over through a private temporary file so it
                # never appears in the generated code or in logs.
                fd, secret_path = tempfile.mkstemp(prefix="pyhps-mcp-")
                with os.fdopen(fd, "w") as f:
                    f.write(credentials.api_key)
                code = (
                    "import os\n"
                    f"with open({secret_path!r}) as _pyhps_mcp_f:\n"
                    f"    os.environ[{API_KEY_ENV_VAR!r}] = _pyhps_mcp_f.read()\n"
                    f"os.remove({secret_path!r})\n"
                    f"{code}"
                )
        result = session.execute(code, timeout=60)
        if not result.get("success"):
            raise RuntimeError(f"Could not update the Python session client: {result.get('error')}")
    except Exception:
        logger.exception("Could not update the Python session client.")
        raise
    finally:
        if secret_path:
            Path(secret_path).unlink(missing_ok=True)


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


@app.tool(tags={"core"})
def connect_to_hps_lite(ctx: Context, executable_path: str) -> str:
    """Connect to the local HPS-Lite instance managed by a trusted executable.

    Uses PyHPS's ``create_hps_lite_client()`` helper, which runs HPS-Lite and
    creates an authenticated client. The API key is not returned or logged.

    Parameters
    ----------
    ctx : Context
        MCP request context used to store the connected HPS client.
    executable_path : str
        Path to the trusted HPS-Lite executable.

    """
    if HpsLite is None:
        return _HPS_LITE_UNAVAILABLE_MESSAGE

    try:
        instance = HpsLite(executable=executable_path, timeout=60).run()
    except Exception:
        return "Could not query HPS-Lite status. Check the executable path and startup logs."

    if not instance.api_key.strip():
        return "HPS-Lite did not return an API key for the running instance."

    credentials = resolve_credentials(
        url=instance.url,
        api_key=instance.api_key,
    )
    try:
        client = create_hps_client(credentials, verify=True)
    except Exception:
        return "Could not connect to HPS-Lite. Check the executable path and startup logs."

    ctx.fastmcp._lifespan_result.client = client
    _sync_python_client(ctx, credentials, verify=True)
    return f"Connected to HPS-Lite at {client.url}."


@app.tool(tags={"core"})
def stop_hps_lite(ctx: Context, executable_path: str) -> str:
    """Stop HPS-Lite using PyHPS's helper for the specified executable.

    Parameters
    ----------
    ctx : Context
        MCP request context containing the current HPS client.
    executable_path : str
        Path to the trusted HPS-Lite executable.

    """
    if stop_hps_lite_instance is None:
        return _HPS_LITE_UNAVAILABLE_MESSAGE

    try:
        stop_hps_lite_instance(executable=executable_path, timeout=30)
    except Exception:
        return "Could not stop HPS-Lite. Check the executable path and startup logs."

    ctx.fastmcp._lifespan_result.client = None
    _sync_python_client(ctx, None)
    return "Stopped HPS-Lite and disconnected the MCP client."


@app.tool(tags={"core"})
def connect_to_hps(ctx: Context, url: str, insecure: bool = False) -> str:
    """Connect to an HPS server in one step.

    This is the preferred way to connect. It reuses a saved OIDC token for the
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
        Base URL of the HPS server (for example, ``https://hps.example.com/hps``).
    insecure : bool, default: False
        Whether to disable TLS certificate verification for this connection. Only use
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
        client, error = _try_build_client(credentials, verify)
        if client is not None:
            ctx.fastmcp._lifespan_result.client = client  # type: ignore[union-attr]
            _sync_python_client(ctx, credentials, verify)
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

    credentials = resolve_credentials(
        url=url,
        client_id=_CLIENT_ID,
        token_storage=_STORAGE_BACKEND,
    )
    client, error = _try_build_client(credentials, verify)
    if client is None:
        return error or "Failed to connect to HPS server"

    ctx.fastmcp._lifespan_result.client = client  # type: ignore[union-attr]
    _sync_python_client(ctx, credentials, verify)
    return f"Connected to {client.url} as {client.username}."
