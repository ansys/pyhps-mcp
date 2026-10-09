PyHPS MCP
=========
|pyansys| |python| |pypi| |Apache| |GH-CI| |pre-commit|

.. |pyansys| image:: https://img.shields.io/badge/Py-Ansys-ffc107.svg?logo=data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAIAAACQkWg2AAABDklEQVQ4jWNgoDfg5mD8vE7q/3bpVyskbW0sMRUwofHD7Dh5OBkZGBgW7/3W2tZpa2tLQEOyOzeEsfumlK2tbVpaGj4N6jIs1lpsDAwMJ278sveMY2BgCA0NFRISwqkhyQ1q/Nyd3zg4OBgYGNjZ2ePi4rB5loGBhZnhxTLJ/9ulv26Q4uVk1NXV/f///////69du4Zdg78lx//t0v+3S88rFISInD59GqIH2esIJ8G9O2/XVwhjzpw5EAam1xkkBJn/bJX+v1365hxxuCAfH9+3b9/+////48cPuNehNsS7cDEzMTAwMMzb+Q2u4dOnT2vWrMHu9ZtzxP9vl/69RVpCkBlZ3N7enoDXBwEAAA+YYitOilMVAAAAAElFTkSuQmCC
   :target: https://docs.pyansys.com/
   :alt: PyAnsys

.. |python| image:: https://img.shields.io/pypi/pyversions/pyhps-mcp?logo=pypi
   :target: https://pypi.org/project/pyhps-mcp/
   :alt: Python

.. |pypi| image:: https://img.shields.io/pypi/v/pyhps-mcp.svg?logo=python&logoColor=white
   :target: https://pypi.org/project/pyhps-mcp
   :alt: PyPI

.. |Apache| image:: https://img.shields.io/badge/License-Apache%202.0-blue.svg
   :target: https://opensource.org/licenses/Apache-2.0
   :alt: Apache 2.0

.. |GH-CI| image:: https://github.com/ansys-internal/pyhps-mcp/actions/workflows/cicd.yml/badge.svg
   :target: https://github.com/ansys-internal/pyhps-mcp/actions/workflows/cicd.yml
   :alt: GH-CI

.. |pre-commit| image:: https://results.pre-commit.ci/badge/github/ansys-internal/pyhps-mcp/main.svg
   :target: https://results.pre-commit.ci/latest/github/ansys-internal/pyhps-mcp/main
   :alt: pre-commit.ci status

Overview
--------

PyHPS MCP is a `Model Context Protocol (MCP) <https://modelcontextprotocol.io/>`_
server for interacting with Ansys HPC Platform Services (HPS) through
`PyHPS <https://github.com/ansys/pyhps>`_. It lets MCP clients such as GitHub
Copilot, Gemini, Claude, or other assistant hosts discover HPS capabilities and
call them through natural-language workflows.

The server is built on
`ansys-common-mcp <https://github.com/ansys/pyansys-common-mcp>`_ and provides a
persistent PyHPS-backed session for HPS operations.

What PyHPS MCP does
-------------------

PyHPS MCP provides tools for:

* Discovering and enabling HPS tools.
* Checking HPS connectivity and status.
* Listing and managing projects.
* Querying, creating, updating, and deleting HPS objects.
* Finding and managing task-definition templates.
* Querying evaluators.
* Running custom PyHPS code through the persistent Python session.
* Reading built-in usage documentation from the MCP server.

Most tools are hidden by default. An MCP client can discover the available
tools and enable the capabilities required for a task.

Requirements
------------

* Python 3.12 or newer when running from a local installation.
* `uv <https://docs.astral.sh/uv/>`_ for the no-clone ``uvx`` workflow.
* Access to an HPS deployment and valid HPS credentials.
* An MCP-compatible client, such as GitHub Copilot in VS Code or Gemini.

Installation
------------

Run without cloning the repository by installing `uv
<https://docs.astral.sh/uv/getting-started/installation/>`_ first. On Windows,
you can use:

.. code:: powershell

   winget install --id=astral-sh.uv -e

Or install it with PowerShell:

.. code:: powershell

   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

Restart the terminal and verify that ``uvx --version`` works. ``uvx`` creates
an isolated environment and runs PyHPS MCP directly from GitHub:

.. code:: bash

      uvx --from git+https://github.com/ansys-internal/pyhps-mcp pyhps-mcp

For a local user installation, install the package from PyPI:

.. code:: bash

      pip install pyhps-mcp

For development, clone the repository and install it in editable mode:

.. code:: bash

      git clone https://github.com/ansys-internal/pyhps-mcp
      cd pyhps-mcp
      pip install -e ".[tests,doc]"

Quick start
-----------

Configure your MCP client to start PyHPS MCP over STDIO. For VS Code with
GitHub Copilot, add this entry to ``.vscode/mcp.json``:

.. code-block:: json

      {
         "servers": {
            "pyhps-mcp": {
               "type": "stdio",
               "command": "uvx",
               "args": [
                  "--from",
                  "git+https://github.com/ansys-internal/pyhps-mcp",
                  "pyhps-mcp"
               ]
            }
         }
      }

For HPS URL and authentication setup, see the
`getting started guide <https://pyhps-mcp.docs.pyansys.com/version/stable/getting_started/index.html>`_.
After connecting, ask the assistant to check HPS status or list the projects
available to you. If the HPS backend is still starting, retry after a short
wait.

Tool reference
--------------

See the `user guide <https://pyhps-mcp.docs.pyansys.com/version/stable/user_guide/index.html>`_
for supported APIs, client configuration, usage patterns, and prompt examples.
The `examples <https://pyhps-mcp.docs.pyansys.com/version/stable/examples/index.html>`_
provide more detailed workflows.

Development
-----------

For contribution instructions, local documentation builds, testing, and
coding standards, see `Contributing <https://pyhps-mcp.docs.pyansys.com/version/stable/contributing.html>`_.
Issues and feature requests can be submitted through the
`GitHub issue tracker <https://github.com/ansys-internal/pyhps-mcp/issues>`_.
General PyAnsys questions can be sent to
`pyansys.core@ansys.com <mailto:pyansys.core@ansys.com>`_.

License
-------

PyHPS MCP is licensed under the
`Apache License 2.0 <https://github.com/ansys-internal/pyhps-mcp/blob/main/LICENSE>`_.

Resources
---------

* `PyHPS <https://github.com/ansys/pyhps>`_
* `PyHPS documentation <https://hps.docs.pyansys.com/>`_
* `PyAnsys documentation <https://docs.pyansys.com/>`_
* `PyHPS MCP issues <https://github.com/ansys-internal/pyhps-mcp/issues>`_
