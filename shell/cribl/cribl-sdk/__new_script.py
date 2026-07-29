#!/usr/bin/env python3
"""Create, validate, or delete Cribl sources and destinations from YAML.

Creation is intentionally performed with an authenticated raw JSON request.
The generated Cribl SDK is still used for authentication, discovery, deletion,
and commits. This avoids losing connector fields when an SDK model and the
connected Cribl server expose slightly different schemas.
"""

from __future__ import annotations

import argparse
import asyncio
import inspect
import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime as _dt
from getpass import getpass as _get_password
from pathlib import Path
from typing import Any, Mapping
from zoneinfo import ZoneInfo as _zone_info

import yaml


SUPPORTED_RESOURCE_TYPES = {"sources", "destinations"}
RESOURCE_TYPE_ALIASES = {
    "source": "sources",
    "sources": "sources",
    "destination": "destinations",
    "destinations": "destinations",
}

CONTROL_FIELDS = {
    "cribl_skip",
    "cribl_skip_reason",
    "cribl_require_resolved",
    "cribl_require_resolved_reason",
}
PLACEHOLDER_PATTERN = re.compile(r"\bREPLACE(?:_[A-Z0-9]+)+\b", re.IGNORECASE)
UUID_PATTERN = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-"
    r"[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$"
)
REDACTED_VALUE = "***REDACTED***"
SENSITIVE_KEY_FRAGMENTS = (
    "password",
    "token",
    "secret",
    "apikey",
    "workspacekey",
    "connectionstring",
    "serviceaccountcredentials",
    "privatekey",
    "certificate",
    "encodedconfiguration",
)


@dataclass(frozen=True)
class CriblSession:
    """Authenticated SDK client plus values needed for raw API requests."""

    client: Any
    base_url: str
    token: str


class RawCriblHTTPError(Exception):
    """HTTP failure raised by a raw Cribl API request."""

    def __init__(
        self,
        *,
        status_code: int,
        body: str,
        method: str,
        url: str,
    ) -> None:
        self.status_code = status_code
        self.body = body
        self.http_method = method
        self.request_url = url
        super().__init__(
            f"API error occurred: Status {status_code}. Body: {body or '<empty>'}"
        )


# ==========================================================
# Command-line arguments
# ==========================================================


def default_resources_file() -> Path:
    """Prefer sources.yml when present, otherwise retain sources.yaml."""

    yml_file = Path.cwd() / "sources.yml"
    if yml_file.is_file():
        return yml_file
    return Path.cwd() / "sources.yaml"


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Create, validate, or delete Cribl sources and destinations from "
            "a YAML configuration. Authentication can be interactive or "
            "loaded from an .env file."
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
        default=default_resources_file(),
        type=Path,
        metavar="FILE",
        help=(
            "Path to the YAML file containing Cribl resource definitions. "
            "Defaults to ./sources.yml when present, otherwise ./sources.yaml."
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
            "of creating them. Example: --delete ./sources.yml"
        ),
    )

    parser.add_argument(
        "--validate-only",
        "--dry-run",
        action="store_true",
        help=(
            "Validate the YAML locally and show which entries would be ready, "
            "skipped, or rejected. No authentication or API calls are made."
        ),
    )

    parser.add_argument(
        "--allow-placeholders",
        action="store_true",
        help=(
            "Permit unresolved REPLACE_* values only for ordinary template "
            "entries. Entries marked cribl_require_resolved remain held because "
            "Cribl validates their credentials, identifiers, URLs, or external "
            "resources during creation."
        ),
    )

    parser.add_argument(
        "--request-timeout",
        type=float,
        default=60.0,
        metavar="SECONDS",
        help="Timeout for raw create requests. Defaults to 60 seconds.",
    )

    parser.add_argument(
        "--error-log",
        type=Path,
        default=Path.cwd() / "error_output.log",
        metavar="FILE",
        help="Path for YAML-formatted HTTP error records.",
    )

    parsed_args = parser.parse_args()

    if parsed_args.delete == "__MISSING__":
        parser.error("-d/--delete requires a file path, e.g. --delete ./sources.yml")

    if parsed_args.delete is not None:
        parsed_args.resources_file = Path(parsed_args.delete)

    if parsed_args.request_timeout <= 0:
        parser.error("--request-timeout must be greater than zero")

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


