import argparse
import asyncio
import inspect
import json
from datetime import datetime as _dt
from getpass import getpass as _get_password
from pathlib import Path
from typing import Any, Mapping
from zoneinfo import ZoneInfo as _zone_info

import yaml

# Cribl-specific libraries
from cribl_control_plane import CriblControlPlane
from cribl_control_plane.models import (
    CreateInputInputRawUDP,
    CreateInputInputTCP,
    CreateInputTypeRawUDP,
    CreateInputTypeTCP,
    Security,
)


SUPPORTED_RESOURCE_TYPES = {"sources", "destinations"}
RESOURCE_TYPE_ALIASES = {
    "source": "sources",
    "sources": "sources",
    "destination": "destinations",
    "destinations": "destinations",
}

ERROR_LOG_FILE = Path.cwd() / "error_output.log"


# ==========================================================
# Command-line arguments
# ==========================================================


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Create or delete Cribl sources or destinations from a YAML "
            "configuration. Authentication can be interactive or loaded from "
            "an .env file."
        )
    )

    parser.add_argument(
        "-e",
        "--env-file",
        required=False,
        metavar="FILE",
        help=(
            ".env file containing ONPREM_USERNAME, ONPREM_PASSWORD, and "
            "ONPREM_CRIBL_URL, for example http://192.168.111.111:9000"
        ),
    )

    parser.add_argument(
        "-s",
        "--sources-file",
        "--resources-file",
        dest="resources_file",
        required=False,
        default=Path.cwd() / "sources.yaml",
        type=Path,
        metavar="FILE",
        help=(
            "Path to the YAML file containing Cribl resource definitions. "
            "Defaults to ./sources.yaml."
        ),
    )

    parser.add_argument(
        "-d",
        "--delete",
        nargs="?",
        const="__MISSING__",
        default=None,
        metavar="FILE",
        help=(
            "Delete matching resources from the specified YAML file instead "
            "of creating them. Example: --delete ./sources.yaml"
        ),
    )

    parsed_args = parser.parse_args()

    if parsed_args.delete == "__MISSING__":
        parser.error("-d/--delete requires a file path, e.g. --delete ./sources.yaml")

    if parsed_args.delete is not None:
        parsed_args.resources_file = Path(parsed_args.delete)

    return parsed_args


# ==========================================================
# Configuration and authentication
# ==========================================================


def load_credentials(env_file: str | None) -> tuple[str, str, str]:
    """Load credentials from an environment file or prompt interactively."""

    if env_file:
        from os import getenv

        from dotenv import load_dotenv

        load_dotenv(env_file)

        required_variables = (
            "ONPREM_USERNAME",
            "ONPREM_PASSWORD",
            "ONPREM_CRIBL_URL",
        )

        values: dict[str, str] = {}
        for key in required_variables:
            value = getenv(key)
            print(f"{key}: {'*****' if value else 'NOT SET'}")
            if not value:
                raise KeyError(f"Missing required key '{key}' in {env_file}")
            values[key] = value

        return (
            values["ONPREM_USERNAME"],
            values["ONPREM_PASSWORD"],
            values["ONPREM_CRIBL_URL"],
        )

    username = input("Cribl username: ")
    cribl_url = input("Cribl URL (e.g. http://192.168.111.111:9000): ")
    password = _get_password("Cribl password: ")

    return username, password, cribl_url


async def authenticate(username: str, password: str, cribl_url: str) -> CriblControlPlane:
    base_url = f"{cribl_url.rstrip('/')}/api/v1"
    client = CriblControlPlane(server_url=base_url)

    response = await client.auth.tokens.get_async(
        username=username,
        password=password,
    )

    token = response.result.token
    security = Security(bearer_auth=token)

    return CriblControlPlane(
        server_url=base_url,
        security=security,
    )


# ==========================================================
# YAML loading and validation
# ==========================================================


