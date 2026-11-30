# Contribute

Overall guidance on contributing to a PyAnsys library appears in the
[Contributing] topic in the *PyAnsys Developer's Guide*. Ensure that you
are thoroughly familiar with this guide before attempting to contribute to
PyHPS MCP.

[Contributing]: https://dev.docs.pyansys.com/how-to/contributing.html

<!-- Begin content specific to your library here. -->

## Additional Resources

Additional information specific to PyHPS MCP can be found in the
[Contributing](https://pyhps-mcp.docs.pyansys.com/contribute.html) section of
the PyHPS MCP documentation.

## Development Setup

To set up your development environment:

```bash
git clone https://github.com/ansys/pyhps-mcp.git
cd pyhps-mcp
pip install -e ".[dev]"
```

Or use `uv`:

```bash
git clone https://github.com/ansys/pyhps-mcp.git
cd pyhps-mcp
uv sync --group dev
```

## Pre-commit Hooks

This project uses pre-commit hooks for code quality checks. Install them with:

```bash
pre-commit install
```

## Testing

Run tests locally using:

```bash
pytest
```

For test coverage:

```bash
pytest --cov=ansys.hps.mcp
```

## Documentation

Build documentation locally using:

```bash
sphinx-build -d doc/_build/doctree doc/source doc/_build/html --color -j auto -W
```

The built documentation will be in `doc/_build/html/`.

## Code Style

This project follows PEP 8 and uses Ruff for linting and formatting. These checks
are automated through pre-commit hooks.

## Reporting Issues

To report a bug or request a feature, please create an issue on the
[GitHub Issues](https://github.com/ansys/pyhps-mcp/issues) page.

For security vulnerabilities, please see [SECURITY.md](SECURITY.md).
