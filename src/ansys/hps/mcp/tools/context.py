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

"""HPS documentation context tools.

Provides ``list_docs`` and ``get_doc`` so that LLMs can discover and
retrieve PyHPS API guides on demand.
"""

from ansys.hps.mcp import app
from ansys.hps.mcp.tools.docs import DOCS


@app.tool(tags={"core", "docs"})
def list_docs() -> str:
    """List the available HPS documentation topics.

    Returns the names that can be passed to ``get_doc`` to retrieve the full guide text.

    """
    return "\n".join(f"- {name}" for name in DOCS)


@app.tool(tags={"core", "docs"})
def get_doc(name: str) -> str:
    """Retrieve an HPS documentation guide by name.

    Use ``list_docs`` first to see available topics, then call this
    tool with the exact name to get the full guide.

    """
    doc = DOCS.get(name)
    if doc is None:
        available = ", ".join(f"'{n}'" for n in DOCS)
        return f"No document found for '{name}'. Available: {available}"
    return doc
