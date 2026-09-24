#!/usr/bin/env python3
import os
import uuid

# === Configuration ===
FIRST_OUTPUT = "first_parts.txt"
LAST_OUTPUT = "last_parts.txt"
INDEX_OUTPUT = "index.txt"
CHUNK_SIZE = 100  # number of characters, not bytes
EXCLUDE_EXTENSIONS = {".py"}  # Skip Python files
EXCLUDE_FILES = {FIRST_OUTPUT, LAST_OUTPUT, INDEX_OUTPUT, os.path.basename(__file__)}

def process_file(filepath, chunk_size=CHUNK_SIZE):
    """Read the first and last characters of an ASCII Base64 file."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    # Base64 is ASCII, so a character occupies exactly one byte.
    with open(filepath, "rb") as f:
        start_part = f.read(chunk_size)
        f.seek(0, os.SEEK_END)
        file_size = f.tell()

        if file_size <= chunk_size:
            end_part = start_part
        else:
            f.seek(-chunk_size, os.SEEK_END)
            end_part = f.read(chunk_size)

    return start_part.decode("ascii"), end_part.decode("ascii")


def main():
    current_dir = os.getcwd()

    with (
        open(FIRST_OUTPUT, "w", encoding="utf-8") as first_out,
        open(LAST_OUTPUT, "w", encoding="utf-8") as last_out,
        open(INDEX_OUTPUT, "w", encoding="utf-8") as index_out,
    ):
        for filename in os.listdir(current_dir):
            if filename in EXCLUDE_FILES:
                continue  # Skip output files and the script itself
            if os.path.splitext(filename)[1] in EXCLUDE_EXTENSIONS:
                continue  # Skip file extensions 
            
            filepath = os.path.join(current_dir, filename)
            if not os.path.isfile(filepath):
                continue  # Skip directories

            try:
                guid = str(uuid.uuid4())
                start_part, end_part = process_file(filepath)
                
                # Write results with GUID
                first_out.write(f"{guid}\t{filename}\t{start_part}\n")
                last_out.write(f"{guid}\t{filename}\t{end_part}\n")
                index_out.write(f"{guid}\t{filename}\n")

            except Exception as e:
                print(f"[ERROR] File: {filename} — {e}")


if __name__ == "__main__":
    main()
