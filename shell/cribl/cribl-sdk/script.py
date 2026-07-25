import asyncio
import yaml
import argparse
from getpass import getpass as _get_password
from datetime import datetime as _dt
from zoneinfo import ZoneInfo as _zone_info
from cribl_control_plane import CriblControlPlane
from cribl_control_plane.models import (
    Security,
    CreateInputInputTCP,
    CreateInputTypeTCP,
    CreateInputTypeRawUDP,
    CreateInputInputRawUDP
)


# ==========================================================
# Command line arguments
# ==========================================================

parser = argparse.ArgumentParser(
    description="Create Cribl sources from a YAML configuration.\nSupports interactive authentication or via .env file"
)

parser.add_argument(
    "-e",
    "--env",
    required=False,
    metavar="FILE",
    help=f".env file containing:'ONPREM_USERNAME','ONPREM_PASSWORD' and 'ONPREM_CRIBL_URL' (E.g: 'http://192.168.111.111:9000')"
)

args = parser.parse_args()

# ==========================================================
# Configuration
# ==========================================================

def load_credentials():
    """Load credentials either from an environment file or interactively."""

    if args.env:
        # load .env file
        from dotenv import load_dotenv
        from os import getenv
        load_dotenv()
        
        try:
            variables = {
                "ONPREM_USERNAME":"username",
                "ONPREM_PASSWORD":"password",
                "ONPREM_CRIBL_URL":"cribl_url"
            }

            for key in variables.keys():
                value = getenv(key)
                print(f"{key}: {"*****" if value else 'NOT SET'}")
                if value:
                    pass
                else:
                    raise KeyError(key)
            
            username = getenv("ONPREM_USERNAME")
            password = getenv("ONPREM_PASSWORD")
            cribl_url = getenv("ONPREM_CRIBL_URL")
                    
        except KeyError as missing_key:
            print(f"Missing required key {missing_key} in {args.env}")

    else:
        username = input("Cribl username: ")
        cribl_url = input("Cribl URL (E.g. http://192.168.111.111:9000): ")
        password = _get_password("Cribl password: ")

    return username, password, cribl_url


USERNAME, PASSWORD, CRIBL_URL = load_credentials()

BASE_URL = f"{CRIBL_URL}/api/v1"

YAML_FILE = "sources.yaml"

BASE_URL = f"{CRIBL_URL}/api/v1"


# ==========================================================
# Authentication
# ==========================================================

async def authenticate():

    client = CriblControlPlane(server_url=BASE_URL)

    response = await client.auth.tokens.get_async(
        username=USERNAME,
        password=PASSWORD
    )

    token = response.result.token

    security = Security(bearer_auth=token)

    return CriblControlPlane(
        server_url=BASE_URL,
        security=security
    )


# ==========================================================
# Load YAML file
# ==========================================================

def load_sources():

    with open(YAML_FILE, "r") as f:
        config = yaml.safe_load(f)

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

async def source_exists(client, source_id):

    response = await client.sources.list_async()

    if not response.items:
        return False

    for source in response.items:
        if source.id == source_id:
            return True

    return False


# ==========================================================
# Create source(s)
# ==========================================================

async def create_source(client):

    sources = load_sources()
    created_sources = []

    for name, config in sources.items():
        print(f"\nChecking source: {name}")

        if await source_exists(client, name):
            print(f"SKIP: Source already exists: {name}")
            continue

        source = build_source(name, config)

        client.sources.create(request=source)

        created_sources.append(
            {
                "name": name,
                "protocol": config["protocol"].upper(),
                "port": config["port"]
            }
        )

        print(
            f"CREATED: {name} "
            f"{config['protocol'].upper()}:{config['port']}"
        )

    return created_sources


# ==========================================================
# Commit configuration
# ==========================================================

async def commit_changes(client, created_sources):

    # current_datetime = _dt.now(_zone_info('Europe/Berlin')).isoformat()
    current_datetime = _dt.now(_zone_info('Europe/Berlin')).strftime("%Y%m%d_%H%M%S")
    
    source_summary = " | ".join(
        [
            f"{s['name']} ({s['protocol']}:{s['port']})"
            for s in created_sources
        ]
    )
    
    response_message = (
        f"Datetime: {current_datetime} - "
        f"Automated source deployment - "
        f"Created sources: {source_summary}"
    )

    response = client.versions.commits.create(
        message=response_message,
        files=["."]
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

    created_sources = await create_source(client)

    if not created_sources:
        print("\nNo changes required.")
        return

    _commit_id, _response_message = await commit_changes(client, created_sources)

    print(f"Configuration committed successfully: {_commit_id}")
    print(f"Commit message: {_response_message}")

# ==========================================================
# Entry point
# ==========================================================

if __name__ == "__main__":
    try:
        asyncio.run(main())

    except Exception as e:
        print(f"\nERROR: {e}")