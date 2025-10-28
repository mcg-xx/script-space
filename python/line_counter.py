import os
import argparse
from pathlib import Path
import sys

def count_lines_in_file(file_path):
    """Return line count of a file."""
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            return sum(1 for _ in f)
    except Exception as e:
        return f"Error: {e}"

def list_line_counts(base_path='.', depth='*'):
    """List line counts for files up to a specified depth with progress output."""
    result = []
    max_depth = None if depth == '*' else int(depth)

    # Collect all files first for progress tracking
    all_files = []
    for root, _, files in os.walk(base_path):
        rel_path = os.path.relpath(root, base_path)
        current_depth = 0 if rel_path == '.' else rel_path.count(os.sep) + 1
        if max_depth is not None and current_depth > max_depth:
            continue
        for file in files:
            all_files.append(os.path.join(root, file))

    total_files = len(all_files)
    if total_files == 0:
        print("No files found.")
        return result

    # Process files with progress indicator
    for i, file_path in enumerate(all_files, start=1):
        line_count = count_lines_in_file(file_path)
        result.append((file_path, line_count))

        progress = (i / total_files) * 100
        sys.stdout.write(f"\rProcessing: {progress:.2f}% ({i}/{total_files})")
        sys.stdout.flush()

    print()
    return result

def main():
    parser = argparse.ArgumentParser(
        description="List line counts for files in a directory. Supports depth, sorting, and output to text."
    )
    parser.add_argument(
        '--depth',
        type=str,
        default='0',
        help="Set depth for subdirectories (use '*' for all, or integer ≥ 1)."
    )
    parser.add_argument(
        '--path',
        type=str,
        default='.',
        help="Base directory path."
    )
    parser.add_argument(
        '--sort_word_lines',
        type=str,
        choices=['asc', 'desc', 'none'],
        default='desc',
        help="Sort by line count: 'asc', 'desc' (default), or 'none'."
    )
    parser.add_argument(
        '--sort_path',
        type=str,
        choices=['asc', 'desc', 'none'],
        default='none',
        help="Sort by path: 'asc', 'desc', or 'none' (default)."
    )
    parser.add_argument(
        '--output_text',
        type=str,
        default=None,
        help="Write results to a text file (e.g., output.txt). Overwrites if exists."
    )

    args = parser.parse_args()

    if args.depth != '*' and not args.depth.isdigit():
        print("Depth must be '*' or a positive integer.")
        return

    base_path = Path(args.path).expanduser().resolve()
    if not base_path.exists() or not base_path.is_dir():
        print(f"Invalid path: {base_path}")
        return

    counts = list_line_counts(str(base_path), args.depth)

    # Sorting logic
    if args.sort_word_lines != 'none':
        numeric_counts = [(p, l) for p, l in counts if isinstance(l, int)]

        if args.sort_path != 'none':
            counts_sorted = sorted(
                numeric_counts,
                key=lambda x: x[0],
                reverse=(args.sort_path == 'desc')
            )
        else:
            counts_sorted = numeric_counts

        counts_sorted = sorted(
            counts_sorted,
            key=lambda x: x[1],
            reverse=(args.sort_word_lines == 'desc')
        )
        counts = counts_sorted
    else:
        if args.sort_path != 'none':
            counts = sorted(
                counts,
                key=lambda x: x[0],
                reverse=(args.sort_path == 'desc')
            )

    # Output to console
    for path, lines in counts:
        print(f"{path}: {lines}")

    # Output to text file if requested
    if args.output_text:
        output_file = Path(args.output_text).expanduser().resolve()
        with open(output_file, 'w', encoding='utf-8') as f:
            for path, lines in counts:
                f.write(f"{path}: {lines}\n")
        print(f"\nResults written to: {output_file}")

if __name__ == '__main__':
    main()