def normalize_resource_type(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            "'cribl_resource_type' must be set to 'sources' or 'destinations'"
        )

    normalized = RESOURCE_TYPE_ALIASES.get(value.strip().lower())
    if normalized not in SUPPORTED_RESOURCE_TYPES:
        raise ValueError(
            f"Unsupported cribl_resource_type '{value}'. "
            "Expected 'sources' or 'destinations'."
        )

    return normalized


def _merge_resource_section(
    definitions: dict[str, dict[str, dict[str, Any]]],
    resource_type: str,
    resources: Mapping[str, Any],
    section_name: str,
) -> None:
    """Validate and merge one source or destination section."""

    if not isinstance(resources, Mapping):
        raise ValueError(
            f"The resources in {section_name} for '{resource_type}' must be a mapping"
        )

    target = definitions.setdefault(resource_type, {})

    for resource_name, resource_config in resources.items():
        if not isinstance(resource_name, str) or not resource_name.strip():
            raise ValueError(
                f"Every resource in {section_name} must have a non-empty string name"
            )
        if not isinstance(resource_config, Mapping):
            raise ValueError(
                f"Configuration for '{resource_name}' in {section_name} "
                "must be a mapping"
            )
        if resource_name in target:
            raise ValueError(
                f"Duplicate {resource_type[:-1]} name '{resource_name}' "
                f"found in {section_name}"
            )

        target[resource_name] = dict(resource_config)


def load_resource_definitions(
    yaml_file: Path,
) -> dict[str, dict[str, dict[str, Any]]]:
    """Load source and destination definitions from one YAML file.

    The preferred combined structure is::

        categories:
          - cribl_resource_type: sources
            my_source:
              type: tcp
              host: 0.0.0.0
              port: 5140

          - cribl_resource_type: destinations
            my_destination:
              type: devnull

    The function also accepts these older forms:

        categories:
          cribl_resource_type: sources
          sources:
            my_source:
              protocol: tcp
              port: 5140

    and::

        categories:
          sources:
            my_source:
              type: tcp
              port: 5140
          destinations:
            my_destination:
              type: devnull
    """

    if not yaml_file.is_file():
        raise FileNotFoundError(f"YAML file not found: {yaml_file}")

    with yaml_file.open("r", encoding="utf-8") as file_handle:
        document = yaml.safe_load(file_handle) or {}

    if not isinstance(document, Mapping):
        raise ValueError("The YAML document root must be a mapping")

    categories = document.get("categories")
    if not isinstance(categories, (Mapping, list)):
        raise ValueError(
            "The YAML file must contain 'categories' as a mapping or a list "
            "of source/destination mappings"
        )

    sections = categories if isinstance(categories, list) else [categories]
    definitions: dict[str, dict[str, dict[str, Any]]] = {}

    for index, section in enumerate(sections, start=1):
        section_name = f"categories[{index - 1}]" if isinstance(categories, list) else "categories"

        if not isinstance(section, Mapping):
            raise ValueError(f"{section_name} must be a mapping")

        configured_type = section.get("cribl_resource_type")
        if configured_type is None and len(sections) == 1:
            configured_type = document.get("cribl_resource_type")

        if configured_type is not None:
            resource_type = normalize_resource_type(configured_type)

            # Accept either a nested block such as `sources: {...}` or the
            # direct list-section form used by the supplied YAML file.
            nested_resources = section.get(resource_type)
            if nested_resources is not None:
                resources = nested_resources
            else:
                resources = {
                    key: value
                    for key, value in section.items()
                    if key != "cribl_resource_type"
                }

            _merge_resource_section(
                definitions,
                resource_type,
                resources,
                section_name,
            )
            continue

        # A mapping may contain explicit `sources` and `destinations` blocks
        # without a cribl_resource_type discriminator.
        explicit_type_found = False
        for resource_type in ("sources", "destinations"):
            resources = section.get(resource_type)
            if resources is None:
                continue

            explicit_type_found = True
            _merge_resource_section(
                definitions,
                resource_type,
                resources,
                f"{section_name}.{resource_type}",
            )

        if explicit_type_found:
            continue

        # Backward compatibility: a flat categories mapping is treated as
        # a source section.
        print(
            "WARNING: 'cribl_resource_type' is missing. "
            "Inferred resource type as 'sources'."
        )
        _merge_resource_section(
            definitions,
            "sources",
            section,
            section_name,
        )

    definitions = {
        resource_type: resources
        for resource_type, resources in definitions.items()
        if resources
    }

    if not definitions:
        raise ValueError(f"No sources or destinations are defined in {yaml_file}")

    return definitions


