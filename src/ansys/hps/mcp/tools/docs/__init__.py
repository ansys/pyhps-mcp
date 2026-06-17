# Copyright (C) 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: MIT
#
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

"""Documentation texts for HPS context tools."""

from ansys.hps.mcp.tools.docs.evaluators import EVALUATORS_TEXT
from ansys.hps.mcp.tools.docs.files import FILES_TEXT
from ansys.hps.mcp.tools.docs.filtering import FILTERING_TEXT
from ansys.hps.mcp.tools.docs.job_lifecycle import JOB_LIFECYCLE_TEXT
from ansys.hps.mcp.tools.docs.lifecycle import LIFECYCLE_TEXT
from ansys.hps.mcp.tools.docs.monitoring import MONITORING_TEXT
from ansys.hps.mcp.tools.docs.multi_task import MULTI_TASK_TEXT
from ansys.hps.mcp.tools.docs.object_types import OBJECT_TYPES_TEXT
from ansys.hps.mcp.tools.docs.optimization import OPTIMIZATION_TEXT
from ansys.hps.mcp.tools.docs.python_api import PYTHON_API_TEXT
from ansys.hps.mcp.tools.docs.quickstart import QUICKSTART_TEXT
from ansys.hps.mcp.tools.docs.task_definition_templates import TASK_DEF_TEMPLATES_TEXT

DOCS: dict[str, str] = {
    "Quickstart Guide": QUICKSTART_TEXT,
    "Object Types": OBJECT_TYPES_TEXT,
    "Object Lifecycle": LIFECYCLE_TEXT,
    "Multi-Task Workflows": MULTI_TASK_TEXT,
    "Filtering and Sorting": FILTERING_TEXT,
    "Task Definition Templates and Execution Scripts": TASK_DEF_TEMPLATES_TEXT,
    "Evaluators and Compute Resources": EVALUATORS_TEXT,
    "Job and Task Lifecycle": JOB_LIFECYCLE_TEXT,
    "Real-Time Monitoring": MONITORING_TEXT,
    "Working with Files": FILES_TEXT,
    "Python API Reference": PYTHON_API_TEXT,
    "Optimization": OPTIMIZATION_TEXT,
}

__all__ = [
    "DOCS",
    "EVALUATORS_TEXT",
    "FILES_TEXT",
    "FILTERING_TEXT",
    "JOB_LIFECYCLE_TEXT",
    "LIFECYCLE_TEXT",
    "MONITORING_TEXT",
    "MULTI_TASK_TEXT",
    "OBJECT_TYPES_TEXT",
    "PYTHON_API_TEXT",
    "QUICKSTART_TEXT",
    "TASK_DEF_TEMPLATES_TEXT",
]

