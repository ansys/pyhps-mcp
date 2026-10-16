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

"""Context for PyHPS MCP server."""

from dataclasses import dataclass
from typing import Optional

from ansys.common.mcp import PyAnsysBaseAppContext
from ansys.hps.client import Client


@dataclass
class PyHPSContext(PyAnsysBaseAppContext):
    """Application context for PyHPS MCP server.

    Attributes
    ----------
    client : Optional[Client]
        The connected HPS client instance, or ``None`` if not yet connected.

    """

    client: Optional[Client] = None

    @property
    def product_instance(self) -> Optional[Client]:
        """Return the HPS client as the product instance.

        Returns
        -------
        Optional[Client]
            The HPS client, or None if not connected.

        """
        return self.client

    @product_instance.setter
    def product_instance(self, value) -> None:
        """Setter for product_instance (no-op, use client directly)."""
        pass
