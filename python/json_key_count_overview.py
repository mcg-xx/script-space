# Used dataset for testing: https://swimlane-pyattck.s3.us-west-2.amazonaws.com/generated_attck_data.json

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


def preserve_raw_string(value):
    """
    Preserve the string content without stripping whitespace.

    Control characters such as:
        \\n
        \\r
        \\t

    are converted back to their escaped representation for output.

    Example:
        Python string:  hello\\nworld
        Output string: hello\\nworld
    """
    if not isinstance(value, str):
        return value

    return (
        value
        .replace("\\", "\\\\")
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )


def stream_keys_with_ijson(file_path):
    """
    Streaming version using ijson (memory efficient).

    Yields:
        (key, level, path)
    """
    total_size = os.path.getsize(file_path)
    last_percent = -1

    with open(file_path, "rb") as f:
        parser = ijson.parse(f)

        for prefix, event, value in parser:
            percent = int((f.tell() / total_size) * 100)

            if percent != last_percent:
                print(
                    f"\rProgress: {percent}%",
                    end="",
                    flush=True
                )
                last_percent = percent

            if event == "map_key":
                level = prefix.count(".") + 1

                # ijson does not give us the same path structure as
                # traverse_json(), so construct a simple path here.
                path = [("root", None), (value, "JSON")]

                yield value, level, path

            elif event == "string":
                # IMPORTANT:
                # Do NOT use .strip().
                #
                # We need the original string unchanged.
                s = value

                # Only inspect the string after removing whitespace
                # temporarily. The original value itself is untouched.
                test_value = s.lstrip()

                if test_value.startswith("{") or test_value.startswith("["):
                    try:
                        parsed = json.loads(s)

                        level = prefix.count(".") + 1

                        yield from traverse_json(
                            parsed,
                            level
                        )

                    except (json.JSONDecodeError, TypeError):
                        pass


def traverse_json(obj, level=1, path=None, current_kind="JSON"):
    if path is None:
        path = [("root", None)]

    if isinstance(obj, dict):
        for key, value in obj.items():

            # DO NOT strip or modify key.
            key_path = path + [(key, current_kind)]

            yield key, level, key_path

            yield from traverse_json(
                value,
                level + 1,
                key_path,
                "JSON"
            )

    elif isinstance(obj, list):
        for item in obj:
            yield from traverse_json(
                item,
                level,
                path,
                "Array"
            )

    elif isinstance(obj, str):

        test_value = obj.lstrip()

        if test_value.startswith("{") or test_value.startswith("["):
            try:
                parsed = json.loads(obj)

                if isinstance(parsed, (dict, list)):
                    yield from traverse_json(
                        parsed,
                        level,
                        path,
                        "Stringified JSON"
                    )

            except json.JSONDecodeError:
                pass


def format_path(path):
    parts = []

    for i, (name, kind) in enumerate(path):
        if i == 0:
            parts.append(str(name))
        elif kind:
            parts.append(f"{preserve_raw_string(str(name))} ({kind})")
        else:
            parts.append(preserve_raw_string(str(name)))

    return " => ".join(parts)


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

            print(
                f"\rReading Progress: {percent}%",
                end="",
                flush=True
            )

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

    for idx, (key, level, path) in enumerate(all_keys, 1):

        percent = int((idx / total_keys) * 100)

        print(f"\rProcessing: {percent}%",end="",flush=True)

        yield key, level, path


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
    key_counter = defaultdict(int)

    summary = defaultdict(
        lambda: defaultdict(
            lambda: {
                "count": 0,
                "paths": defaultdict(int)
            }
        )
    )

    with open(output_file, "w", encoding="utf-8") as out:

        for key, level, path in generator:

            # Preserve the key exactly as it is.
            raw_key = preserve_raw_string(str(key))

            key_counter[(level, raw_key)] += 1

            summary[raw_key][level]["count"] += 1

            summary[raw_key][level]["paths"][format_path(path)] += 1

            count = key_counter[(level, raw_key)]

            out.write(f"Level {level}: {raw_key}-{count}\n")

        # Summary Section
        out.write("\n" + "=" * 60 + "\n")
        out.write("SUMMARY REPORT\n")
        out.write("=" * 60 + "\n\n")

        for key in sorted(summary):

            total = sum(
                v["count"]
                for v in summary[key].values()
            )

            out.write(
                f"{key} → Total: {total}\n"
            )

            for level in sorted(summary[key]):

                info = summary[key][level]

                for path, count in sorted(info["paths"].items()):
                    out.write(
                        f"    Level {level}: "
                        f"{count} ({path})\n"
                    )

            out.write("\n")

    print("\n\nDone.")
    print("Output written to:", output_file)


if __name__ == "__main__":
    main()