# ==========================================================
# Utility helpers
# ==========================================================


async def invoke_sdk_method(method, *args, **kwargs):
    """Invoke SDK methods regardless of whether they are async or sync."""
    result = method(*args, **kwargs)
    if inspect.isawaitable(result):
        return await result
    return result


def normalize_port(port: Any) -> Any:
    if port is None:
        return None
    try:
        return int(float(port))
    except (TypeError, ValueError):
        return port


def resource_id(resource: Any) -> Any:
    return getattr(resource, "id", None)


def resource_port(resource: Any) -> Any:
    return getattr(resource, "port", None)


def configured_protocol(config: Mapping[str, Any]) -> str:
    value = config.get("protocol", config.get("type", "unknown"))
    return str(value).upper()


def describe_resource(name: str, config: Mapping[str, Any]) -> str:
    protocol = configured_protocol(config)
    port = config.get("port")
    endpoint = protocol if port is None else f"{protocol}:{port}"
    return f"{name} ({endpoint})"


def extract_http_status_code(exception: Exception) -> int | None:
    """Extract an HTTP status code from a Cribl SDK exception."""

    candidates = (
        getattr(exception, "status_code", None),
        getattr(getattr(exception, "raw_response", None), "status_code", None),
        getattr(getattr(exception, "response", None), "status_code", None),
    )

    for candidate in candidates:
        if candidate is None:
            continue
        try:
            return int(candidate)
        except (TypeError, ValueError):
            continue

    return None


def extract_http_response_body(exception: Exception) -> str:
    """Extract the response body from a Cribl SDK exception."""

    body = getattr(exception, "body", None)
    if body is None:
        raw_response = getattr(exception, "raw_response", None)
        body = getattr(raw_response, "text", None)
    if body is None:
        response = getattr(exception, "response", None)
        body = getattr(response, "text", None)

    if isinstance(body, bytes):
        return body.decode("utf-8", errors="replace")
    if body is None:
        return ""
    return str(body)


def log_non_200_response(
    exception: Exception,
    *,
    operation: str,
    yaml_file: Path,
    resource_type: str,
    resource_name: str,
    resource_config: Mapping[str, Any],
) -> bool:
    """Append a non-200 HTTP response and its YAML entry to the error log.

    The log is written as a sequence of YAML documents. Logging failures are
    reported as warnings and never replace the original API exception.
    """

    status_code = extract_http_status_code(exception)
    if status_code is None or 200 <= status_code < 300:
        return False

    raw_response = getattr(exception, "raw_response", None)
    request = getattr(raw_response, "request", None)

    log_record: dict[str, Any] = {
        "timestamp": _dt.now(_zone_info("Europe/Berlin")).isoformat(),
        "operation": operation,
        "http_status_code": status_code,
        "http_method": getattr(request, "method", None),
        "request_url": (
            str(getattr(request, "url", ""))
            if request is not None
            else None
        ),
        "error_type": type(exception).__name__,
        "error_message": str(exception),
        "response_body": extract_http_response_body(exception),
        "yaml_file": str(yaml_file.resolve()),
        "yaml_configuration_entry": {
            "cribl_resource_type": resource_type,
            resource_name: dict(resource_config),
        },
    }

    try:
        with ERROR_LOG_FILE.open("a", encoding="utf-8") as log_handle:
            log_handle.write("---\n")
            yaml.safe_dump(
                log_record,
                log_handle,
                sort_keys=False,
                allow_unicode=True,
                default_flow_style=False,
            )
    except OSError as log_error:
        print(
            "WARNING: Could not write HTTP error details to "
            f"{ERROR_LOG_FILE}: {log_error}"
        )
        return False

    print(
        f"ERROR LOGGED: HTTP {status_code} response for "
        f"{resource_type[:-1]} '{resource_name}' written to {ERROR_LOG_FILE}"
    )
    return True


