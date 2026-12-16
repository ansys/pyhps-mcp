Changelog
=========

All notable changes to this project are documented in this page.

.. towncrier release notes start

`0.1.0 <https://github.com/ansys/pyhps-mcp/releases/tag/v0.1.0>`_ - December 16, 2026
=====================================================================================

.. tab-set::


  .. tab-item:: Added

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Technical review
          - `#72 <https://github.com/ansys/pyhps-mcp/pull/72>`_


  .. tab-item:: Fixed

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Support runtime HPS connections and sessionless tools
          - `#116 <https://github.com/ansys/pyhps-mcp/pull/116>`_

        * - Expose HPS tools by default, with optional ``--hide-tools`` discovery and a
  server-wide enablement fallback for HTTP requests without a client identity.
  Synchronize the Python client after runtime connections, wait for silent
  scripts to complete, and request project statistics when filtering by job
  status.
          - 


  .. tab-item:: Documentation

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Overall doc review
          - `#120 <https://github.com/ansys/pyhps-mcp/pull/120>`_


  .. tab-item:: Dependencies

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Bump the python-deps group across 1 directory with 8 updates
          - `#122 <https://github.com/ansys/pyhps-mcp/pull/122>`_


  .. tab-item:: Maintenance

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Cleanup pyhps-mcp to pyansys standards.
          - `#30 <https://github.com/ansys/pyhps-mcp/pull/30>`_

        * - Require the test suite to pass before release artifacts are built and published.
          - `#31 <https://github.com/ansys/pyhps-mcp/pull/31>`_

        * - Improve CI validation with real HPS integration tests and expanded test coverage.
          - `#45 <https://github.com/ansys/pyhps-mcp/pull/45>`_

        * - Bump the pre-commit-hooks group with 2 updates
          - `#114 <https://github.com/ansys/pyhps-mcp/pull/114>`_

        * - Bump astral-sh/setup-uv from 10.3.3 to 10.4.1 in the actions group
          - `#117 <https://github.com/ansys/pyhps-mcp/pull/117>`_

        * - Bump astral-sh/setup-uv from 10.4.1 to 10.4.2 in the actions group
          - `#118 <https://github.com/ansys/pyhps-mcp/pull/118>`_

        * - Bump https://github.com/ansys/pre-commit-hooks from v0.8.4 to 0.8.5 in the pre-commit-hooks group across 1 directory
          - `#121 <https://github.com/ansys/pyhps-mcp/pull/121>`_

        * - Bump the actions group across 1 directory with 14 updates
          - `#123 <https://github.com/ansys/pyhps-mcp/pull/123>`_


  .. tab-item:: Test

    .. list-table::
        :header-rows: 0
        :widths: auto

        * - Update integration tests to use HPS release mirror
          - `#101 <https://github.com/ansys/pyhps-mcp/pull/101>`_

        * - Remove PyHPS client CI job and add workflow tests
          - `#113 <https://github.com/ansys/pyhps-mcp/pull/113>`_
