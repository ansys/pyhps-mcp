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

"""Resolve HPS credentials using the authentication APIs provided by PyHPS."""

from dataclasses import dataclass
from inspect import signature
from typing import Any

from ansys.hps.client import Client
from ansys.hps.client.auth.api.oidc_login import browser_login, load_tokens, save_tokens

API_KEY_ENV_VAR = "PYHPS_MCP_API_KEY"


def _client_supports_parameter(name: str) -> bool:
    """Return whether the installed PyHPS Client declares a parameter."""
    try:
        return name in signature(Client).parameters
    except (TypeError, ValueError):
        return False


@dataclass
class HPSCredentials:
    """Credentials accepted by :class:`ansys.hps.client.Client`."""

    url: str | None = None
    username: str | None = None
    password: str | None = None
    access_token: str | None = None
    refresh_token: str | None = None
    token_metadata: dict[str, int | float] | None = None
    api_key: str | None = None
    client_id: str = "rep-cli"
    client_secret: str | None = None
    token_storage: str = "keyring"


def create_hps_client(
    credentials: HPSCredentials,
    *,
    verify: bool | str | None = None,
) -> Client:
    """Create an HPS client from resolved credentials without persisting API keys."""
    if not credentials.url:
        raise ValueError("An HPS URL is required to create a client.")

    if credentials.api_key and not _client_supports_parameter("api_key"):
        raise RuntimeError(
            "API-key authentication requires an ansys-hps-client build "
            "whose Client supports the api_key parameter."
        )

    client_kwargs: dict[str, Any] = {
        "url": credentials.url,
        "username": credentials.username,
        "password": credentials.password,
        "access_token": credentials.access_token,
        "refresh_token": credentials.refresh_token,
        "client_id": credentials.client_id,
        "client_secret": credentials.client_secret,
        "token_storage": "memory" if credentials.api_key else credentials.token_storage,
        "verify": verify,
    }
    if credentials.api_key:
        client_kwargs["api_key"] = credentials.api_key
    if credentials.token_metadata is not None and _client_supports_parameter("token_metadata"):
        client_kwargs["token_metadata"] = credentials.token_metadata

    return Client(**client_kwargs)


def resolve_credentials(
    *,
    url: str | None = None,
    username: str | None = None,
    password: str | None = None,
    access_token: str | None = None,
    refresh_token: str | None = None,
    api_key: str | None = None,
    client_id: str = "rep-cli",
    client_secret: str | None = None,
    token_storage: str = "keyring",
    keyring_service: str | None = None,
) -> HPSCredentials:
    """Resolve explicit values and saved PyHPS credentials.

    Explicit values take precedence. Persisted PyHPS tokens are used only when
    no explicit token or password was supplied.
    """
    if not any((access_token, refresh_token, password, api_key)):
        tokens = load_tokens(storage=token_storage, service_name=keyring_service)
        if tokens:
            url = url or tokens.get("hps_url")
            access_token = tokens.get("access_token")
            refresh_token = tokens.get("refresh_token")
            token_metadata = {
                name: tokens[name]
                for name in ("expires_in", "refresh_expires_in", "saved_at")
                if name in tokens
            }
        else:
            token_metadata = None
    else:
        token_metadata = None

    return HPSCredentials(
        url=url,
        username=username,
        password=password,
        access_token=access_token,
        refresh_token=refresh_token,
        token_metadata=token_metadata,
        api_key=api_key,
        client_id=client_id,
        client_secret=client_secret,
        token_storage="memory" if api_key else token_storage,
    )


def build_client_code(credentials: HPSCredentials, *, verify: bool | str | None = None) -> str:
    """Build Python source that (re)creates ``client`` in the persistent Python session.

    The API key is never embedded: the generated code reads it from the
    ``PYHPS_MCP_API_KEY`` environment variable of the session process. If the
    client cannot be created, ``client`` is set to ``None`` instead of being
    left undefined or pointing to a previous server.
    """
    lines = ["import os", "from ansys.hps.client import Client", "client = None"]
    if not credentials.url:
        lines.append('print("No HPS URL configured. client is None.")')
        return "\n".join(lines)

    parts = [f"url={credentials.url!r}"]
    for name in ("username", "password", "access_token", "refresh_token", "client_secret"):
        if value := getattr(credentials, name):
            parts.append(f"{name}={value!r}")
    if credentials.api_key:
        parts.append(f"api_key=os.environ.get({API_KEY_ENV_VAR!r})")
    if credentials.token_metadata:
        parts.append(f"token_metadata={credentials.token_metadata!r}")
    parts.append(f"client_id={credentials.client_id!r}")
    token_storage = "memory" if credentials.api_key else credentials.token_storage
    parts.append(f"token_storage={token_storage!r}")
    if verify is not None:
        parts.append(f"verify={verify!r}")

    lines += [
        "try:",
        f"    client = Client({', '.join(parts)})",
        '    print(f"HPS client connected to {client.url} as {client.username}")',
        "except Exception as _pyhps_mcp_error:",
        '    print(f"HPS client could not be created: {_pyhps_mcp_error}")',
        "    raise",
    ]
    return "\n".join(lines)


def login(
    hps_url: str,
    *,
    storage: str = "keyring",
    keyring_service: str | None = None,
    open_browser: bool = True,
    issuer: str | None = None,
    client_id: str = "rep-cli",
    verify_ssl: bool | str = True,
) -> None:
    """Authenticate through OIDC and persist the PyHPS refresh token."""
    tokens = browser_login(
        hps_url,
        open_browser=open_browser,
        issuer=issuer,
        client_id=client_id,
        verify_ssl=verify_ssl,
    )
    save_tokens(tokens, hps_url, storage=storage, service_name=keyring_service)