def extract_allowed_resource_types(exception: Exception) -> set[str] | None:
    """Extract the server-side ``type`` enum from a Cribl API error.

    Cribl SDK releases can expose connector models that are newer than the
    connected Cribl deployment. In that situation, the API returns a JSON
    Schema enum error containing the connector types supported by the server.
    """

    body = getattr(exception, "body", None)
    if not isinstance(body, str) or not body.strip():
        return None

    try:
        outer_error = json.loads(body)
    except (TypeError, ValueError, json.JSONDecodeError):
        return None

    validation_error = outer_error.get("message")
    if isinstance(validation_error, str):
        try:
            validation_error = json.loads(validation_error)
        except (TypeError, ValueError, json.JSONDecodeError):
            return None

    if not isinstance(validation_error, list):
        return None

    for item in validation_error:
        if not isinstance(item, Mapping):
            continue

        path = item.get("dataPath", item.get("instancePath"))
        params = item.get("params")
        if path != "/type" or not isinstance(params, Mapping):
            continue

        allowed_values = params.get("allowedValues")
        if not isinstance(allowed_values, list):
            continue

        normalized_values = {
            str(value).strip()
            for value in allowed_values
            if str(value).strip()
        }
        return normalized_values or None

    return None


def resource_api(client: CriblControlPlane, resource_type: str):
    api = getattr(client, resource_type, None)
    if api is None:
        raise AttributeError(
            f"The SDK client does not expose a '{resource_type}' API"
        )
    return api


async def list_resources(client: CriblControlPlane, resource_type: str):
    api = resource_api(client, resource_type)
    list_callable = getattr(api, "list_async", None) or getattr(api, "list", None)
    if list_callable is None:
        raise AttributeError(
            f"The SDK client does not expose a {resource_type}.list method"
        )

    response = await invoke_sdk_method(list_callable)
    if response is None:
        return []

    # The current SDK wraps list results in response.result.items. Retain a
    # direct response.items fallback for compatibility with older SDK builds.
    direct_items = getattr(response, "items", None)
    if direct_items is not None:
        return direct_items or []

    result = getattr(response, "result", None)
    return getattr(result, "items", None) or []


# ==========================================================
# Build Cribl resource objects
# ==========================================================


def build_source(source_name: str, source_config: Mapping[str, Any]):
    protocol_value = source_config.get("protocol")

    # Allow complete SDK request definitions in addition to the TCP/UDP shorthand.
    if protocol_value is None and source_config.get("type"):
        request = dict(source_config)
        request.setdefault("id", source_name)
        return request

    if protocol_value is None:
        raise ValueError(
            f"Source '{source_name}' must define 'protocol' or a complete SDK 'type'"
        )

    protocol = str(protocol_value).lower()
    if "port" not in source_config:
        raise ValueError(f"Source '{source_name}' must define 'port'")

    port = source_config["port"]
    host = str(source_config.get("host", "0.0.0.0"))

    if protocol == "tcp":
        return CreateInputInputTCP(
            id=source_name,
            type=CreateInputTypeTCP.TCP,
            host=host,
            port=port,
        )

    if protocol == "udp":
        return CreateInputInputRawUDP(
            id=source_name,
            type=CreateInputTypeRawUDP.RAW_UDP,
            host=host,
            port=port,
        )

    raise ValueError(
        f"Unsupported source protocol '{protocol}' for source '{source_name}'"
    )


