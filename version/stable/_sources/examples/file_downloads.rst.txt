HPS file download
=================

Use ``download_hps_file`` to download one complete stored file instead of a
bounded set of monitor messages. See :ref:`ref_getting_started` to start
the MCP server and connect to HPS first.

Prerequisites
-------------

- An authenticated HPS connection with permission to read the project file
- Available HPS data-transfer services and a working data-transfer worker
- A writable destination directory on the machine running the MCP server

Your download is saved on the machine that runs the MCP server. With a remote
MCP server, the destination is not your chat client filesystem. The PyHPS
client manages the data-transfer worker, so you do not need a separate
transfer script.

Project file download
---------------------

Ask your assistant:

.. code-block:: text

   Enable the file tools and download file <file-id> from project <project-id>
   into D:/HPS/downloads. Show download progress in bytes and percentage
   when the total size is known. Do not overwrite an existing file.

The assistant calls ``enable_tools(tags="files")`` and then
``download_hps_file``. To discover file IDs, enable the ``objects`` group and
query ``get_objects`` with ``object_type="files"``.

Tool arguments
--------------

``project_id`` and ``file_id``
    Identify the project and file record to download.

``target_directory``
    Specify the local directory on the MCP server machine. The tool creates
    the directory if necessary. Relative paths use the server's working directory.

``filename``
    Optionally override the file's evaluation path with a single filename.
    Provide this override if the evaluation path contains directories or
    wildcards. Absolute filenames, directory components, and unsafe characters
    are rejected.

``overwrite``
    Defaults to ``False``. Set it to ``True`` only to explicitly replace an
    existing destination file.

Task result file downloads
--------------------------

Task result files have their own file records. Use the task's
``output_file_ids`` to select the actual result. A job ID or an empty
output-file definition does not identify the files to download:

.. code-block:: text

   Find the output files for task <task-id> in project <project-id>.
   Download its complete file.out into D:/HPS/downloads as tyre-solve.out.

The assistant retrieves the task with ``get_objects(object_type="tasks")``,
queries its output files with ``get_objects(object_type="files")``, and calls
``download_hps_file`` with the chosen file ID. The tool downloads one file per
call and reports an error when no stored content is available.

Progress and results
--------------------

Clients that request MCP progress notifications receive downloaded-byte
updates and the expected total when known. Unknown-size transfers report
initial and final byte counts without a total. Clients without progress
support can still download files.

The transfer runs in a worker thread so it does not block the server's event
loop. Files are staged in the destination directory and checked before
publication. Failed transfers leave existing destination files unchanged.

A successful result contains:

.. code-block:: json

   {
     "success": true,
     "file_id": "<file-id>",
     "path": "D:/HPS/downloads/tyre-solve.out",
     "size": 4096
   }

Failures return ``success=false`` and an ``error`` message. File contents are
not embedded in the tool response.

Executable example
------------------

The repository includes ``examples/04_download_file.py``. It connects to an
already-running MCP server and prints progress updates:

.. code-block:: text

   python examples/04_download_file.py <project-id> <file-id> D:/HPS/downloads

Use ``--endpoint`` for another MCP URL, ``--filename`` for a filename override,
and ``--overwrite`` only when replacement is intended.