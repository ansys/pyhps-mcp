"""Agent-facing tools for interacting with monitor REST and WebSocket APIs."""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any


@dataclass
class MonitorClient:
    """Client for monitor query interfaces.

    Attributes:
        base_url: Base URL for REST endpoints (for example ``http://localhost:1089``).
        token: Optional JWT token used for authenticated REST/WebSocket requests.
        timeout_seconds: Timeout used for network operations.

    Methods:
        get_build_info: Fetch build metadata from the REST API.
        query_logs: Query log messages via REST filters.
        send_ws_command: Send a command payload to the WebSocket topics endpoint.
    """

    base_url: str
    token: str | None = None
    timeout_seconds: float = 10.0

    def _auth_headers(self) -> dict[str, str]:
        if not self.token:
            return {}
        return {"Authorization": "Bearer " + self.token}

    def get_build_info(self) -> dict[str, Any]:
        url = f"{self.base_url.rstrip('/')}/dcs/monitor/api/"
        req = urllib.request.Request(url, headers=self._auth_headers(), method="GET")
        with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def query_logs(self, filters: dict[str, Any] | None = None) -> dict[str, Any]:
        filters = filters or {}
        params: dict[str, str] = {}
        for key, value in filters.items():
            if isinstance(value, list):
                params[key] = ",".join(str(v) for v in value)
            else:
                params[key] = str(value)

        query = urllib.parse.urlencode(params)
        url = f"{self.base_url.rstrip('/')}/dcs/monitor/api/log"
        if query:
            url = f"{url}?{query}"

        req = urllib.request.Request(url, headers=self._auth_headers(), method="GET")
        with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def send_ws_command(
        self, ws_url: str, command: dict[str, Any], max_messages: int = 1
    ) -> list[dict[str, Any]]:
        try:
            from websocket import create_connection
        except ImportError as exc:  # pragma: no cover - runtime dependency guard
            raise RuntimeError(
                "websocket-client is required for websocket commands. "
                "Install dependencies from requirements.txt."
            ) from exc

        if self.token and "token" not in command:
            command = {**command, "token": self.token}

        responses: list[dict[str, Any]] = []
        ws = create_connection(ws_url, timeout=self.timeout_seconds)
        try:
            ws.send(json.dumps(command))
            for _ in range(max_messages):
                raw = ws.recv()
                if not raw:
                    break
                responses.append(json.loads(raw))
        finally:
            ws.close()
        return responses


def build_filter_templates(fields: list[str]) -> dict[str, dict[str, Any]]:
    """Create copy/paste REST and WebSocket filter templates.

    Args:
        fields: Tag field names to include in the generated filter objects.

    Returns:
        Dictionary with:
          - ``rest``: query path and query-parameter template using ``tag:<field>`` keys.
          - ``websocket``: topics command payload template for ``subscribe`` requests.
    """
    rest_filters = {f"tag:{field}": ["value"] for field in fields}
    ws_topic = {field: "value" for field in fields}

    return {
        "rest": {
            "path": "/dcs/monitor/api/log",
            "query_params": rest_filters,
        },
        "websocket": {
            "path": "/dcs/monitor/ws/topics",
            "command": {
                "type": "command",
                "action": "subscribe",
                "topics": [ws_topic],
                "backlog": {"limit": 100},
            },
        },
    }
