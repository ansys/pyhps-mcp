.. _contribute:

Contribute
##########

For general guidance on contributing to a PyAnsys library, read the
`Contributing <https://dev.docs.pyansys.com/how-to/contributing.html>`_ page
in the *PyAnsys developer's guide*.

Use this page for contribution information specific to PyHPS-MCP.

Install in developer mode
--------------------------

To modify the source code, clone the repository and install PyHPS-MCP in
developer mode with these commands:

.. code::

    git clone https://github.com/ansys/pyhps-mcp
    cd pyhps-mcp
    python -m pip install --upgrade pip
    pip install -e .

Run tests
---------

Run tests with `pytest <https://docs.pytest.org/en/stable/>`_:

#. Install the test dependencies::

    pip install -e .[tests]

#. From the repository root, run the tests::

    pytest

Follow the code style
---------------------

PyHPS-MCP follows the PEP8 standard as outlined in
`PEP 8 <https://dev.docs.pyansys.com/coding-style/pep8.html>`_ in
the *PyAnsys developer's guide* and implements style checking using
`pre-commit <https://pre-commit.com/>`_.

To check your code style, run these commands::

  pip install pre-commit
  pre-commit run --all-files

To run these checks before each commit, install the pre-commit hook::

  pre-commit install

After you install the hook, it runs these checks each time you commit. For example::

  $ pre-commit install
  $ git commit -am "added my cool feature"
  blacken-docs.............................................................Passed
  codespell................................................................Passed
  check for merge conflicts................................................Passed
  debug statements (python)................................................Passed
  check yaml...............................................................Passed
  trim trailing whitespace.................................................Passed
  Add License Headers......................................................Passed
  Validate GitHub Workflows................................................Passed
  ruff check...............................................................Passed
  ruff format..............................................................Passed

Build the documentation
-----------------------

To build the documentation locally, follow these steps:

#. Install the documentation dependencies::

      pip install -e .[doc]

#. From the ``doc`` directory, build the documentation::

    # On Linux or macOS
    make html

    # On Windows
    ./make.bat html

Find the generated documentation in the ``doc/_build/html`` directory.

To remove the generated documentation, run this command::

  # On Linux or macOS
  make clean

  # On Windows
  ./make.bat clean

Post issues
-----------

To report bugs or request features, use the PyHPS-MCP
`issues <https://github.com/ansys/pyhps-mcp/issues>`_ page. Use an issue
template that matches your issue. If none fits, open a blank issue.

Email `pyansys.core@ansys.com <pyansys.core@ansys.com>`_ with general
questions about the PyAnsys ecosystem. For questions about PyHPS-MCP, open an
issue as described in the preceding paragraph.
