# Copyright (C) 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: MIT
#

"""Resolve HPS credentials using the authentication APIs provided by pyhps."""

from dataclasses import dataclass
import os

from ansys.hps.client.auth.api.oidc_login import browser_login, load_tokens, save_tokens


@dataclass
class HPSCredentials:
    """Credentials accepted by :class:`ansys.hps.client.Client`."""

    url: str | None = None
    username: str | None = None
    password: str | None = None
    access_token: str | None = None
    refresh_token: str | None = None
    api_key: str | None = None
    client_id: str = "rep-cli"
    client_secret: str | None = None
    token_storage: str = "keyring"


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
    """Resolve explicit, environment, and pyhps-persisted credentials.

    Explicit values take precedence over environment variables. Persisted pyhps
    tokens are used only when no explicit token or password was supplied.
    """
    resolved_url = url or os.getenv("HPS_URL")
    resolved_username = username or os.getenv("HPS_USERNAME")
    resolved_password = password or os.getenv("HPS_PASSWORD")
    resolved_access_token = access_token or os.getenv("HPS_ACCESS_TOKEN")
    resolved_refresh_token = refresh_token or os.getenv("HPS_REFRESH_TOKEN")
    resolved_api_key = api_key or os.getenv("HPS_API_KEY")
    resolved_client_secret = client_secret or os.getenv("HPS_CLIENT_SECRET")

    if not any(
        (resolved_access_token, resolved_refresh_token, resolved_password, resolved_api_key)
    ):
        tokens = load_tokens(storage=token_storage, service_name=keyring_service)
        if tokens:
            resolved_url = resolved_url or tokens.get("hps_url")
            resolved_access_token = tokens.get("access_token")
            resolved_refresh_token = tokens.get("refresh_token")

    return HPSCredentials(
        url=resolved_url,
        username=resolved_username,
        password=resolved_password,
        access_token=resolved_access_token,
        refresh_token=resolved_refresh_token,
        api_key=resolved_api_key,
        client_id=client_id,
        client_secret=resolved_client_secret,
        token_storage=token_storage,
    )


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
    """Authenticate through OIDC and persist the pyhps refresh token."""
    tokens = browser_login(
        hps_url,
        open_browser=open_browser,
        issuer=issuer,
        client_id=client_id,
        verify_ssl=verify_ssl,
    )
    save_tokens(tokens, hps_url, storage=storage, service_name=keyring_service)
