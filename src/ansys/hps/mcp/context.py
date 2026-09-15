# Copyright (C) 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: Apache-2.0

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