def build_destination(
    destination_name: str,
    destination_config: Mapping[str, Any],
) -> dict[str, Any]:
    """Build a destination request from a complete SDK destination definition.

    Destination models differ substantially by connector. The YAML entry must
    therefore contain its Cribl SDK discriminator, such as ``type: syslog``,
    together with all fields required by that destination type.
    """

    if not destination_config.get("type"):
        raise ValueError(
            f"Destination '{destination_name}' must define its Cribl SDK 'type'"
        )

    request = dict(destination_config)
    request.setdefault("id", destination_name)
    return request


def build_resource(
    resource_type: str,
    resource_name: str,
    resource_config: Mapping[str, Any],
):
    if resource_type == "sources":
        return build_source(resource_name, resource_config)
    if resource_type == "destinations":
        return build_destination(resource_name, resource_config)
    raise ValueError(f"Unsupported resource type '{resource_type}'")


# ==========================================================
# Existing resource checks
# ==========================================================


async def find_resource(
    client: CriblControlPlane,
    resource_type: str,
    name: str,
    config: Mapping[str, Any],
):
    expected_port = normalize_port(config.get("port"))

    for existing_resource in await list_resources(client, resource_type):
        if resource_id(existing_resource) != name:
            continue

        # Resource IDs are unique. When a port is provided, also verify it to
        # preserve the matching behavior of the original source script.
        if expected_port is None:
            return existing_resource

        if normalize_port(resource_port(existing_resource)) == expected_port:
            return existing_resource

    return None


async def resource_exists(
    client: CriblControlPlane,
    resource_type: str,
    name: str,
    config: Mapping[str, Any],
) -> bool:
    return (
        await find_resource(client, resource_type, name, config)
    ) is not None


# ==========================================================
# Create resources
# ==========================================================


async def create_resources(
    client: CriblControlPlane,
    resource_type: str,
    resources: Mapping[str, Mapping[str, Any]],
    yaml_file: Path,
) -> list[dict[str, Any]]:
    created_resources: list[dict[str, Any]] = []
    api = resource_api(client, resource_type)
    create_callable = getattr(api, "create_async", None) or getattr(api, "create", None)
    server_supported_types: set[str] | None = None

    if create_callable is None:
        raise AttributeError(
            f"The SDK client does not expose a {resource_type}.create method"
        )

    for name, config in resources.items():
        print(f"\nChecking {resource_type[:-1]}: {name}")

        configured_type = str(config.get("type", "")).strip()
        if (
            server_supported_types is not None
            and configured_type
            and configured_type not in server_supported_types
        ):
            print(
                "SKIP: "
                f"{resource_type[:-1].capitalize()} type '{configured_type}' "
                "is not supported by this Cribl deployment."
            )
            continue

        try:
            already_exists = await resource_exists(
                client,
                resource_type,
                name,
                config,
            )
        except Exception as exc:
            error_logged = log_non_200_response(
                exc,
                operation="check_existing_resource",
                yaml_file=yaml_file,
                resource_type=resource_type,
                resource_name=name,
                resource_config=config,
            )
            if error_logged:
                status_code = extract_http_status_code(exc)
                print(
                    f"SKIP: HTTP {status_code} while checking "
                    f"{resource_type[:-1]} '{name}'. Continuing with the next entry."
                )
                continue
            raise

        if already_exists:
            print(f"SKIP: Resource already exists: {describe_resource(name, config)}")
            continue

        request = build_resource(resource_type, name, config)

        try:
            # CHECK: Checks payload
            print(json.dumps(request, indent=2, default=str))
            await invoke_sdk_method(create_callable, request=request)
        except Exception as exc:
            error_logged = log_non_200_response(
                exc,
                operation="create_resource",
                yaml_file=yaml_file,
                resource_type=resource_type,
                resource_name=name,
                resource_config=config,
            )

            allowed_types = extract_allowed_resource_types(exc)
            if (
                allowed_types is not None
                and configured_type
                and configured_type not in allowed_types
            ):
                server_supported_types = allowed_types
                print(
                    "SKIP: "
                    f"{resource_type[:-1].capitalize()} type '{configured_type}' "
                    "exists in the installed SDK but is not supported by "
                    f"this Cribl deployment ({len(allowed_types)} types accepted)."
                )
                continue

            if error_logged:
                status_code = extract_http_status_code(exc)
                print(
                    f"SKIP: HTTP {status_code} while creating "
                    f"{resource_type[:-1]} '{name}'. Continuing with the next entry."
                )
                continue

            raise

        created_resources.append(
            {
                "resource_type": resource_type,
                "name": name,
                "protocol": configured_protocol(config),
                "port": config.get("port"),
            }
        )

        print(f"CREATED: {describe_resource(name, config)}")

    return created_resources


