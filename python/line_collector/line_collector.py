from pathlib import Path
from typing import Iterable
import argparse
import sys


def get_first_line(file_path: Path) -> str:
    """Return the first line of a file, or an error message if it cannot be read."""
    try:
        with file_path.open("r", encoding="utf-8", errors="replace") as file:
            return file.readline().rstrip("\r\n")
    except OSError as error:
        return f"<ERROR: Could not read file: {error}>"


def get_complete_file_content(file_path: Path) -> str:
    """Return the complete file content, or an error message if it cannot be read."""
    try:
        return file_path.read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        return f"<ERROR: Could not read file: {error}>"


def split_path_arguments(raw_values: Iterable[str]) -> list[str]:
    """
    Convert arguments like:
        ["sysmon,windows-event"]
    or:
        ["sysmon", "windows-event"]
    into:
        ["sysmon", "windows-event"]
    """
    paths: list[str] = []

    for raw_value in raw_values:
        for value in raw_value.split(","):
            path = value.strip()

            if path:
                paths.append(path)

    return paths


def ensure_path_is_inside_root(path: Path, root_dir: Path, original_value: str) -> None:
    """
    Ensure the include path is inside root_dir.

    The script only scans files inside root_dir, so include paths outside root_dir
    would otherwise never be matched.
    """
    try:
        path.relative_to(root_dir)
    except ValueError as error:
        raise ValueError(
            f"Include path is outside the scanned root directory: {original_value}"
        ) from error


def resolve_include_directories(
    root_dir: Path,
    directory_args: Iterable[str],
) -> list[Path]:
    """
    Resolve include directories.

    Relative paths are resolved relative to root_dir.
    Absolute paths are used as-is.

    Raises an error if a path does not exist or is not a directory.
    """
    resolved_directories: list[Path] = []

    for directory_arg in split_path_arguments(directory_args):
        directory_path = Path(directory_arg)

        if not directory_path.is_absolute():
            directory_path = root_dir / directory_path

        directory_path = directory_path.resolve()

        if not directory_path.exists():
            raise FileNotFoundError(
                f"include_all_from_directory path was not found: {directory_arg}"
            )

        if not directory_path.is_dir():
            raise NotADirectoryError(
                f"include_all_from_directory path is not a directory: {directory_arg}"
            )

        ensure_path_is_inside_root(directory_path, root_dir, directory_arg)

        resolved_directories.append(directory_path)

    return resolved_directories


def resolve_include_files(
    root_dir: Path,
    file_args: Iterable[str],
) -> set[Path]:
    """
    Resolve include files.

    Relative paths are resolved relative to root_dir.
    Absolute paths are used as-is.

    Raises an error if a path does not exist or is not a file.
    """
    resolved_files: set[Path] = set()

    for file_arg in split_path_arguments(file_args):
        file_path = Path(file_arg)

        if not file_path.is_absolute():
            file_path = root_dir / file_path

        file_path = file_path.resolve()

        if not file_path.exists():
            raise FileNotFoundError(
                f"include_all_from_file path was not found: {file_arg}"
            )

        if not file_path.is_file():
            raise IsADirectoryError(
                f"include_all_from_file path is not a file: {file_arg}"
            )

        ensure_path_is_inside_root(file_path, root_dir, file_arg)

        resolved_files.add(file_path)

    return resolved_files


def is_inside_directory(file_path: Path, directory_path: Path) -> bool:
    """Return True if file_path is inside directory_path."""
    try:
        file_path.relative_to(directory_path)
        return True
    except ValueError:
        return False


def should_include_complete_file(
    file_path: Path,
    include_directories: list[Path],
    include_files: set[Path],
) -> bool:
    """Return True if the complete content of this file should be written."""
    if file_path in include_files:
        return True

    return any(
        is_inside_directory(file_path, include_directory)
        for include_directory in include_directories
    )


def write_first_lines(
    root_dir: Path,
    output_file: Path,
    include_all_from_directories: Iterable[str],
    include_all_from_files: Iterable[str],
) -> None:
    root_dir = root_dir.resolve()
    output_file = output_file.resolve()

    if not root_dir.exists():
        raise FileNotFoundError(f"Root directory was not found: {root_dir}")

    if not root_dir.is_dir():
        raise NotADirectoryError(f"Root path is not a directory: {root_dir}")

    include_directories = resolve_include_directories(
        root_dir=root_dir,
        directory_args=include_all_from_directories,
    )

    include_files = resolve_include_files(
        root_dir=root_dir,
        file_args=include_all_from_files,
    )

    files = sorted(path.resolve() for path in root_dir.rglob("*") if path.is_file())

    with output_file.open("w", encoding="utf-8", newline="\n") as output:
        for file_path in files:
            # Avoid including the output file itself if it is inside the scanned folder.
            if file_path == output_file:
                continue

            relative_name = file_path.relative_to(root_dir)

            if should_include_complete_file(
                file_path=file_path,
                include_directories=include_directories,
                include_files=include_files,
            ):
                content = get_complete_file_content(file_path)
            else:
                content = get_first_line(file_path)

            output.write("######\n")
            output.write(f"## {relative_name.as_posix()}\n")
            output.write("######\n\n")
            output.write(content)

            if not content.endswith("\n"):
                output.write("\n")

            output.write("\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Write the first line of every file in a directory tree to one file. "
            "Optionally include complete file contents from specific directories "
            "or specific files."
        )
    )

    parser.add_argument(
        "root_dir",
        nargs="?",
        default=".",
        help="Directory to scan. Defaults to the current directory.",
    )

    parser.add_argument(
        "-o",
        "--output",
        default="first_lines.txt",
        help="Output file name. Defaults to first_lines.txt.",
    )

    parser.add_argument(
        "--include_all_from_directory",
        "--include-all-from-directory",
        "-iafd",
        action="append",
        default=[],
        help=(
            "Comma-separated directory paths whose files should be fully included. "
            "Relative paths are resolved from root_dir. "
            "Example: --include_all_from_directory 'sysmon,windows-event'"
        ),
    )

    parser.add_argument(
        "--include_all_from_file",
        "--include-all-from-file",
        "-iaff",
        action="append",
        default=[],
        help=(
            "Comma-separated file paths whose complete contents should be included. "
            "Relative paths are resolved from root_dir. "
            "Example: --include_all_from_file 'config.json,rules/sysmon.xml'"
        ),
    )

    args = parser.parse_args()

    try:
        write_first_lines(
            root_dir=Path(args.root_dir),
            output_file=Path(args.output),
            include_all_from_directories=args.include_all_from_directory,
            include_all_from_files=args.include_all_from_file,
        )
    except (
        FileNotFoundError,
        NotADirectoryError,
        IsADirectoryError,
        ValueError,
    ) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()