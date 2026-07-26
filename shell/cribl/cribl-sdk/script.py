# default
import argparse
import asyncio
import inspect
import yaml
from datetime import datetime as _dt
from getpass import getpass as _get_password
from pathlib import Path
from zoneinfo import ZoneInfo as _zone_info

# cribl specific libraries
from cribl_control_plane import CriblControlPlane
from cribl_control_plane.models import (
    Security,
    CreateInputInputTCP,
    CreateInputTypeTCP,
    CreateInputTypeRawUDP,
    CreateInputInputRawUDP,
)


# ==========================================================
# Command line arguments
# ==========================================================

parser = argparse.ArgumentParser(
    description="Create or delete Cribl sources from a YAML configuration. Supports interactive authentication or via .env file. When nothing is provided it tries to onboard from the './sources.yaml' file and uses interactive authentication"
)

parser.add_argument(
    "-e",
    "--env-file",
    required=False,
    metavar="FILE",
    help=".env file containing: 'ONPREM_USERNAME', 'ONPREM_PASSWORD' and 'ONPREM_CRIBL_URL' (E.g: 'http://192.168.111.111:9000')",
)

parser.add_argument(
    "-s",
    "--sources-file",
    required=False,
    default=Path.cwd() / "sources.yaml",
    type=Path,
    metavar="FILE",
    help="Path to the YAML file containing source definitions. Required for delete mode; defaults to ./sources.yaml for create mode.",
)

parser.add_argument(
    "-d",
    "--delete",
    nargs="?",
    const="__MISSING__",
    default=None,
    metavar="FILE",
    help="Delete matching sources from the specified YAML file instead of creating them. Usage: --delete ./sources.yaml",
)

args = parser.parse_args()


if args.delete == "__MISSING__":
    parser.error("-d/--delete requires a file path, e.g. --delete ./sources.yaml")

if args.delete is not None:
    args.sources_file = Path(args.delete)


# ==========================================================
# Configuration
# ==========================================================

def load_credentials():
    """Load credentials either from an environment file or interactively."""

    if args.env_file:
        # load .env file
        from dotenv import load_dotenv
        from os import getenv

        load_dotenv(args.env_file)

        try:
            variables = {
                "ONPREM_USERNAME": "username",
                "ONPREM_PASSWORD": "password",
                "ONPREM_CRIBL_URL": "cribl_url",
            }

            for key in variables.keys():
                value = getenv(key)
                print(f"{key}: {'*****' if value else 'NOT SET'}")
                if not value:
                    raise KeyError(key)

            username = getenv("ONPREM_USERNAME")
            password = getenv("ONPREM_PASSWORD")
            cribl_url = getenv("ONPREM_CRIBL_URL")

        except KeyError as missing_key:
            raise KeyError(f"Missing required key {missing_key} in {args.env_file}") from missing_key

    else:
        username = input("Cribl username: ")
        cribl_url = input("Cribl URL (E.g. http://192.168.111.111:9000): ")
        password = _get_password("Cribl password: ")

    return username, password, cribl_url


USERNAME, PASSWORD, CRIBL_URL = load_credentials()

BASE_URL = f"{CRIBL_URL}/api/v1"
SOURCES_FILE = args.sources_file


# ==========================================================
# Utility helpers
# ==========================================================

async def invoke_sdk_method(method, *args, **kwargs):
    """Invoke SDK methods regardless of whether they are async or sync."""
    result = method(*args, **kwargs)
    if inspect.isawaitable(result):
        return await result
    return result


def source_port(source):
    return getattr(source, "port", None)


def normalize_port(port):
    if port is None:
        return None
    try:
        return int(float(port))
    except (TypeError, ValueError):
        return port


def source_protocol(source):
    return getattr(source, "type", None)


def source_id(source):
    return getattr(source, "id", None)


def describe_source(name, protocol, port):
    return f"{name} ({protocol}:{port})"


# ==========================================================
# Authentication
# ==========================================================

async def authenticate():
    client = CriblControlPlane(server_url=BASE_URL)

    response = await client.auth.tokens.get_async(
        username=USERNAME,
        password=PASSWORD,
    )

    token = response.result.token
    security = Security(bearer_auth=token)

    return CriblControlPlane(
        server_url=BASE_URL,
        security=security,
    )


# ==========================================================
# Load YAML file
# ==========================================================

def load_sources(yaml_file: Path):
    if not yaml_file.is_file():
        raise FileNotFoundError(f"YAML file not found: {yaml_file}")

    with yaml_file.open("r", encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}

    return config.get("categories", {})


# ==========================================================
# Build Cribl Source object
# ==========================================================

def build_source(source_name, source_config):
    protocol = source_config["protocol"].lower()
    port = source_config["port"]

    if protocol == "tcp":
        return CreateInputInputTCP(
            id=source_name,
            type=CreateInputTypeTCP.TCP,
            host="0.0.0.0",
            port=port,
        )

    elif protocol == "udp":
        return CreateInputInputRawUDP(
            id=source_name,
            type=CreateInputTypeRawUDP.RAW_UDP,
            host="0.0.0.0",
            port=port,
        )

    else:
        raise ValueError(f"Unsupported protocol '{protocol}' for source '{source_name}'")


