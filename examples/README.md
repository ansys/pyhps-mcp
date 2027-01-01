# PyHPS MCP Examples

This directory contains examples demonstrating how to use the PyHPS MCP (Model Context Protocol) server.

## Examples

### 01_basic_connection.py
Demonstrates how to connect to the PyHPS MCP server and list available tools.

```bash
python examples/01_basic_connection.py
```

**Note:** This example will gracefully handle cases where HPS is not available.

### 02_enable_hidden_tools.py
Demonstrates the hybrid visibility pattern - enabling hidden tools to unlock additional functionality.

```bash
python examples/02_enable_hidden_tools.py
```

**Note:** Requires HPS server to be available.

### 03_get_task_templates.py
Demonstrates how to retrieve task definition templates from the HPS server.

```bash
python examples/03_get_task_templates.py
```

**Note:** Requires HPS server with task definition templates configured.

### 04_download_file.py

Downloads one stored HPS file through an already-running, authenticated MCP server and prints byte-progress updates.

```text
python examples/04_download_file.py <project-id> <file-id> D:/HPS/downloads
```

Use `--endpoint` to select another MCP URL, `--filename` to rename the downloaded file, and `--overwrite` only when replacement is intended. The destination is on the MCP server machine, not necessarily the client machine. Discover task result-file IDs with `get_objects` before downloading them.

## Setup

### Installation

Before running examples, ensure you have installed the package in development mode:

```bash
pip install -e .
```

### Prerequisites

The examples support two modes of operation:

#### Mode 1: Without HPS Server (Offline Demo)
Run examples without a local HPS server. They will start successfully but show limited functionality:

```bash
python examples/01_basic_connection.py
```

#### Mode 2: With HPS Server (Full Functionality)
To run examples with full HPS integration:

1. **Start HPS Server** (if available locally):
   ```bash
   # Ensure HPS is running at https://localhost:8443
   ```

2. **Configure Credentials** (optional, can use environment variables):

   **On Linux/macOS (bash):**
   ```bash
   export HPS_URL=https://localhost:8443
   export HPS_USERNAME=your_username
   export HPS_PASSWORD=your_password
   ```

   **On Windows (PowerShell):**
   ```powershell
   $env:HPS_URL = "https://localhost:8443"
   $env:HPS_USERNAME = "your_username"
   $env:HPS_PASSWORD = "your_password"
   ```

3. **Run the examples**:
   ```bash
   python examples/01_basic_connection.py
   python examples/02_enable_hidden_tools.py
   python examples/03_get_task_templates.py
   ```

## Requirements

- Python 3.12 or higher
- PyHPS MCP installed with development dependencies
- (Optional) Access to an HPS server for full functionality

## Troubleshooting

### "No tools available" message
This is expected if HPS is not running or not configured. The MCP server will start normally but with limited functionality.

### "Failed to create HPS client" warning
This indicates HPS configuration is missing. The server will run without HPS connection, which is normal for offline/demo usage.

### Configuration Issues
- Check that `HPS_URL` is correct (default: `https://localhost:8443`)
- Verify HPS credentials if using authentication
- Ensure network connectivity to the HPS server

## See Also

- [PyHPS MCP Documentation](https://pyhps-mcp.docs.pyansys.com/)
- [Getting Started Guide](../doc/source/getting_started/)
- [Contributing](../CONTRIBUTING.md)
