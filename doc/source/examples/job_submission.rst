Submit an HPS Job
=================

Use this example to create and submit jobs through PyHPS MCP. You can use an
existing project or create a new project from a task definition template.

Prerequisites
-------------

Before you submit a job, make sure that:

- PyHPS MCP is connected to the HPS deployment.
- An evaluator that matches the job's software and resource requirements is
   available to run it.

Create a project from a template
--------------------------------

Use a task definition template when you need a new project. The template tool
creates the project, its task definition, and an active job definition. It can
also create and submit jobs in the new project.

Find and inspect a template before applying it:

.. code-block:: text

    Enable the templates tool group. Find task definition templates for
    <type of work>, and show the template IDs, required input files, software,
    and resource requirements. Do not create anything yet.

After choosing a template, ask the assistant to prepare the new project. Set
``num_jobs`` to the number of jobs you want to submit:

.. code-block:: text

    Create a new project named "<project-name>" from task definition template
    <template-id> with 2 jobs. Use the template defaults, identify any required
    input files or choices I need to provide, and show me the planned project
    and jobs. Do not create them until I confirm.

After you confirm and provide any requested inputs, the assistant calls
``apply_task_definition_template`` with the template ID, project name, and
``num_jobs=2``. The tool creates the project and definitions, then creates the
jobs with ``eval_status="pending"``. Pending jobs are submitted to HPS
immediately. The tool response includes the project and job-definition IDs and
a summary of how many jobs it created. Use ``get_projects``
to retrieve the new project ID, then ``get_objects`` to list its jobs and their
IDs.

To create the project and definitions without submitting jobs, set
``num_jobs=0``. You can then use the workflow below to add jobs after you
inspect the new project's job definition.

For example, after retrieving the project ID, ask:

.. code-block:: text

   List the jobs in project <project-id>. Return each job's ID, name, and
   eval_status.

The assistant calls ``get_objects`` with ``object_type="jobs"`` and fields
``id``, ``name``, and ``eval_status``.

If no available template fits your work, see :doc:`../user_guide/chat_usage`
for the Python API fallback.

Use an existing project
-----------------------

For an existing project, enable the project and object tools and select the
project you want to use:

Ask the assistant to enable the tool groups and find the project you want to use:

.. code-block:: text

   Enable the projects and objects tools. List my active projects with their
   IDs and names, then help me select the project for this job.

The assistant calls ``enable_tools(tags=["projects", "objects"])`` and then
``get_projects``.

The project must have an active job definition linked to one or more task
definitions. If it does not, create those definitions from a task definition
template or use the Python API fallback described in
:doc:`../user_guide/chat_usage`.

Choose a job definition
-----------------------

Each job uses a job definition, which links the job to its task definitions.
List the job definitions in the selected project:

.. code-block:: text

   For project <project-id>, list the active job definitions. Show each job
   definition's ID, name, and task definition IDs.

The assistant calls ``get_objects`` with ``object_type="job_definitions"``.
Choose the job definition that matches the work you want to run.

Create and submit the job
-------------------------

When you create a job, set its status to ``pending`` to submit it to HPS. Supply
the job name, selected job definition ID, and values required by its parameter
definitions. For example, ask:

.. code-block:: text

   Create one job in project <project-id> using job definition
   <job-definition-id>. Name it "Job.0", set its parameter values to
   {"mesh_size": 4}, and set eval_status to "pending" to submit it. Show me
   the job fields before creating it and ask me to confirm.

After you confirm, the assistant calls ``create_objects`` with
``object_type="jobs"``. HPS queues the job and creates its tasks from the task
definitions in the job definition.

If you want to create the job without submitting it, leave its status inactive.
You can submit it later by updating its status to ``pending`` with
``update_objects``.

Check job status
----------------

Ask the assistant to check the job after it is created:

.. code-block:: text

   Check job <job-id> in project <project-id> and report its name and
   eval_status.

The assistant calls ``get_objects`` with ``object_type="jobs"``. A submitted
job moves from ``pending`` to ``prolog`` and then ``running``. It ends as
``evaluated``, ``failed``, ``timeout``, or ``aborted``.

HPS needs an available evaluator that matches the job's resource and software
requirements to run it. A job can remain pending while it waits for an
evaluator.

See also
--------

- Find and inspect templates in :doc:`task_templates`.
- Check the server and service health in :doc:`basic_connection`.
- Inspect task activity in :doc:`monitoring`.