# ==========================================================
# Delete resources
# ==========================================================


async def delete_resources(
    client: CriblControlPlane,
    resource_type: str,
    resources: Mapping[str, Mapping[str, Any]],
    yaml_file: Path,
) -> list[dict[str, Any]]:
    deletions: list[dict[str, Any]] = []

    for name, config in resources.items():
        print(f"\nChecking {resource_type[:-1]}: {name}")
        try:
            existing_resource = await find_resource(
                client,
                resource_type,
                name,
                config,
            )
        except Exception as exc:
            error_logged = log_non_200_response(
                exc,
                operation="check_resource_before_delete",
                yaml_file=yaml_file,
                resource_type=resource_type,
                resource_name=name,
                resource_config=config,
            )
            if error_logged:
                status_code = extract_http_status_code(exc)
                print(
                    f"SKIP: HTTP {status_code} while checking "
                    f"{resource_type[:-1]} '{name}' before deletion. "
                    "Continuing with the next entry."
                )
                continue
            raise

        if not existing_resource:
            print(f"SKIP: No matching resource found for {describe_resource(name, config)}")
            continue

        deletions.append(
            {
                "name": name,
                "protocol": configured_protocol(config),
                "port": config.get("port"),
                "config": dict(config),
                "existing": existing_resource,
            }
        )

    if not deletions:
        print(f"\nNo matching {resource_type} found to delete.")
        return []

    print(f"\nThe following {resource_type} will be deleted:")
    for item in deletions:
        print(f" - {describe_resource(item['name'], item['config'])}")

    confirm = input("\nAre you sure? Type 'delete' or 'd' to confirm: ").strip().lower()
    if confirm not in {"delete", "d"}:
        print("Deletion cancelled.")
        return []

    api = resource_api(client, resource_type)
    delete_callable = getattr(api, "delete_async", None) or getattr(api, "delete", None)
    if delete_callable is None:
        raise AttributeError(
            f"The SDK client does not expose a {resource_type}.delete method"
        )

    deleted_resources: list[dict[str, Any]] = []

    for item in deletions:
        existing_id = resource_id(item["existing"])
        if not existing_id:
            raise ValueError(
                f"Existing {resource_type[:-1]} '{item['name']}' has no ID"
            )

        delete_attempts = [
            ((), {"id": existing_id}),
            ((existing_id,), {}),
            ((), {"source_id": existing_id}),
            ((), {"destination_id": existing_id}),
            ((), {"request": existing_id}),
        ]

        deleted = False
        skip_after_http_error = False
        last_error: TypeError | None = None

        for delete_args, delete_kwargs in delete_attempts:
            try:
                await invoke_sdk_method(
                    delete_callable,
                    *delete_args,
                    **delete_kwargs,
                )
                deleted = True
                break
            except TypeError as exc:
                last_error = exc
            except Exception as exc:
                error_logged = log_non_200_response(
                    exc,
                    operation="delete_resource",
                    yaml_file=yaml_file,
                    resource_type=resource_type,
                    resource_name=item["name"],
                    resource_config=item["config"],
                )
                if error_logged:
                    status_code = extract_http_status_code(exc)
                    print(
                        f"SKIP: HTTP {status_code} while deleting "
                        f"{resource_type[:-1]} '{item['name']}'. "
                        "Continuing with the next entry."
                    )
                    skip_after_http_error = True
                    break
                raise

        if skip_after_http_error:
            continue

        if not deleted:
            if last_error:
                raise last_error
            raise RuntimeError(f"Failed to delete resource '{existing_id}'")

        deleted_resources.append(
            {
                "resource_type": resource_type,
                "name": item["name"],
                "protocol": item["protocol"],
                "port": item["port"],
            }
        )

        print(f"DELETED: {describe_resource(item['name'], item['config'])}")

    return deleted_resources


