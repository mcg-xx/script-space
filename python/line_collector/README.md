# Line collector

A small Python utility that scans a directory, including all subdirectories, and writes the first line of every file into a single output file.

It can also include the complete contents of selected directories or selected files.

## Output Format

Each file is written to the output file using this structure:

```text
######
## filename.txt
######

<first line or complete file content>
```

Example:

```text
######
## notes.txt
######

This is the first line.

######
## config.json
######

{"KEY1": "VALUE1"}

######
## sysmon/rule.xml
######

<full XML content here>
```

## Requirements

- Python 3.9 or newer
- No external dependencies

## Installation

Save the script as:

```text
line_collector.py
```

No package installation is required.

## Basic Usage

Scan the current directory and write the result to `first_lines.txt`:

```bash
python line_collector.py
```

Scan a specific directory:

```bash
python line_collector.py ./my_folder
```

Write to a custom output file:

```bash
python line_collector.py ./my_folder -o output.txt
```

## Include Complete Contents from Directories

By default, only the first line of each file is written.

Use `--include_all_from_directory` to include the full contents of every file inside one or more directories.

```bash
python line_collector.py ./my_folder \
  -o output.txt \
  --include_all_from_directory "sysmon,windows-event"
```

This means:

- files inside `sysmon/` are fully included
- files inside `windows-event/` are fully included
- all other files only contribute their first line

You can also pass the option multiple times:

```bash
python line_collector.py ./my_folder \
  -o output.txt \
  --include_all_from_directory sysmon \
  --include_all_from_directory windows-event
```

## Include Complete Contents from Files

Use `--include_all_from_file` to include the full contents of one or more specific files.

```bash
python line_collector.py ./my_folder \
  -o output.txt \
  --include_all_from_file "config.json"
```

Multiple files can be passed as a comma-separated list:

```bash
python line_collector.py ./my_folder \
  -o output.txt \
  --include_all_from_file "config.json,rules/custom.xml"
```

Or by using the option multiple times:

```bash
python line_collector.py ./my_folder \
  -o output.txt \
  --include_all_from_file config.json \
  --include_all_from_file rules/custom.xml
```

## Combine Directory and File Includes

You can combine both include options:

```bash
python line_collector.py ./my_folder \
  -o output.txt \
  --include_all_from_directory "sysmon,windows-event" \
  --include_all_from_file "config.json"
```

In this example:

- all files inside `sysmon/` are fully included
- all files inside `windows-event/` are fully included
- `config.json` is fully included
- all other files only contribute their first line

## Path Handling

Relative include paths are resolved from the scanned root directory.

For example:

```bash
python line_collector.py ./my_folder --include_all_from_file config.json
```

The script looks for:

```text
./my_folder/config.json
```

Absolute paths are also supported, but they must be inside the scanned root directory.

## Error Handling

The script exits immediately with an error if:

- the root directory does not exist
- the root path is not a directory
- a path passed to `--include_all_from_directory` does not exist
- a path passed to `--include_all_from_directory` is not a directory
- a path passed to `--include_all_from_file` does not exist
- a path passed to `--include_all_from_file` is not a file
- an include path points outside the scanned root directory

Example error:

```text
ERROR: include_all_from_file path was not found: config.json
```

The script returns exit code `1` when one of these validation errors occurs.

## Notes

- Files are processed recursively.
- Files are sorted by path before being written.
- The output file itself is skipped if it is located inside the scanned directory.
- Files are read using UTF-8 encoding.
- Invalid UTF-8 characters are replaced instead of causing the script to crash.
- File paths in the output are written relative to the scanned root directory.

## Command-Line Options

| Option | Description | Default |
| --- | --- | --- |
| `root_dir` | Directory to scan. | `.` |
| `-o`, `--output` | Output file path. | `first_lines.txt` |
| `--include_all_from_directory`, `--include-all-from-directory`, ``-iafd` | Directory or comma-separated directories whose files should be fully included. | none |
| `--include_all_from_file`, `--include-all-from-file`, `-iaff` | File or comma-separated files that should be fully included. | none |

## Example Project

Given this folder:

```text
my_folder/
├── config.json
├── notes.txt
├── sysmon/
│   └── rule.xml
└── windows-event/
    └── event.txt
```

Run:

```bash
python line_collector.py ./my_folder \
  -o output.txt \
  --include_all_from_directory sysmon \
  --include_all_from_file config.json
```

Result:

```text
######
## config.json
######

{
  "full": "content"
}

######
## notes.txt
######

This is only the first line.

######
## sysmon/rule.xml
######

<full XML content>

######
## windows-event/event.txt
######

Only the first line from this file.
```
