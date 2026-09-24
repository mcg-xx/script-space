#!/usr/bin/env python3

import argparse
import os
import random
import string
import base64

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
    """Create a Base64 file of exactly size_bytes (a multiple of four)."""
    if size_bytes < 0 or size_bytes % 4:
        raise ValueError("Base64 file size must be a nonnegative multiple of 4 bytes")

    raw_bytes_needed = size_bytes // 4 * 3

    # Every chunk is divisible by three, so padding never occurs between chunks.
    chunk_size = 1024 * 1024 - 1
    remaining = raw_bytes_needed

    with open(filename, "wb") as f:
        while remaining > 0:
            write_size = min(chunk_size, remaining)
            random_data = os.urandom(write_size)
            encoded_data = base64.b64encode(random_data)
            f.write(encoded_data)
            remaining -= write_size

def main():
    parser = argparse.ArgumentParser(
        description=(
            "Generate random Base64 files with sizes in the requested range. "
            "Each file size is an exact multiple of 4 bytes, as Base64 requires."
        )
    )
    parser.add_argument("--fileamount_min","--fami", type=int, required=True, help="Minimum number of files.")
    parser.add_argument("--fileamount_max","--fama", type=int, required=True, help="Maximum number of files.")
    parser.add_argument("--filecontext_min","--fcmi", type=str, required=True, help="Minimum file size (e.g., 1MB or 1GB).")
    parser.add_argument("--filecontext_max","--fcma", type=str, required=True, help="Maximum file size (e.g., 500MB or 2GB).")

    args = parser.parse_args()

    min_size = parse_size(args.filecontext_min)
    max_size = parse_size(args.filecontext_max)
    if min_size > max_size:
        raise ValueError("filecontext_min cannot be larger than filecontext_max")

    file_count = random.randint(args.fileamount_min, args.fileamount_max)
    print(f"Creating {file_count} random Base64 files...")

    for i in range(file_count):
        filename = random_filename()
        filesize = random.randint(min_size // 4, max_size // 4) * 4
        print(f"[{i+1}/{file_count}] Creating {filename} ({filesize / (1024*1024):.2f} MB)...")
        create_random_base64_file(filename, filesize)

    print("✅ File generation complete.")

if __name__ == "__main__":
    main()
    
# ./random_file_amount_and_size_generator.py --fileamount_min 5 --fileamount_max 20 --filecontext_min 20MB --filecontext_max 100MB
