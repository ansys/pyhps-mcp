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

"""Tests for pyhps authentication integration."""

from unittest.mock import patch

import pytest

from ansys.hps.mcp.auth import HPSCredentials, create_hps_client, login, resolve_credentials


def test_resolve_credentials_uses_pyhps_tokens_when_no_explicit_credentials():
    """Load the URL and refresh token from pyhps storage."""
    tokens = {
        "hps_url": "https://hps.example/hps",
        "refresh_token": "refresh",
        "expires_in": 3600,
        "refresh_expires_in": 1800,
        "saved_at": 1234.5,
    }

    with patch("ansys.hps.mcp.auth.load_tokens", return_value=tokens) as load:
        credentials = resolve_credentials()

    assert credentials.url == tokens["hps_url"]
    assert credentials.refresh_token == tokens["refresh_token"]
    assert credentials.token_metadata == {
        "expires_in": 3600,
        "refresh_expires_in": 1800,
        "saved_at": 1234.5,
    }
    load.assert_called_once_with(storage="keyring", service_name=None)


def test_resolve_credentials_explicit_values_override_pyhps_tokens():
    """Keep explicit credentials available for automation and compatibility."""
    with patch(
        "ansys.hps.mcp.auth.load_tokens",
        return_value={"hps_url": "https://stored.example/hps", "refresh_token": "stored"},
    ):
        credentials = resolve_credentials(
            url="https://explicit.example/hps",
            username="user",
            password="password",
        )

    assert credentials.url == "https://explicit.example/hps"
    assert credentials.username == "user"
    assert credentials.password == "password"
    assert credentials.refresh_token is None


def test_login_uses_pyhps_oidc_and_persists_tokens():
    """Delegate browser login and token persistence to pyhps."""
    tokens = {"access_token": "access", "refresh_token": "refresh"}
    with (
        patch("ansys.hps.mcp.auth.browser_login", return_value=tokens) as browser,
        patch("ansys.hps.mcp.auth.save_tokens") as save,
    ):
        login(
            "https://hps.example/hps",
            storage="disk",
            keyring_service="custom",
            open_browser=False,
            issuer="https://issuer.example/realms/rep",
            client_id="client",
            verify_ssl=False,
        )

    browser.assert_called_once_with(
        "https://hps.example/hps",
        open_browser=False,
        issuer="https://issuer.example/realms/rep",
        client_id="client",
        verify_ssl=False,
    )
    save.assert_called_once_with(
        tokens,
        "https://hps.example/hps",
        storage="disk",
        service_name="custom",
    )


def test_create_hps_client_omits_unsupported_token_metadata(monkeypatch):
    class LegacyClient:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    monkeypatch.setattr("ansys.hps.mcp.auth.Client", LegacyClient)

    client = create_hps_client(
        HPSCredentials(
            url="https://hps.example/hps",
            access_token="access-token",
            token_metadata={"expires_in": 3600},
        )
    )

    assert "token_metadata" not in client.kwargs


def test_create_hps_client_rejects_api_key_when_unsupported(monkeypatch):
    class LegacyClient:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    monkeypatch.setattr("ansys.hps.mcp.auth.Client", LegacyClient)

    with pytest.raises(RuntimeError, match="API-key authentication requires"):
        create_hps_client(HPSCredentials(url="https://hps.example/hps", api_key="api-key"))
