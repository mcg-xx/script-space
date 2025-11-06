#!/usr/bin/env python3
import argparse
import os
import random
import string
import base64
import math

def parse_size(size_str):
    """Convert size string like '10MB' or '1GB' into bytes."""
    size_str = size_str.strip().upper()
    if size_str.endswith("MB"):
        return int(size_str[:-2]) * 1024 * 1024
    elif size_str.endswith("GB"):
        return int(size_str[:-2]) * 1024 * 1024 * 1024
    else:
        raise ValueError("Size must end with MB or GB (e.g., 5MB, 1GB)")

def random_filename(length=12):
    """Generate a random filename."""
    return ''.join(random.choices(string.ascii_letters + string.digits, k=length)) + ".bin"

def create_random_base64_file(filename, size_bytes):
    """
    Create a file with Base64-encoded random bytes of a specific size.
    Ensures the final file size is approximately `size_bytes`.
    """
    # Base64 increases size by ~4/3
    raw_bytes_needed = math.ceil(size_bytes * 3 / 4)

    chunk_size = 1024 * 1024  # 1 MB of raw bytes
    remaining = raw_bytes_needed

    with open(filename, "wb") as f:
        while remaining > 0:
            write_size = min(chunk_size, remaining)
            random_data = os.urandom(write_size)
            encoded_data = base64.b64encode(random_data)
            f.write(encoded_data)
            remaining -= write_size

    # Truncate to exact size (in case Base64 rounding overshoots)
    with open(filename, "ab") as f:
        f.truncate(size_bytes)

def main():
    parser = argparse.ArgumentParser(description="Generate random Base64 files with specified sizes.")
    parser.add_argument("--fileamount_min", type=int, required=True, help="Minimum number of files.")
    parser.add_argument("--fileamount_max", type=int, required=True, help="Maximum number of files.")
    parser.add_argument("--filecontext_min", type=str, required=True, help="Minimum file size (e.g., 1MB or 1GB).")
    parser.add_argument("--filecontext_max", type=str, required=True, help="Maximum file size (e.g., 500MB or 2GB).")

    args = parser.parse_args()

    min_size = parse_size(args.filecontext_min)
    max_size = parse_size(args.filecontext_max)
    if min_size > max_size:
        raise ValueError("filecontext_min cannot be larger than filecontext_max")

    file_count = random.randint(args.fileamount_min, args.fileamount_max)
    print(f"Creating {file_count} random Base64 files...")

    for i in range(file_count):
        filename = random_filename()
        filesize = random.randint(min_size, max_size)
        print(f"[{i+1}/{file_count}] Creating {filename} ({filesize / (1024*1024):.2f} MB)...")
        create_random_base64_file(filename, filesize)

    print("✅ File generation complete.")

if __name__ == "__main__":
    main()
    
# ./hehe_file_generator_context_size.py --fileamount_min 5 --fileamount_max 20 --filecontext_min 20MB --filecontext_max 100MB