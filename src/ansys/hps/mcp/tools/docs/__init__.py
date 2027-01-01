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

"""Documentation texts for HPS context tools."""

from ansys.hps.mcp.tools.docs.evaluators import EVALUATORS_TEXT
from ansys.hps.mcp.tools.docs.files import FILES_TEXT
from ansys.hps.mcp.tools.docs.filtering import FILTERING_TEXT
from ansys.hps.mcp.tools.docs.job_lifecycle import JOB_LIFECYCLE_TEXT
from ansys.hps.mcp.tools.docs.lifecycle import LIFECYCLE_TEXT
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
    "MULTI_TASK_TEXT",
    "OBJECT_TYPES_TEXT",
    "PYTHON_API_TEXT",
    "QUICKSTART_TEXT",
    "TASK_DEF_TEMPLATES_TEXT",
]
