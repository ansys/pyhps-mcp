Currently supported APIs
========================

This page lists the MCP tools currently registered by the server in
``ansys.hps.mcp.tools``.

All tools are visible when the server starts. If the server is started with
``--hide-tools``, only core tools are visible; use ``list_tools`` to inspect the
available groups, and use ``enable_tools`` to activate the groups needed for a
workflow.

Tool list
---------

Core and discovery tools
^^^^^^^^^^^^^^^^^^^^^^^^

``list_tools(ctx, query: str | None = None, tags: str | list[str] | None = None) -> str``
    Browse available HPS MCP tools grouped by tag. This tool reports whether
    each tool is currently enabled.

``enable_tools(ctx, tags: str | list[str] | None = None) -> str``
    Enable hidden tool groups. Call with a tag such as ``projects`` or
    ``templates`` to enable one group, or omit ``tags`` to enable all groups.

``call_tool(ctx, name: str, arguments: dict | None = None) -> str``
    Invoke a registered HPS MCP tool by name. This is useful when a client can
    see the core tools but has not refreshed its visible tool list.

``execute_python_code(ctx, code: str) -> str``
    Run Python code with the authenticated HPS client available as ``client``.
    Prefer dedicated tools when they exist, and review code before running
    scripts that create, modify, or delete HPS data.

``list_docs() -> str``
    List documentation topics embedded in the MCP server.

``get_doc(name: str) -> str``
    Retrieve an embedded documentation topic by name.

Status tools
^^^^^^^^^^^^

``get_hps_status(ctx) -> str``
    Return HPS server status and service health information.

Project tools
^^^^^^^^^^^^^

``get_projects(ctx, name: str | None = None, active: bool | None = None, fields: str | list[str] | None = None, limit: int = 100, offset: int = 0, query_params: dict | None = None) -> str``
    List HPS projects with filtering, field selection, sorting, and pagination.

``delete_projects(ctx, ids: str | list[str]) -> str``
    Delete one or more HPS projects by ID.

Evaluator tools
^^^^^^^^^^^^^^^

``get_evaluators(ctx, name: str | None = None, active: bool | None = None, fields: str | list[str] | None = None, limit: int = 100, offset: int = 0) -> str``
    List evaluators registered with the HPS Resource Management Service.

``analyze_resources(ctx, resource_requirements: dict | None = None, software_requirements: list[dict] | None = None) -> str``
    Check whether requested resources and software can be satisfied by the
    available evaluators.

Object tools
^^^^^^^^^^^^

``describe_object_type(object_type: str) -> str``
    Describe fields and supported operations for a project-scoped HPS object
    type.

``get_objects(ctx, project_id: str, object_type: str, name: str | None = None, fields: str | list[str] | None = None, limit: int = 100, offset: int = 0, query_params: dict | None = None) -> str``
    Query project-scoped HPS objects, such as files, jobs, tasks, and task
    definitions.

``create_objects(ctx, project_id: str, object_type: str, data: dict | list[dict]) -> str``
    Create one or more project-scoped HPS objects.

``update_objects(ctx, project_id: str, object_type: str, data: dict | list[dict]) -> str``
    Update one or more existing project-scoped HPS objects.

``delete_objects(ctx, project_id: str, object_type: str, ids: str | list[str]) -> str``
    Delete one or more project-scoped HPS objects by ID.

File tools
^^^^^^^^^^

``download_hps_file(ctx, project_id: str, file_id: str, target_directory: str, filename: str | None = None, overwrite: bool = False) -> dict``
    Download one complete stored HPS file to the MCP server machine. Supports
    optional byte-progress notifications and protects existing files by default.
    See :doc:`../examples/file_downloads` for file discovery and usage.

Task definition template tools
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

``get_task_definition_templates(ctx, name: str | None = None, fields: str | list[str] | None = None, limit: int = 100, offset: int = 0, query_params: dict | None = None) -> str``
    List task definition templates available on the HPS server.

