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

"""HPS documentation context tools.

Provides ``list_docs`` and ``get_doc`` so that LLMs can discover and
retrieve PyHPS API guides on demand.
"""

from ansys.hps.mcp import app
from ansys.hps.mcp.tools.docs import (
    EVALUATORS_TEXT,
    FILES_TEXT,
    FILTERING_TEXT,
    JOB_LIFECYCLE_TEXT,
    LIFECYCLE_TEXT,
    MULTI_TASK_TEXT,
    OBJECT_TYPES_TEXT,
    QUICKSTART_TEXT,
    TEMPLATES_TEXT,
)

_DOCS: dict[str, str] = {
    "Quickstart Guide": QUICKSTART_TEXT,
    "Object Types": OBJECT_TYPES_TEXT,
    "Object Lifecycle": LIFECYCLE_TEXT,
    "Multi-Task Workflows": MULTI_TASK_TEXT,
    "Filtering and Sorting": FILTERING_TEXT,
    "Templates and Execution Scripts": TEMPLATES_TEXT,
    "Evaluators and Compute Resources": EVALUATORS_TEXT,
    "Job and Task Lifecycle": JOB_LIFECYCLE_TEXT,
    "Working with Files": FILES_TEXT,
}


@app.tool(tags={"core", "docs"})
def list_docs() -> str:
    """List the available HPS documentation topics.

    Returns the names that can be passed to ``get_doc`` to retrieve
    the full guide text.

    Returns
    -------
    str
        Newline-separated list of document names.
    """
    return "\n".join(f"- {name}" for name in _DOCS)


@app.tool(tags={"docs"})
def get_doc(name: str) -> str:
    """Retrieve an HPS documentation guide by name.

    Use ``list_docs`` first to see available topics, then call this
    tool with the exact name to get the full guide.

    Parameters
    ----------
    name : str
        Document name (as returned by ``list_docs``).

    Returns
    -------
    str
        The full documentation text, or an error listing valid names.
    """
    doc = _DOCS.get(name)
    if doc is None:
        available = ", ".join(f"'{n}'" for n in _DOCS)
        return f"No document found for '{name}'. Available: {available}"
    return doc
