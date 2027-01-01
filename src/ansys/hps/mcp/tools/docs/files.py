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

"""PyHPS file management guide."""

FILES_TEXT = r"""
# Working with Files

Files in HPS are metadata records linked to binary content in storage.
They are scoped to a project via `ProjectApi`.

## File Properties

| Field | Purpose |
|-------|---------|
| `name` | Reference name (used in `%file:name%` placeholders) |
| `evaluation_path` | Filename on the evaluator's working directory |
| `type` | MIME type (such as `"text/plain"` or `"application/octet-stream"`) |
| `src` | Local path — set to upload content on creation |
| `collect` | `True` to download output after evaluation |
| `monitor` | `True` to stream content during evaluation |
| `storage_id` | Server-assigned storage reference (read-only) |

## Creating Files

```python
from ansys.hps.client.jms import File

files = project_api.create_files(
    [
        File(
            name="input_deck",
            evaluation_path="model.dat",
            type="application/octet-stream",
            src="/local/model.dat",
        ),
        File(
            name="script",
            evaluation_path="run.py",
            type="text/plain",
            src="/local/run.py",
        ),
        File(
            name="results",
            evaluation_path="output.csv",
            type="text/csv",
            collect=True,
            monitor=False,
        ),
    ]
)
file_ids = {f.name: f.id for f in files}
```

- **Input files**: Set `src` to upload content. Reference in TaskDefinition's `input_file_ids`.
- **Output files**: Set `collect=True`. Reference in `output_file_ids`.

## Downloading Files

```python
# Download a specific file's content
project_api.download_file(file, target_path="/local/downloads/")

# With progress callback
project_api.download_file(
    file,
    target_path="/local/downloads/",
    progress_handler=lambda current, total: print(f"{current}/{total}"),
)

# Download several files together, preserving their evaluation paths
downloaded = project_api.download_files(
    files,
    target_path="/local/downloads/",
    progress_handler=lambda current: print(f"{current} bytes downloaded"),
)
```

The MCP tools `download_hps_file` and `download_hps_files` save files on the
machine running the MCP server. The multi-file tool accepts a list of file IDs,
preserves each file's relative evaluation path, and reports aggregate progress.
Existing files are not replaced unless `overwrite=True`. Direct-access files
and files without stored content are skipped and listed in `skipped_file_ids`.

## Execution Scripts

Execution scripts are Python classes that run on evaluators. Two ways to add:

### From a Template

```python
# Copy execution script from a task definition template
exec_file = project_api.copy_execution_script(template)
```

### From Default Scripts

```python
# Copy a named default execution script
exec_file = project_api.copy_default_execution_script("fluent-v2024-exec_fluent.py")
```

Then reference in TaskDefinition:

```python
TaskDefinition(
    name="my_task",
    execution_level=0,
    use_execution_script=True,
    execution_script_id=exec_file.id,
    ...,
)
```

## execution_command vs execution_script

| Feature | `execution_command` | `execution_script` |
|---------|--------------------|--------------------|
| Complexity | Simple, one-line | Full Python class |
| Syntax | `"%executable% %file:input%"` | `class MyExec(ApplicationExecution)` |
| Param access | `%param:name%` placeholders | `self.context.parameter_values` |
| File access | `%file:name%` placeholders | `self.context.input_files` |
| Use case | Run solver with args | Complex pre/post-processing |

## Linking Files to Tasks

```python
task_def = TaskDefinition(
    name="solve",
    execution_level=0,
    execution_command="%executable% -i %file:input_deck%",
    input_file_ids=[file_ids["input_deck"], file_ids["script"]],
    output_file_ids=[file_ids["results"]],
    ...,
)
```

## Querying Files

```python
files = project_api.get_files()
files = project_api.get_files(name="results")
files = project_api.get_files(content_status="available")
```
""".strip()