async def authenticate(
    username: str,
    password: str,
    cribl_url: str,
) -> CriblSession:
    """Authenticate with the SDK and retain the bearer token for raw POSTs."""

    # Imported lazily so --validate-only also works on systems where the SDK
    # is not installed.
    from cribl_control_plane import CriblControlPlane
    from cribl_control_plane.models import Security

    base_url = f"{cribl_url.rstrip('/')}/api/v1"
    unauthenticated_client = CriblControlPlane(server_url=base_url)

    response = await unauthenticated_client.auth.tokens.get_async(
        username=username,
        password=password,
    )

    token = response.result.token
    security = Security(bearer_auth=token)
    authenticated_client = CriblControlPlane(
        server_url=base_url,
        security=security,
    )

    return CriblSession(
        client=authenticated_client,
        base_url=base_url,
        token=token,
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
    """Load source and destination definitions from one YAML file."""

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
        section_name = (
            f"categories[{index - 1}]"
            if isinstance(categories, list)
            else "categories"
        )

        if not isinstance(section, Mapping):
            raise ValueError(f"{section_name} must be a mapping")

        configured_type = section.get("cribl_resource_type")
        if configured_type is None and len(sections) == 1:
            configured_type = document.get("cribl_resource_type")

        if configured_type is not None:
            resource_type = normalize_resource_type(configured_type)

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


def is_configured(value: Any) -> bool:
    return value not in (None, "", [], {})


def has_any(config: Mapping[str, Any], *keys: str) -> bool:
    return any(is_configured(config.get(key)) for key in keys)


def find_unresolved_placeholders(value: Any, path: str = "") -> list[str]:
    """Return YAML paths containing REPLACE_* template values."""

    matches: list[str] = []

    if isinstance(value, Mapping):
        for key, child_value in value.items():
            child_path = f"{path}.{key}" if path else str(key)
            matches.extend(find_unresolved_placeholders(child_value, child_path))
        return matches

    if isinstance(value, list):
        for index, child_value in enumerate(value):
            child_path = f"{path}[{index}]"
            matches.extend(find_unresolved_placeholders(child_value, child_path))
        return matches

    if isinstance(value, str) and PLACEHOLDER_PATTERN.search(value):
        matches.append(path or "<value>")

    return matches


def cleaned_request_config(config: Mapping[str, Any]) -> dict[str, Any]:
    """Remove local script-control fields before sending a request."""

    return {
        key: value
        for key, value in config.items()
        if key not in CONTROL_FIELDS
    }


def is_sensitive_key(key: Any) -> bool:
    """Return whether a configuration key commonly contains secret material."""

    normalized = re.sub(r"[^a-z0-9]", "", str(key).lower())
    return any(fragment in normalized for fragment in SENSITIVE_KEY_FRAGMENTS)


def redact_sensitive_values(value: Any) -> Any:
    """Create a recursively redacted copy for console and error-log output."""

    if isinstance(value, Mapping):
        redacted: dict[str, Any] = {}
        for key, child_value in value.items():
            if is_sensitive_key(key):
                redacted[str(key)] = REDACTED_VALUE
            else:
                redacted[str(key)] = redact_sensitive_values(child_value)
        return redacted

    if isinstance(value, list):
        return [redact_sensitive_values(item) for item in value]

    return value


def config_flag_enabled(value: Any) -> bool:
    """Interpret YAML booleans and common string equivalents consistently."""

    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def explicit_skip_reason(config: Mapping[str, Any]) -> str | None:
    if not config_flag_enabled(config.get("cribl_skip", False)):
        return None

    reason = config.get("cribl_skip_reason")
    if isinstance(reason, str) and reason.strip():
        return reason.strip()
    return "cribl_skip is enabled for this entry"


def required_resolved_reason(config: Mapping[str, Any]) -> str | None:
    """Return why unresolved values must never be sent for this entry."""

    if not config_flag_enabled(config.get("cribl_require_resolved", False)):
        return None

    reason = config.get("cribl_require_resolved_reason")
    if isinstance(reason, str) and reason.strip():
        return reason.strip()
    return (
        "cribl_require_resolved is enabled because this connector validates "
        "external values during creation"
    )


def placeholder_preview(placeholders: list[str], limit: int = 5) -> str:
    preview = ", ".join(placeholders[:limit])
    if len(placeholders) > limit:
        preview += f", ... (+{len(placeholders) - limit} more)"
    return preview


def placeholder_hold_reason(
    config: Mapping[str, Any],
    placeholders: list[str],
    *,
    allow_placeholders: bool,
) -> str | None:
    if not placeholders:
        return None

    forced_reason = required_resolved_reason(config)
    if forced_reason:
        return forced_reason

    if not allow_placeholders:
        return "unresolved REPLACE_* values are blocked by default"

    return None


def _quoted_javascript_literal(value: Any) -> bool:
    if not isinstance(value, str) or len(value) < 2:
        return False
    return value[0] == value[-1] and value[0] in {"'", '"', "`"}


def _literal_value(value: Any) -> str:
    text = str(value or "").strip()
    if _quoted_javascript_literal(text):
        return text[1:-1]
    return text


def validate_resource_config(
    resource_type: str,
    resource_name: str,
    config: Mapping[str, Any],
) -> list[str]:
    """Apply local checks derived from the connected server's error schema."""

    errors: list[str] = []
    connector_type = str(config.get("type", "")).strip()

    def require(*keys: str) -> None:
        for key in keys:
            if not is_configured(config.get(key)):
                errors.append(f"missing required field '{key}'")

    def validate_http_url(field: str) -> None:
        if not is_configured(config.get(field)):
            return
        value = _literal_value(config.get(field))
        if not value.lower().startswith(("http://", "https://")):
            errors.append(f"'{field}' must start with http:// or https://")

    def validate_json_object(field: str) -> None:
        if not is_configured(config.get(field)):
            return
        value = config.get(field)
        if not isinstance(value, str):
            errors.append(f"'{field}' must be a JSON string containing an object")
            return
        try:
            parsed_value = json.loads(value)
        except json.JSONDecodeError as exc:
            errors.append(
                f"'{field}' must contain valid JSON: {exc.msg} "
                f"(line {exc.lineno}, column {exc.colno})"
            )
            return
        if not isinstance(parsed_value, Mapping):
            errors.append(f"'{field}' JSON must contain an object at its root")

    def require_manual_aws_credentials() -> None:
        auth_method = str(config.get("awsAuthenticationMethod", "auto")).strip()
        if auth_method == "manual":
            require("awsApiKey", "awsSecretKey")

    if not connector_type:
        return ["missing required field 'type'"]

    if resource_type == "sources":
        if connector_type == "openai":
            content_config = config.get("contentConfig")
            if not isinstance(content_config, list) or not content_config:
                errors.append("'contentConfig' must contain at least one entry")
            else:
                for index, item in enumerate(content_config):
                    if not isinstance(item, Mapping):
                        errors.append(
                            f"contentConfig[{index}] must be a mapping"
                        )
                        continue
                    for key in ("contentType", "collectPath"):
                        if not is_configured(item.get(key)):
                            errors.append(
                                f"contentConfig[{index}] is missing '{key}'"
                            )

        elif connector_type == "servicenow_table":
            require("instance", "tableName", "cronSchedule")
            instance = config.get("instance")
            if (
                isinstance(instance, str)
                and instance.strip().lower().startswith(("http://", "https://"))
                and not _quoted_javascript_literal(instance.strip())
            ):
                errors.append(
                    "'instance' is validated as a JavaScript expression by this "
                    "Cribl deployment; wrap a constant URL in quotes, for example "
                    "\"'https://example.service-now.com'\""
                )

        elif connector_type == "openai_compliance_logs":
            require("accountType", "cronSchedule", "textSecret")
            account_type = str(config.get("accountType", "")).strip()
            if account_type == "workspace":
                require("workspaceId", "workspaceEventTypes")
            elif account_type == "organization":
                require("organizationId", "organizationEventTypes")
            elif account_type:
                errors.append(
                    "'accountType' must be 'workspace' or 'organization'"
                )

        return errors

    if resource_type != "destinations":
        return [f"unsupported resource type '{resource_type}'"]

    if connector_type == "sentinel":
        require(
            "loginUrl",
            "secret",
            "client_id",
            "endpointURLConfiguration",
        )
        validate_http_url("loginUrl")
        mode = str(config.get("endpointURLConfiguration", "")).strip()
        if mode == "url":
            require("url")
            validate_http_url("url")
        elif mode == "ID":
            require("dcrID", "dceEndpoint", "streamName")
            validate_http_url("dceEndpoint")
        elif mode:
            errors.append("'endpointURLConfiguration' must be 'url' or 'ID'")

    elif connector_type in {"splunk_hec", "elastic"}:
        if not has_any(config, "url", "urls"):
            errors.append("at least one URL must be configured with 'url' or 'urls'")

    elif connector_type == "cribl_search_engine":
        if not has_any(config, "url", "urls"):
            errors.append("at least one URL must be configured with 'url' or 'urls'")
        if is_configured(config.get("url")):
            validate_http_url("url")

    elif connector_type == "wiz_hec":
        require(
            "wiz_connector_id",
            "wiz_environment",
            "data_center",
            "wiz_sourcetype",
        )
        if not has_any(config, "token", "textSecret"):
            errors.append("configure 'token' or 'textSecret'")
        wiz_environment = _literal_value(config.get("wiz_environment"))
        if (
            wiz_environment
            and not PLACEHOLDER_PATTERN.search(wiz_environment)
            and wiz_environment.lower() not in {"production", "government"}
        ):
            errors.append(
                "'wiz_environment' must be 'Production' or 'Government'"
            )

    elif connector_type in {"wavefront", "signalfx"}:
        if not has_any(config, "token", "textSecret"):
            errors.append("configure 'token' or 'textSecret'")

    elif connector_type == "azure_blob":
        require("containerName", "stagePath")
        if not has_any(
            config,
            "connectionString",
            "textSecret",
            "clientSecret",
            "certificate",
        ):
            errors.append(
                "configure 'connectionString' or another supported Azure "
                "authentication credential"
            )
        connection_string = config.get("connectionString")
        if is_configured(connection_string):
            if not isinstance(connection_string, str):
                errors.append("'connectionString' must be a string")
            else:
                required_fragments = (
                    "DefaultEndpointsProtocol=",
                    "AccountName=",
                    "EndpointSuffix=",
                )
                missing_fragments = [
                    fragment
                    for fragment in required_fragments
                    if fragment not in connection_string
                ]
                if missing_fragments:
                    errors.append(
                        "'connectionString' must use Azure Storage connection-string "
                        "format and include " + ", ".join(missing_fragments)
                    )
                if (
                    "AccountKey=" not in connection_string
                    and "SharedAccessSignature=" not in connection_string
                ):
                    errors.append(
                        "'connectionString' must include AccountKey= or "
                        "SharedAccessSignature="
                    )

    elif connector_type == "azure_data_explorer":
        require(
            "clusterUrl",
            "database",
            "table",
            "tenantId",
            "clientId",
            "oauthType",
        )
        oauth_type = str(config.get("oauthType", "")).strip()
        branch_fields = {
            "clientSecret": "clientSecret",
            "clientTextSecret": "textSecret",
            "certificate": "certificate",
        }
        required_field = branch_fields.get(oauth_type)
        if required_field:
            require(required_field)
        elif oauth_type:
            errors.append(
                "'oauthType' must be 'clientSecret', 'clientTextSecret', or "
                "'certificate'"
            )

    elif connector_type == "azure_logs":
        require("workspaceId", "logType")
        if not has_any(config, "workspaceKey", "keypairSecret"):
            errors.append("configure 'workspaceKey' or 'keypairSecret'")

    elif connector_type == "honeycomb":
        require("dataset")
        if not has_any(config, "team", "textSecret"):
            errors.append(
                "configure Honeycomb's API key in 'team' or use 'textSecret'"
            )

    elif connector_type == "google_chronicle":
        require("logFormatType", "authenticationMethod")
        if str(config.get("logFormatType", "")).strip() == "unstructured":
            require("logType")
        auth_method = str(config.get("authenticationMethod", "")).strip()
        auth_fields = {
            "manual": "apiKey",
            "secret": "apiKeySecret",
            "serviceAccount": "serviceAccountCredentials",
            "serviceAccountSecret": "serviceAccountCredentialsSecret",
        }
        auth_field = auth_fields.get(auth_method)
        if auth_field:
            require(auth_field)
        elif auth_method:
            errors.append(
                "unsupported Google Chronicle authenticationMethod "
                f"'{auth_method}'"
            )
        if auth_method == "serviceAccount":
            validate_json_object("serviceAccountCredentials")

    elif connector_type == "google_cloud_logging":
        require("logLocationType", "logNameExpression", "logLocationExpression")
        auth_method = str(config.get("googleAuthMethod", "auto")).strip()
        if auth_method == "manual":
            require("serviceAccountCredentials")
            validate_json_object("serviceAccountCredentials")
        elif auth_method == "secret":
            require("serviceAccountCredentialsSecret")

    elif connector_type == "exabeam":
        require("collectorInstanceId")
        collector_id = _literal_value(config.get("collectorInstanceId"))
        if (
            collector_id
            and not PLACEHOLDER_PATTERN.search(collector_id)
            and not UUID_PATTERN.fullmatch(collector_id)
        ):
            errors.append("'collectorInstanceId' must be a valid UUID")

    elif connector_type in {"newrelic", "newrelic_events", "datadog", "dataset"}:
        if not has_any(config, "apiKey", "textSecret"):
            errors.append("configure 'apiKey' or 'textSecret'")

    elif connector_type == "influxdb":
        require("url", "database")

    elif connector_type == "cloudwatch":
        require("logGroupName", "logStreamName", "region")
        require_manual_aws_credentials()

    elif connector_type == "router":
        rules = config.get("rules")
        if not isinstance(rules, list) or not rules:
            errors.append("'rules' must contain at least one route")
        else:
            for index, rule in enumerate(rules):
                if not isinstance(rule, Mapping):
                    errors.append(f"rules[{index}] must be a mapping")
                    continue
                filter_expression = rule.get("filter")
                if not is_configured(filter_expression):
                    errors.append(f"rules[{index}] is missing 'filter'")
                elif str(filter_expression).strip() == "*":
                    errors.append(
                        f"rules[{index}].filter must be a JavaScript expression; "
                        "use the string 'true' to match every event"
                    )
                if not is_configured(rule.get("output")):
                    errors.append(f"rules[{index}] is missing 'output'")

    elif connector_type == "sns":
        require("topicArn", "messageGroupId", "region")
        require_manual_aws_credentials()
        topic_arn = _literal_value(config.get("topicArn"))
        if (
            topic_arn
            and not PLACEHOLDER_PATTERN.search(topic_arn)
            and not re.fullmatch(
                r"arn:[^:]+:sns:[^:]+:[0-9]{12}:.+",
                topic_arn,
            )
        ):
            errors.append("'topicArn' must resolve to a valid SNS topic ARN")

    elif connector_type == "sqs":
        require("queueName")
        require_manual_aws_credentials()
        queue_name = _literal_value(config.get("queueName"))
        if (
            queue_name
            and not queue_name.startswith(("https://", "http://", "arn:"))
            and not is_configured(config.get("region"))
        ):
            errors.append(
                "'region' is required when 'queueName' is not an AWS URL or ARN"
            )

    elif connector_type == "grafana_cloud":
        if is_configured(config.get("lokiUrl")):
            loki_auth = config.get("lokiAuth")
            if not isinstance(loki_auth, Mapping):
                errors.append("'lokiAuth' must be configured when 'lokiUrl' is used")
            else:
                auth_type = str(loki_auth.get("authType", "")).strip()
                allowed = {"basic", "token", "textSecret", "credentialsSecret"}
                if auth_type not in allowed:
                    errors.append(
                        "lokiAuth.authType must be one of basic, token, "
                        "textSecret, or credentialsSecret"
                    )
                branch_fields = {
                    "basic": ("username", "password"),
                    "token": ("token",),
                    "textSecret": ("textSecret",),
                    "credentialsSecret": ("credentialsSecret",),
                }
                for field in branch_fields.get(auth_type, ()):
                    if not is_configured(loki_auth.get(field)):
                        errors.append(f"lokiAuth is missing '{field}'")

    elif connector_type == "cribl_lake":
        require("destPath")

    elif connector_type == "dynatrace_http":
        require("format", "endpoint", "telemetryType", "authType")
        endpoint = str(config.get("endpoint", "")).strip()
        if endpoint == "cloud":
            require("environmentId")
        elif endpoint == "activeGate":
            require("activeGateDomain", "environmentId")
        elif endpoint == "manual":
            require("url")
        elif endpoint:
            errors.append("'endpoint' must be 'cloud', 'activeGate', or 'manual'")

        auth_type = str(config.get("authType", "")).strip()
        if auth_type == "token":
            require("token")
        elif auth_type == "textSecret":
            require("textSecret")

    elif connector_type == "sentinel_one_ai_siem":
        require("authType")
        auth_type = str(config.get("authType", "")).strip()
        if auth_type == "manual":
            require("token")
        elif auth_type == "secret":
            require("textSecret")

    elif connector_type == "chronicle":
        require(
            "logType",
            "gcpProjectId",
            "gcpInstance",
            "authenticationMethod",
        )
        gcp_instance = _literal_value(config.get("gcpInstance"))
        if (
            gcp_instance
            and not PLACEHOLDER_PATTERN.search(gcp_instance)
            and not UUID_PATTERN.fullmatch(gcp_instance)
        ):
            errors.append("'gcpInstance' must be a valid UUID")
        auth_method = str(config.get("authenticationMethod", "")).strip()
        if auth_method == "serviceAccount":
            require("serviceAccountCredentials")
            validate_json_object("serviceAccountCredentials")
        elif auth_method == "serviceAccountSecret":
            require("serviceAccountCredentialsSecret")
        elif auth_method:
            errors.append(
                "'authenticationMethod' must be 'serviceAccount' or "
                "'serviceAccountSecret'"
            )

    elif connector_type == "databricks":
        require(
            "workspaceId",
            "scope",
            "clientId",
            "catalog",
            "schema",
            "eventsVolumeName",
            "clientTextSecret",
        )
        if is_configured(config.get("clientSecret")):
            errors.append(
                "this Cribl deployment requires 'clientTextSecret'; remove "
                "'clientSecret' and reference an existing Cribl text secret"
            )

    return errors


def print_validation_report(
    definitions: Mapping[str, Mapping[str, Mapping[str, Any]]],
    *,
    allow_placeholders: bool,
) -> tuple[int, int, int, int]:
    """Print a no-network report and return ready/placeholder/skip/error counts."""

    ready_count = 0
    placeholder_count = 0
    skipped_count = 0
    error_count = 0

    print("\nLocal validation report")
    print("=" * 72)

    for resource_type in ("sources", "destinations"):
        resources = definitions.get(resource_type, {})
        if not resources:
            continue

        print(f"\n{resource_type.capitalize()}:")
        for name, config in resources.items():
            skip_reason = explicit_skip_reason(config)
            if skip_reason:
                skipped_count += 1
                print(f"  SKIP  {name}: {skip_reason}")
                continue

            errors = validate_resource_config(resource_type, name, config)
            if errors:
                error_count += 1
                print(f"  ERROR {name}:")
                for error in errors:
                    print(f"        - {error}")
                continue

            placeholders = find_unresolved_placeholders(
                cleaned_request_config(config)
            )
            hold_reason = placeholder_hold_reason(
                config,
                placeholders,
                allow_placeholders=allow_placeholders,
            )
            if hold_reason:
                placeholder_count += 1
                preview = placeholder_preview(placeholders)
                print(
                    f"  HOLD  {name}: {hold_reason}; unresolved placeholders "
                    f"at {preview}"
                )
                continue

            ready_count += 1
            print(f"  READY {name}")

    print("\nSummary:")
    print(f"  Ready for API attempt:    {ready_count}")
    print(f"  Held for placeholders:    {placeholder_count}")
    print(f"  Explicitly skipped:       {skipped_count}")
    print(f"  Structural errors:        {error_count}")

    return ready_count, placeholder_count, skipped_count, error_count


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
    if isinstance(resource, Mapping):
        return resource.get("id")
    return getattr(resource, "id", None)


def resource_port(resource: Any) -> Any:
    if isinstance(resource, Mapping):
        return resource.get("port")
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
    """Extract an HTTP status code from an SDK or raw-request exception."""

    candidates = (
        getattr(exception, "status_code", None),
        getattr(getattr(exception, "raw_response", None), "status_code", None),
        getattr(getattr(exception, "response", None), "status_code", None),
        getattr(exception, "code", None),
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
    """Extract the response body from an SDK or raw-request exception."""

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


def extract_request_details(exception: Exception) -> tuple[str | None, str | None]:
    method = getattr(exception, "http_method", None)
    url = getattr(exception, "request_url", None)
    if method or url:
        return method, str(url) if url else None

    raw_response = getattr(exception, "raw_response", None)
    request = getattr(raw_response, "request", None)
    if request is None:
        response = getattr(exception, "response", None)
        request = getattr(response, "request", None)

    if request is None:
        return None, None

    method = getattr(request, "method", None)
    request_url = getattr(request, "url", None)
    return method, str(request_url) if request_url else None


def log_non_200_response(
    exception: Exception,
    *,
    operation: str,
    yaml_file: Path,
    error_log_file: Path,
    resource_type: str,
    resource_name: str,
    resource_config: Mapping[str, Any],
) -> bool:
    """Append a non-2xx response and its YAML entry to the error log."""

    status_code = extract_http_status_code(exception)
    if status_code is None or 200 <= status_code < 300:
        return False

    method, request_url = extract_request_details(exception)

    log_record: dict[str, Any] = {
        "timestamp": _dt.now(_zone_info("Europe/Berlin")).isoformat(),
        "operation": operation,
        "http_status_code": status_code,
        "http_method": method,
        "request_url": request_url,
        "error_type": type(exception).__name__,
        "error_message": str(exception),
        "response_body": extract_http_response_body(exception),
        "yaml_file": str(yaml_file.resolve()),
        "yaml_configuration_entry": {
            "cribl_resource_type": resource_type,
            resource_name: redact_sensitive_values(dict(resource_config)),
        },
    }

    try:
        error_log_file.parent.mkdir(parents=True, exist_ok=True)
        with error_log_file.open("a", encoding="utf-8") as log_handle:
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
            f"{error_log_file}: {log_error}"
        )
        return False

    print(
        f"ERROR LOGGED: HTTP {status_code} response for "
        f"{resource_type[:-1]} '{resource_name}' written to {error_log_file}"
    )
    return True


def extract_allowed_resource_types(exception: Exception) -> set[str] | None:
    """Extract the server-side connector type enum from a validation error."""

    body = extract_http_response_body(exception)
    if not body.strip():
        return None

    try:
        outer_error = json.loads(body)
    except (TypeError, ValueError, json.JSONDecodeError):
        return None

    validation_error: Any = outer_error.get("message")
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


def resource_api(client: Any, resource_type: str):
    api = getattr(client, resource_type, None)
    if api is None:
        raise AttributeError(
            f"The SDK client does not expose a '{resource_type}' API"
        )
    return api


async def list_resources(client: Any, resource_type: str):
    api = resource_api(client, resource_type)
    list_callable = getattr(api, "list_async", None) or getattr(api, "list", None)
    if list_callable is None:
        raise AttributeError(
            f"The SDK client does not expose a {resource_type}.list method"
        )

    response = await invoke_sdk_method(list_callable)
    if response is None:
        return []

    direct_items = getattr(response, "items", None)
    if direct_items is not None:
        return direct_items or []

    result = getattr(response, "result", None)
    return getattr(result, "items", None) or []


# ==========================================================
# Build and submit Cribl resources
# ==========================================================


def build_source(
    source_name: str,
    source_config: Mapping[str, Any],
) -> dict[str, Any]:
    """Build a raw source payload without generated-model coercion."""

    request = cleaned_request_config(source_config)
    protocol_value = request.get("protocol")

    if protocol_value is None and request.get("type"):
        request.setdefault("id", source_name)
        return request

    if protocol_value is None:
        raise ValueError(
            f"Source '{source_name}' must define 'protocol' or a complete SDK 'type'"
        )

    protocol = str(protocol_value).lower()
    if "port" not in request:
        raise ValueError(f"Source '{source_name}' must define 'port'")

    if protocol == "tcp":
        connector_type = "tcp"
    elif protocol == "udp":
        connector_type = "raw_udp"
    else:
        raise ValueError(
            f"Unsupported source protocol '{protocol}' for source '{source_name}'"
        )

    return {
        "id": source_name,
        "type": connector_type,
        "host": str(request.get("host", "0.0.0.0")),
        "port": normalize_port(request["port"]),
    }


def build_destination(
    destination_name: str,
    destination_config: Mapping[str, Any],
) -> dict[str, Any]:
    """Build a raw destination payload from the YAML definition."""

    if not destination_config.get("type"):
        raise ValueError(
            f"Destination '{destination_name}' must define its Cribl SDK 'type'"
        )

    request = cleaned_request_config(destination_config)
    request.setdefault("id", destination_name)
    return request


def build_resource(
    resource_type: str,
    resource_name: str,
    resource_config: Mapping[str, Any],
) -> dict[str, Any]:
    if resource_type == "sources":
        return build_source(resource_name, resource_config)
    if resource_type == "destinations":
        return build_destination(resource_name, resource_config)
    raise ValueError(f"Unsupported resource type '{resource_type}'")


def _post_json_sync(
    *,
    url: str,
    token: str,
    payload: Mapping[str, Any],
    timeout: float,
) -> Any:
    """POST JSON using the standard library and return the decoded response."""

    method = "POST"
    request_body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    request = urllib.request.Request(
        url=url,
        data=request_body,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status_code = int(getattr(response, "status", response.getcode()))
            body = response.read().decode("utf-8", errors="replace")
            if not 200 <= status_code < 300:
                raise RawCriblHTTPError(
                    status_code=status_code,
                    body=body,
                    method=method,
                    url=url,
                )
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RawCriblHTTPError(
            status_code=int(exc.code),
            body=body,
            method=method,
            url=url,
        ) from exc
    except urllib.error.URLError as exc:
        raise ConnectionError(
            f"Could not connect to Cribl endpoint {url}: {exc.reason}"
        ) from exc

    if not body.strip():
        return None

    try:
        return json.loads(body)
    except json.JSONDecodeError:
        return body


async def create_resource_raw(
    session: CriblSession,
    resource_type: str,
    request: Mapping[str, Any],
    timeout: float,
) -> Any:
    endpoint = "system/inputs" if resource_type == "sources" else "system/outputs"
    url = f"{session.base_url}/{endpoint}"
    return await asyncio.to_thread(
        _post_json_sync,
        url=url,
        token=session.token,
        payload=request,
        timeout=timeout,
    )


# ==========================================================
# Existing resource checks
# ==========================================================


async def find_resource(
    client: Any,
    resource_type: str,
    name: str,
    config: Mapping[str, Any],
):
    expected_port = normalize_port(config.get("port"))

    for existing_resource in await list_resources(client, resource_type):
        if resource_id(existing_resource) != name:
            continue

        if expected_port is None:
            return existing_resource

        if normalize_port(resource_port(existing_resource)) == expected_port:
            return existing_resource

    return None


async def resource_exists(
    client: Any,
    resource_type: str,
    name: str,
    config: Mapping[str, Any],
) -> bool:
    return await find_resource(client, resource_type, name, config) is not None


# ==========================================================
# Create resources
# ==========================================================


async def create_resources(
    session: CriblSession,
    resource_type: str,
    resources: Mapping[str, Mapping[str, Any]],
    yaml_file: Path,
    error_log_file: Path,
    *,
    allow_placeholders: bool,
    request_timeout: float,
) -> list[dict[str, Any]]:
    created_resources: list[dict[str, Any]] = []
    server_supported_types: set[str] | None = None

    for name, config in resources.items():
        print(f"\nChecking {resource_type[:-1]}: {name}")

        skip_reason = explicit_skip_reason(config)
        if skip_reason:
            print(f"SKIP: {skip_reason}")
            continue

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

        validation_errors = validate_resource_config(
            resource_type,
            name,
            config,
        )
        if validation_errors:
            print("SKIP: Local validation failed:")
            for validation_error in validation_errors:
                print(f"  - {validation_error}")
            continue

        placeholders = find_unresolved_placeholders(
            cleaned_request_config(config)
        )
        hold_reason = placeholder_hold_reason(
            config,
            placeholders,
            allow_placeholders=allow_placeholders,
        )
        if hold_reason:
            preview = placeholder_preview(placeholders)
            print(
                f"SKIP: {hold_reason}. Unresolved REPLACE_* values were "
                f"found at {preview}."
            )
            if required_resolved_reason(config):
                print(
                    "      Replace every listed value; --allow-placeholders "
                    "does not override this entry."
                )
            else:
                print(
                    "      Replace the values or use --allow-placeholders for "
                    "schema-only testing."
                )
            continue

        try:
            already_exists = await resource_exists(
                session.client,
                resource_type,
                name,
                config,
            )
        except Exception as exc:
            error_logged = log_non_200_response(
                exc,
                operation="check_existing_resource",
                yaml_file=yaml_file,
                error_log_file=error_log_file,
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
        print("Payload:")
        print(
            json.dumps(
                redact_sensitive_values(request),
                indent=2,
                default=str,
            )
        )

        try:
            await create_resource_raw(
                session,
                resource_type,
                request,
                request_timeout,
            )
        except Exception as exc:
            error_logged = log_non_200_response(
                exc,
                operation="create_resource",
                yaml_file=yaml_file,
                error_log_file=error_log_file,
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
    client: Any,
    resource_type: str,
    resources: Mapping[str, Mapping[str, Any]],
    yaml_file: Path,
    error_log_file: Path,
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
                error_log_file=error_log_file,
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
            print(
                f"SKIP: No matching resource found for "
                f"{describe_resource(name, config)}"
            )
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
                    error_log_file=error_log_file,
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
    client: Any,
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

    response_items = getattr(response, "items", None)
    if response_items is None:
        response_items = getattr(getattr(response, "result", None), "items", None)

    if not response_items:
        raise RuntimeError("Commit failed")

    commit_id = response_items[0].commit
    print(f"\nCommit created: {commit_id}")

    return commit_id, response_message


# ==========================================================
# Main
# ==========================================================


async def main() -> None:
    args = parse_arguments()
    resource_definitions = load_resource_definitions(args.resources_file)

    for resource_type, resources in resource_definitions.items():
        print(
            f"Loaded {len(resources)} {resource_type} "
            f"from {args.resources_file}"
        )

    if args.validate_only:
        print_validation_report(
            resource_definitions,
            allow_placeholders=args.allow_placeholders,
        )
        return

    username, password, cribl_url = load_credentials(args.env_file)

    print("Authenticating to Cribl...")
    session = await authenticate(username, password, cribl_url)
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
                session.client,
                resource_type,
                resources,
                args.resources_file,
                args.error_log,
            )
        else:
            changed = await create_resources(
                session,
                resource_type,
                resources,
                args.resources_file,
                args.error_log,
                allow_placeholders=args.allow_placeholders,
                request_timeout=args.request_timeout,
            )

        changed_resources.extend(changed)

    if not changed_resources:
        print("\nNo changes required.")
        return

    commit_id, response_message = await commit_changes(
        session.client,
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
