# Copyright (C) 2026 ANSYS, Inc. and/or its affiliates.
# SPDX-License-Identifier: Apache-2.0

#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""HPS object types reference."""

OBJECT_TYPES_TEXT = r"""
# PyHPS Object Types

All types are in `ansys.hps.client.jms` unless noted.

## Hierarchy

    Project → JobDefinition → Job (design point, has parameter values)
                  ↕                    ↕
            TaskDefinition        Task (auto-created per job)
                  ↕
              File (input/output)

## Project

Top-level container. Key fields: `name`, `priority` (int), `active` (bool),
`statistics` (dict with eval_status counts when `fields="all"`).

API: `JmsApi(client)` — `create_project`, `get_projects`, `update_project`,
`delete_project`. Pass `replace=True` to `create_project` to overwrite by name.

## JobDefinition

Blueprint linking parameter defs, task defs, and mappings. Key fields:
`name`, `active`, `parameter_definition_ids`, `task_definition_ids`,
`parameter_mapping_ids`.

## TaskDefinition

One execution step. **`name` and `execution_level` are mandatory.**

Key fields: `execution_command`, `execution_level` (int),
`software_requirements` (list of `Software`), `resource_requirements`
(`ResourceRequirements`), `max_execution_time` (float, seconds),
`input_file_ids`, `output_file_ids`, `success_criteria` (`SuccessCriteria`),
`use_execution_script`, `execution_script_id`, `store_output`.

## Job

A single evaluation (design point). Key fields: `name`,
`job_definition_id`, `values` (dict of param name → value),
`eval_status`, `fitness`, `note`, `priority`.

`eval_status` values: inactive, pending, prolog, running, evaluated,
failed, aborted, timeout. Default is `"inactive"`.

## Task

Auto-created per job (one per task definition). Key fields: `eval_status`,
`job_id`, `task_definition_id`, `input_file_ids`, `output_file_ids`,
`executed_command`, `host_id`.

## File

Registered in a project. Key fields: `name`, `evaluation_path` (filename
on evaluator), `type` (MIME), `src` (local upload path), `collect` (bool,
download after eval), `monitor` (bool, stream during eval).

## ParameterDefinition

Subtypes: `FloatParameterDefinition`, `IntParameterDefinition`,
`StringParameterDefinition`, `BoolParameterDefinition`.

Key fields: `name`, `mode` (`"input"` or `"output"`), `default`,
`lower_limit`, `upper_limit`, `units`, `value_list`.

## ParameterMapping

Binds a parameter to a location in a file. Key fields:
`parameter_definition_id`, `file_id`, `key_string`, `tokenizer`.

## Helper Types

- `Software(name, version)` — software requirement for a task definition.
- `ResourceRequirements(num_cores, memory, disk_space)` — resource limits
  (memory and disk_space in bytes).
- `SuccessCriteria(return_code, require_all_output_files,
  require_all_output_parameters)` — how to determine task success.

## API Classes

- `JmsApi(client)` — project-level operations (from `ansys.hps.client`).
- `ProjectApi(client, project_id)` — all operations within a project.
- `RmsApi(client)` — evaluators, scalers, compute resources
  (from `ansys.hps.client`).

**Python API:** All `get_*` methods accept `**query_params` directly
(e.g. `project_api.get_jobs(eval_status="evaluated", limit=10)`).

**MCP tools** (`get_objects`, `get_projects`, `get_task_definition_templates`):
common parameters (`name`, `fields`, `limit`, `offset`, `active`) are explicit
top-level arguments. Use `query_params` only for advanced filter operators.
See `get_doc("Filtering and Sorting")` for full syntax.
""".strip()
