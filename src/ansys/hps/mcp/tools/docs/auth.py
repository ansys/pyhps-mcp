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

"""Authentication and token management guide."""

AUTH_TEXT = r"""
# Authentication and Token Management

## Overview

HPS uses Keycloak OIDC for authentication.  The MCP server exposes two tools
that handle the full token lifecycle so you never need to leave the AI session
to re-authenticate:

| Tool | When to use |
|------|-------------|
| `reconnect` | After a cold start or when the server has no live client |
| `refresh_token` | Proactively every ~20 min to stay authenticated silently |

Token lifetimes on a default HPS deployment:

| Token | Lifetime |
|-------|----------|
| Access token | 1500 s (~25 min) |
| Refresh token | 1800 s (~30 min) |

---

## First Login (browser required once)

Run the OIDC helper from the project root.  A browser window opens for SSO:

```bash
uv run python oidc_login.py --url https://<host>:8443/hps
```

Tokens are saved to ``~/.ansys/hps_tokens.json``.  You only need to do this
when both the access **and** refresh tokens have expired (i.e. after ~30 min
of inactivity).

---

## Reconnecting After a Restart

Use `reconnect` when the MCP server starts fresh or the current client is
disconnected.  It reads the saved token file, refreshes the access token if
needed, and rebuilds the live HPS client:

```python
reconnect()                          # uses URL stored in token file
reconnect(url="https://host:8443/hps")  # override URL
```

`reconnect` will:
1. Load ``~/.ansys/hps_tokens.json``.
2. Refresh the access token silently if it has expired (using the refresh token).
3. Return an error message (not raise) if both tokens are expired — guiding
   you to run ``oidc_login.py``.

---

## Staying Authenticated Without a Browser

While a long job is running call `refresh_token` every ~20 minutes:

```python
refresh_token()
```

This silently exchanges the stored refresh token for a new access token,
persists the result to disk (so local scripts also benefit), and replaces the
live HPS client — all without opening a browser.

The return message tells you the new expiry so you know when to call it again:

```
Token refreshed successfully (no browser required).
Access token valid for 1500s (call refresh_token again in ~1440s).
Refresh token valid for 1800s.
Tokens saved to C:\Users\...\hps_tokens.json
```

---

## Token File Format

``~/.ansys/hps_tokens.json`` stores:

```json
{
  "hps_url": "https://host:8443/hps",
  "access_token": "<jwt>",
  "refresh_token": "<jwt>",
  "expires_in": 1500,
  "refresh_expires_in": 1800,
  "saved_at": 1718612345.0
}
```

The ``saved_at`` field is a Unix timestamp written by the MCP tools and by
``oidc_login.py``.  Both `reconnect` and `refresh_token` use it to decide
whether a refresh is needed.

---

## Recommended Pattern for Long Sessions

```
Session start
  └─ oidc_login.py  (browser, one-time per 30 min inactivity window)
        │
        ├─ reconnect()             ← attach MCP server to HPS
        │
        ├─ ... do work ...
        │
        ├─ refresh_token()         ← ~20 min later, no browser
        │
        ├─ ... continue work ...
        │
        └─ refresh_token()         ← repeat as needed
```

---

## Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| `invalid_grant` from `refresh_token` | Refresh token expired (>30 min idle) | Run `oidc_login.py` again |
| `reconnect` returns "No token file" | First run or file deleted | Run `oidc_login.py` |
| API calls fail after `refresh_token` succeeds | Clock skew >30 s between client and server | Sync system clock |
| `refresh_token` succeeds but local scripts still fail | Scripts read the file; ensure they re-read on each call | Check token file path |
"""
