# Copyright (C) 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: Apache-2.0

#

"""Integration tests against a running HPS service."""

import json
import os
from types import SimpleNamespace

from ansys.hps.client import Client
import pytest

from ansys.hps.mcp.tools.evaluators import get_evaluators
from ansys.hps.mcp.tools.projects import get_projects
from ansys.hps.mcp.tools.status import get_hps_status
from ansys.hps.mcp.tools.task_definition_templates import get_task_definition_templates

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not os.getenv("HPS_TEST_URL"), reason="requires a running HPS service"),
]


@pytest.fixture()
def hps_ctx():
    """Create an MCP context backed by the HPS service from CI."""
    client = Client(
        url=os.environ["HPS_TEST_URL"],
        username=os.environ["HPS_TEST_USERNAME"],
        password=os.environ["HPS_TEST_PASSWORD"],
    )
    return SimpleNamespace(
        fastmcp=SimpleNamespace(
            _lifespan_result=SimpleNamespace(client=client),
        )
    )


def test_get_hps_status_against_hps_service(hps_ctx):
    """The status tool reports every HPS service as reachable."""
    result = get_hps_status(hps_ctx)

    assert "JMS  ✓" in result
    assert "RMS  ✓" in result
    assert "DTS  ✓" in result
    assert "Auth ✓" in result


def test_get_projects_against_hps_service(hps_ctx):
    """The projects tool can query the real HPS Project Management Service."""
    result = get_projects(hps_ctx, limit=1, fields="id,name")

    assert isinstance(json.loads(result), list)


def test_get_evaluators_against_hps_service(hps_ctx):
    """The evaluators tool can query the real HPS Resource Management Service."""
    result = get_evaluators(hps_ctx)

    assert isinstance(json.loads(result), list)


def test_get_templates_against_hps_service(hps_ctx):
    """The templates tool can query real task definition templates."""
    result = json.loads(get_task_definition_templates(hps_ctx, limit=1))

    assert "templates" in result
    assert isinstance(result["templates"], list)
