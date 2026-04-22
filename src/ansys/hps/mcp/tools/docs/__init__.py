"""Documentation texts for HPS context tools."""

from ansys.hps.mcp.tools.docs.evaluators import EVALUATORS_TEXT
from ansys.hps.mcp.tools.docs.files import FILES_TEXT
from ansys.hps.mcp.tools.docs.filtering import FILTERING_TEXT
from ansys.hps.mcp.tools.docs.job_lifecycle import JOB_LIFECYCLE_TEXT
from ansys.hps.mcp.tools.docs.lifecycle import LIFECYCLE_TEXT
from ansys.hps.mcp.tools.docs.multi_task import MULTI_TASK_TEXT
from ansys.hps.mcp.tools.docs.object_types import OBJECT_TYPES_TEXT
from ansys.hps.mcp.tools.docs.quickstart import QUICKSTART_TEXT
from ansys.hps.mcp.tools.docs.templates import TEMPLATES_TEXT

DOCS: dict[str, str] = {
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

__all__ = [
    "DOCS",
    "EVALUATORS_TEXT",
    "FILES_TEXT",
    "FILTERING_TEXT",
    "JOB_LIFECYCLE_TEXT",
    "LIFECYCLE_TEXT",
    "MULTI_TASK_TEXT",
    "OBJECT_TYPES_TEXT",
    "QUICKSTART_TEXT",
    "TEMPLATES_TEXT",
]