``apply_task_definition_template(ctx, template_id: str | None = None, template_name: str | None = None, project_name: str | None = None, input_files: dict | None = None, num_cores: int | None = None, execution_context: dict | None = None, environment: dict | None = None) -> str``
    Create an HPS project from a task definition template. The tool can elicit
    missing values from clients that support MCP elicitation.

``create_task_definition_templates(ctx, data: dict | list[dict]) -> str``
    Create one or more task definition templates.

``update_task_definition_templates(ctx, data: dict | list[dict]) -> str``
    Update one or more existing task definition templates.

``delete_task_definition_templates(ctx, ids: str | list[str]) -> str``
    Delete one or more task definition templates by ID.

``copy_task_definition_templates(ctx, ids: str | list[str]) -> str``
    Copy one or more task definition templates.

Monitor tools
^^^^^^^^^^^^^

``get_monitor_build_info(ctx) -> str``
    Return build information for the HPS monitor service.

``list_monitor_topics(ctx, limit: int = 1000, include_noisy: bool = False) -> str``
    List available HPS monitor subscription tags and values.

``get_service_logs(ctx, client_type: str, backlog: int = 100, max_messages: int = 100) -> str``
    Collect a bounded set of log messages for an HPS service.

``get_task_logs(ctx, task_id: str, file_path: str | None = None, backlog: int = 100, max_messages: int = 100) -> str``
    Collect a bounded set of live or historical log messages for a task.

``get_task_process_tree(ctx, task_id: str, backlog: int = 100, max_messages: int = 200) -> str``
    Collect process-tree metric snapshots for a task.

``get_task_host_resources(ctx, task_id: str, project_id: str, backlog: int = 100, max_messages: int = 100) -> str``
    Collect CPU and memory metric updates for a task's evaluator host.

``get_scheduler_job_status(ctx, task_definition_id: str, backlog: int = 100, max_messages: int = 100) -> str``
    Collect scheduler status metrics for a task definition.

Tool groups
-----------

The available tags are ``core``, ``projects``, ``templates``, ``evaluators``,
``objects``, ``files``, ``execute``, ``docs``, ``status``, and ``monitor``.

Usage patterns
--------------

Discovery and activation
^^^^^^^^^^^^^^^^^^^^^^^^

Start with ``get_hps_status`` to confirm that the configured HPS server is
reachable. Then call ``list_tools`` to inspect available capabilities. Enable
only the group needed for the current workflow, for example
``enable_tools(tags="projects")`` or ``enable_tools(tags="templates")``.

Project inspection
^^^^^^^^^^^^^^^^^^

Use ``enable_tools(tags="projects")`` and then ``get_projects`` to find
projects by name, activity state, or server-side query parameters. Request
specific fields when you only need identifiers or status values.

Template workflows
^^^^^^^^^^^^^^^^^^

Use ``enable_tools(tags="templates")`` and ``get_task_definition_templates``
to find a template. Then call ``apply_task_definition_template`` to create a
project from the template. When the MCP client supports elicitation, the tool
can prompt for missing project names, CPU counts, or input file paths.

Generic object workflows
^^^^^^^^^^^^^^^^^^^^^^^^

Use ``enable_tools(tags="objects")`` and ``describe_object_type`` before
creating or updating project-scoped objects. This lets the assistant inspect
available fields and supported operations before sending data to HPS.

Monitoring workflows
^^^^^^^^^^^^^^^^^^^^

Use ``enable_tools(tags="monitor")`` to inspect service logs, task logs,
process-tree snapshots, host resources, and scheduler status updates. Monitor
tools always collect bounded message sets using ``backlog`` and
``max_messages`` so tool calls do not remain open indefinitely.

Custom Python workflows
^^^^^^^^^^^^^^^^^^^^^^^

Use ``execute_python_code`` only when no dedicated tool covers the operation.
For destructive or high-impact changes, ask the assistant to show the Python
code before it runs.

Startup behavior
^^^^^^^^^^^^^^^^

When the MCP server starts, it creates a PyHPS-backed context using the HPS URL
and credentials passed on the command line. If HPS is unreachable, credentials
are invalid, or TLS verification is not configured for your deployment, tools
that require the HPS client return a connection-oriented error. Fix the server
configuration and restart the MCP session before retrying those calls.
