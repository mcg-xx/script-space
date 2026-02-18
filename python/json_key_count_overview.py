# Used dataset: https://swimlane-pyattck.s3.us-west-2.amazonaws.com/generated_attck_data.json
import sys
import os
import json
from collections import defaultdict

# Try to import ijson (streaming)
try:
    import ijson
    HAS_IJSON = True
except ImportError:
    HAS_IJSON = False


def stream_keys_with_ijson(file_path):
    """
    Streaming version using ijson (memory efficient).
    Yields (key, level)
    """
    total_size = os.path.getsize(file_path)
    last_percent = -1

    with open(file_path, 'rb') as f:
        parser = ijson.parse(f)

        for prefix, event, value in parser:
            percent = int((f.tell() / total_size) * 100)

            if percent != last_percent:
                print(f"\rProgress: {percent}%", end="", flush=True)
                last_percent = percent

            if event == "map_key":
                level = prefix.count('.') + 1
                yield value, level


def traverse_json(obj, level=1):
    """
    Recursive generator fallback (standard json).
    Yields (key, level)
    """
    if isinstance(obj, dict):
        for key, value in obj.items():
            yield key, level
            yield from traverse_json(value, level + 1)

    elif isinstance(obj, list):
        for item in obj:
            yield from traverse_json(item, level)


def load_and_process_standard(file_path):
    file_size = os.path.getsize(file_path)
    processed = 0

    print("Reading file...")

    content = ""
    with open(file_path, "r", encoding="utf-8") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            content += chunk
            processed += len(chunk)
            percent = int((processed / file_size) * 100)
            print(f"\rReading Progress: {percent}%", end="", flush=True)

    print("\nParsing JSON...")

    try:
        data = json.loads(content)

    except json.JSONDecodeError as e:
        print("\n\n❌ JSON PARSE ERROR")
        print("-" * 60)
        print(f"Message : {e.msg}")
        print(f"Line    : {e.lineno}")
        print(f"Column  : {e.colno}")
        print(f"CharPos : {e.pos}")
        print("-" * 60)

        start = max(e.pos - 80, 0)
        end = min(e.pos + 80, len(content))
        snippet = content[start:end]
        pointer_position = e.pos - start

        print("\nContext around error:\n")
        print(snippet)
        print(" " * pointer_position + "^")
        print("\n")

        sys.exit(1)

    all_keys = list(traverse_json(data))
    total_keys = len(all_keys)

    for idx, (key, level) in enumerate(all_keys, 1):
        percent = int((idx / total_keys) * 100)
        print(f"\rProcessing: {percent}%", end="", flush=True)
        yield key, level


def main():
    if len(sys.argv) != 3:
        print("Usage: python script.py <input.json> <output.txt>")
        sys.exit(1)

    input_file = sys.argv[1]
    output_file = sys.argv[2]

    print("\nStarting processing...\n")

    if HAS_IJSON:
        print("Using streaming mode (ijson detected)\n")
        generator = stream_keys_with_ijson(input_file)
    else:
        print("ijson not found — using standard json mode\n")
        generator = load_and_process_standard(input_file)

    # Counters
    key_counter = defaultdict(int)  # (level, key) -> count
    summary = defaultdict(lambda: defaultdict(int))  # key -> level -> count

    with open(output_file, "w", encoding="utf-8") as out:
        for key, level in generator:
            key_counter[(level, key)] += 1
            summary[key][level] += 1

            count = key_counter[(level, key)]
            out.write(f"Level {level}: {key}-{count}\n")

        # 🔥 Summary Section
        out.write("\n" + "=" * 60 + "\n")
        out.write("SUMMARY REPORT\n")
        out.write("=" * 60 + "\n\n")

        for key in sorted(summary.keys()):
            total = sum(summary[key].values())
            out.write(f"{key} → Total: {total}\n")

            for level in sorted(summary[key].keys()):
                out.write(f"    Level {level}: {summary[key][level]}\n")

            out.write("\n")

    print("\n\nDone.")
    print("Output written to:", output_file)


if __name__ == "__main__":
    main()