# ==========================================================
# Existing source check
# ==========================================================

async def find_source_by_name_and_port(client, source_name, port):
    response = await client.sources.list_async()

    if not response.items:
        return None

    target_port = normalize_port(port)

    for source in response.items:
        if source_id(source) != source_name:
            continue

        if normalize_port(source_port(source)) == target_port:
            return source

    return None


async def source_exists(client, source_id_value, port):
    return (await find_source_by_name_and_port(client, source_id_value, port)) is not None


# ==========================================================
# Create source(s)
# ==========================================================

async def create_sources(client):
    sources = load_sources(SOURCES_FILE)
    created_sources = []

    for name, config in sources.items():
        print(f"\nChecking source: {name}")

        if await source_exists(client, name, config["port"]):
            print(f"SKIP: Source already exists: {describe_source(name, config['protocol'].upper(), config['port'])}")
            continue

        source = build_source(name, config)

        await invoke_sdk_method(client.sources.create, request=source)

        created_sources.append(
            {
                "name": name,
                "protocol": config["protocol"].upper(),
                "port": config["port"],
            }
        )

        print(
            f"CREATED: {name} "
            f"{config['protocol'].upper()}:{config['port']}"
        )

    return created_sources


# ==========================================================
# Delete source(s)
# ==========================================================

async def delete_sources(client):
    sources = load_sources(SOURCES_FILE)
    deletions = []

    for name, config in sources.items():
        print(f"\nChecking source: {name}")
        existing_source = await find_source_by_name_and_port(client, name, config["port"])

        if not existing_source:
            print(f"SKIP: No matching source found for {describe_source(name, config['protocol'].upper(), config['port'])}")
            continue

        deletions.append(
            {
                "name": name,
                "protocol": config["protocol"].upper(),
                "port": config["port"],
                "existing": existing_source,
            }
        )

    if not deletions:
        print("\nNo matching sources found to delete.")
        return []

    print("\nThe following source(s) will be deleted:")
    for item in deletions:
        print(f" - {describe_source(item['name'], item['protocol'], item['port'])}")

    confirm = input("\nAre you sure? Type 'delete' or 'd' to confirm: ").strip().lower()
    if confirm not in ["delete","d"]:
        print("Deletion cancelled.")
        return []

    deleted_sources = []

    for item in deletions:
        existing_source = item["existing"]
        existing_id = source_id(existing_source)

        delete_callable = getattr(client.sources, "delete_async", None) or getattr(client.sources, "delete", None)
        if delete_callable is None:
            raise AttributeError("The SDK client does not expose a sources.delete method")

        delete_attempts = [
            ((existing_id,), {}),
            ((), {"id": existing_id}),
            ((), {"source_id": existing_id}),
            ((), {"request": existing_id}),
        ]

        deleted = False
        last_error = None

        for delete_args, delete_kwargs in delete_attempts:
            try:
                await invoke_sdk_method(delete_callable, *delete_args, **delete_kwargs)
                deleted = True
                break
            except TypeError as exc:
                last_error = exc

        if not deleted:
            raise last_error if last_error else RuntimeError(f"Failed to delete source '{existing_id}'")

        deleted_sources.append(
            {
                "name": item["name"],
                "protocol": item["protocol"],
                "port": item["port"],
            }
        )

        print(f"DELETED: {describe_source(item['name'], item['protocol'], item['port'])}")

    return deleted_sources


# ==========================================================
# Commit configuration
# ==========================================================

async def commit_changes(client, changed_sources, action):
    current_datetime = _dt.now(_zone_info("Europe/Berlin")).strftime("%Y%m%d_%H%M%S")

    source_summary = " | ".join(
        [
            f"{s['name']} ({s['protocol']}:{s['port']})"
            for s in changed_sources
        ]
    )

    response_message = (
        f"Datetime: {current_datetime} - "
        f"Automated source deployment - "
        f"{action} sources: {source_summary}"
    )

    response = await invoke_sdk_method(
        client.versions.commits.create,
        message=response_message,
        files=["."],
    )

    if not response.items:
        raise RuntimeError("Commit failed")

    commit_id = response.items[0].commit

    print(f"\nCommit created: {commit_id}")

    return commit_id, response_message


# ==========================================================
# Main
# ==========================================================

async def main():
    print("Authenticating to Cribl...")

    client = await authenticate()

    print("Connected successfully")

    if args.delete:
        changed_sources = await delete_sources(client)
        action = "Deleted"
    else:
        changed_sources = await create_sources(client)
        action = "Created"

    if not changed_sources:
        print("\nNo changes required.")
        return

    commit_id, response_message = await commit_changes(client, changed_sources, action)

    print(f"Configuration committed successfully: {commit_id}")
    print(f"Commit message: {response_message}")


# ==========================================================
# Entry point
# ==========================================================

if __name__ == "__main__":
    try:
        asyncio.run(main())

    except Exception as e:
        print(f"\nERROR: {e}")