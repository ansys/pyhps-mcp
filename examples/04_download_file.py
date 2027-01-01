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

"""Download one file through a running PyHPS-MCP server.

Usage: python examples/04_download_file.py PROJECT_ID FILE_ID TARGET_DIRECTORY
The MCP server must already be connected to HPS.
"""

import argparse
import asyncio
import json

from fastmcp import Client


async def main():
    """Download an HPS file with progress notifications."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_id")
    parser.add_argument("file_id")
    parser.add_argument("target_directory")
    parser.add_argument("--endpoint", default="http://127.0.0.1:8080/mcp")
    parser.add_argument("--filename")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()

    async def progress_handler(progress, total, message):
        print(f"Downloaded {progress} bytes (total: {total if total is not None else 'unknown'})")

    async with Client(args.endpoint) as client:
        await client.call_tool("enable_tools", {"tags": ["files"]})
        result = await client.call_tool(
            "download_hps_file",
            {
                "project_id": args.project_id,
                "file_id": args.file_id,
                "target_directory": args.target_directory,
                "filename": args.filename,
                "overwrite": args.overwrite,
            },
            progress_handler=progress_handler,
        )
        print(json.dumps(result.data, indent=2))
        if not result.data.get("success"):
            raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