# ==========================================================
# Commit configuration
# ==========================================================


def changed_resource_description(resource: Mapping[str, Any]) -> str:
    protocol = resource.get("protocol", "UNKNOWN")
    port = resource.get("port")
    endpoint = protocol if port is None else f"{protocol}:{port}"
    return f"{resource['name']} ({endpoint})"


def changed_resources_summary(
    changed_resources: list[dict[str, Any]],
) -> str:
    grouped: dict[str, list[str]] = {}

    for resource in changed_resources:
        resource_type = str(resource["resource_type"])
        grouped.setdefault(resource_type, []).append(
            changed_resource_description(resource)
        )

    return " || ".join(
        f"{resource_type}: " + " | ".join(resources)
        for resource_type, resources in grouped.items()
    )


async def commit_changes(
    client: CriblControlPlane,
    changed_resources: list[dict[str, Any]],
    action: str,
) -> tuple[str, str]:
    current_datetime = _dt.now(_zone_info("Europe/Berlin")).strftime(
        "%Y%m%d_%H%M%S"
    )

    resource_summary = changed_resources_summary(changed_resources)
    changed_types = {
        str(resource["resource_type"])
        for resource in changed_resources
    }

    if len(changed_types) == 1:
        resource_type = next(iter(changed_types))
        deployment_description = f"Automated {resource_type[:-1]} deployment"
        action_description = f"{action} {resource_type}"
    else:
        deployment_description = "Automated Cribl resource deployment"
        action_description = f"{action} resources"

    response_message = (
        f"Datetime: {current_datetime} - "
        f"{deployment_description} - "
        f"{action_description}: {resource_summary}"
    )

    commits_api = client.versions.commits
    create_commit = getattr(commits_api, "create_async", None) or getattr(
        commits_api,
        "create",
        None,
    )
    if create_commit is None:
        raise AttributeError("The SDK client does not expose a commits.create method")

    response = await invoke_sdk_method(
        create_commit,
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


async def main() -> None:
    args = parse_arguments()
    resource_definitions = load_resource_definitions(args.resources_file)
    username, password, cribl_url = load_credentials(args.env_file)

    for resource_type, resources in resource_definitions.items():
        print(
            f"Loaded {len(resources)} {resource_type} "
            f"from {args.resources_file}"
        )

    print("Authenticating to Cribl...")
    client = await authenticate(username, password, cribl_url)
    print("Connected successfully")

    action = "Deleted" if args.delete else "Created"
    changed_resources: list[dict[str, Any]] = []

    for resource_type in ("sources", "destinations"):
        resources = resource_definitions.get(resource_type)
        if not resources:
            continue

        print(f"\nProcessing {resource_type}...")

        if args.delete:
            changed = await delete_resources(
                client,
                resource_type,
                resources,
                args.resources_file,
            )
        else:
            changed = await create_resources(
                client,
                resource_type,
                resources,
                args.resources_file,
            )

        changed_resources.extend(changed)

    if not changed_resources:
        print("\nNo changes required.")
        return

    commit_id, response_message = await commit_changes(
        client,
        changed_resources,
        action,
    )

    print(f"Configuration committed successfully: {commit_id}")
    print(f"Commit message: {response_message}")


# ==========================================================
# Entry point
# ==========================================================


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as exc:
        print(f"\nERROR: {exc}")