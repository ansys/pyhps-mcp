Quick start
===========

After configuring and starting PyHPS MCP, verify the connection from your
assistant by asking:

.. code-block:: text

    Check whether the HPS server is reachable. Report the connected username,
    JMS, RMS, Data Transfer Service, and authentication status, including each
    service's version and build date.

The assistant calls ``get_hps_status`` and reports the live response. A healthy
response includes the HPS URL, authenticated user, service versions, build
dates, and readiness information.

You can then ask the assistant to show available tools, list projects, or help
you submit a job. For example:

.. code-block:: text

    List the available HPS tools, then show my projects with their IDs and
    active status.

Other useful prompts include:

* ``Check whether I am connected to HPS and show the authenticated user.``
* ``Help me find the project I should use for this analysis.``
* ``Show me how to submit a job for this project, but do not run it yet.``

For other authentication options, see :doc:`authentication`.