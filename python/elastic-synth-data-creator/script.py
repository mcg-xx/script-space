#!/usr/bin/env python3
"""Generate synthetic network events and send them to Elasticsearch.

Required environment variables:
  ELASTICSEARCH_URL   Elasticsearch endpoint, for example:
                      https://example.es.europe-west1.gcp.cloud.es.io:443
  ELASTIC_API_KEY     Encoded Elasticsearch API key

Examples:
  python3 elastic_synthetic_data_sender.py --count 100 --namespace development
  python3 elastic_synthetic_data_sender.py --count 100 --namespace production

Namespace behavior:
  Data is written to:

      logs-synthetic.network-<namespace>

  Example:
      logs-synthetic.network-development
      logs-synthetic.network-production

  If the data stream for the selected namespace does not exist, it is created.

TLS:
  No ELASTIC_CA_BUNDLE environment variable is required.

  VERIFY_SSL controls whether Requests validates the Elasticsearch server
  certificate. This implementation keeps certificate verification disabled.
"""

# Requires: requests>=2.32

import argparse
import json
import os
import random
import sys
import urllib3
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import requests
from requests import Response, Session
from requests.exceptions import RequestException

# Suppress warnings caused by disabled TLS certificate verification.
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

DATA_STREAM_TYPE = "logs"
DATA_STREAM_DATASET = "synthetic.network"
DEFAULT_NAMESPACE = "default"

DATA_STREAM_TEMPLATE_NAME = "synthetic-network-data-stream-template"
DATA_STREAM_TEMPLATE_PRIORITY = 500

DEFAULT_COUNT = 100
DEFAULT_BATCH_SIZE = 500
REQUEST_TIMEOUT_SECONDS = 60

# TLS certificate verification.
VERIFY_SSL = False


INDEX_DEFINITION: Dict[str, Any] = {
    "mappings": {
        "properties": {
            "@timestamp": {"type": "date"},
            "synthetic": {"type": "boolean"},
            "message": {"type": "text"},
            "tags": {"type": "keyword"},
            "data_stream": {
                "properties": {
                    "type": {
                        "type": "constant_keyword",
                        "value": DATA_STREAM_TYPE,
                    },
                    "dataset": {
                        "type": "constant_keyword",
                        "value": DATA_STREAM_DATASET,
                    },
                    "namespace": {
                        "type": "constant_keyword",
                    },
                }
            },
            "event": {
                "properties": {
                    "id": {"type": "keyword"},
                    "kind": {"type": "keyword"},
                    "category": {"type": "keyword"},
                    "type": {"type": "keyword"},
                    "action": {"type": "keyword"},
                    "outcome": {"type": "keyword"},
                    "dataset": {"type": "keyword"},
                    "created": {"type": "date"},
                }
            },
            "source": {
                "properties": {
                    "ip": {"type": "ip"},
                    "port": {"type": "integer"},
                }
            },
            "destination": {
                "properties": {
                    "ip": {"type": "ip"},
                    "port": {"type": "integer"},
                }
            },
            "network": {
                "properties": {
                    "transport": {"type": "keyword"},
                    "protocol": {"type": "keyword"},
                    "direction": {"type": "keyword"},
                    "bytes": {"type": "long"},
                }
            },
            "host": {
                "properties": {
                    "name": {"type": "keyword"},
                }
            },
            "user": {
                "properties": {
                    "name": {"type": "keyword"},
                }
            },
            "rule": {
                "properties": {
                    "id": {"type": "keyword"},
                    "name": {"type": "keyword"},
                }
            },
            "observer": {
                "properties": {
                    "vendor": {"type": "keyword"},
                    "product": {"type": "keyword"},
                }
            },
            "log": {
                "properties": {
                    "level": {"type": "keyword"},
                }
            },
        }
    }
}


SERVICES = [
    (22, "ssh", "tcp"),
    (53, "dns", "udp"),
    (80, "http", "tcp"),
    (443, "https", "tcp"),
    (445, "smb", "tcp"),
    (3389, "rdp", "tcp"),
    (8080, "http", "tcp"),
]


USERS = [
    "alice",
    "bob",
    "charlie",
    "diana",
    "svc-backup",
    "svc-monitoring",
]


DOCUMENTATION_NETWORKS = [
    "192.0.2",
    "198.51.100",
    "203.0.113",
]


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Send artificial network events to an Elasticsearch data stream. "
            "Target: logs-synthetic.network-<namespace>."
        )
    )

    parser.add_argument(
        "--count",
        type=int,
        default=DEFAULT_COUNT,
        help=f"Number of events to create (default: {DEFAULT_COUNT}).",
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
        help=(
            f"Documents per bulk request "
            f"(default: {DEFAULT_BATCH_SIZE})."
        ),
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Optional random seed for reproducible test data.",
    )

    parser.add_argument(
        "--namespace",
        default=DEFAULT_NAMESPACE,
        help=(
            "Elasticsearch data stream namespace. "
            f"Default: {DEFAULT_NAMESPACE}. "
            "Examples: development, production, customer1"
        ),
    )

    args = parser.parse_args()

    if args.count < 1:
        parser.error("--count must be at least 1")

    if args.batch_size < 1:
        parser.error("--batch-size must be at least 1")

    try:
        args.namespace = validate_namespace(args.namespace)
    except ValueError as exc:
        parser.error(str(exc))

    return args


def validate_namespace(namespace: str) -> str:
    """Validate an Elastic data stream namespace."""
    namespace = namespace.strip()

    if not namespace:
        raise ValueError("--namespace must not be empty")

    if namespace != namespace.lower():
        raise ValueError(
            "--namespace must use lowercase characters only"
        )

    if "-" in namespace:
        raise ValueError(
            "--namespace must not contain '-' characters"
        )

    if len(namespace.encode("utf-8")) > 100:
        raise ValueError(
            "--namespace must not exceed 100 UTF-8 bytes"
        )

    forbidden_characters = set('\\/*?"<>| ,#:')

    invalid_characters = sorted(
        set(namespace) & forbidden_characters
    )

    if invalid_characters:
        invalid_display = " ".join(
            repr(character)
            for character in invalid_characters
        )

        raise ValueError(
            "--namespace contains invalid character(s): "
            f"{invalid_display}"
        )

    return namespace


def build_data_stream_name(namespace: str) -> str:
    """Return the namespace-specific Elasticsearch data stream name."""
    return (
        f"{DATA_STREAM_TYPE}-"
        f"{DATA_STREAM_DATASET}-"
        f"{namespace}"
    )


def required_environment_variable(name: str) -> str:
    value = os.getenv(name, "").strip()

    if not value:
        raise ValueError(
            f"Required environment variable {name} is not set."
        )

    return value


def response_body(response: Response) -> str:
    try:
        return json.dumps(
            response.json(),
            indent=2,
        )

    except ValueError:
        return response.text


def elastic_error_type(
    response: Response,
) -> Optional[str]:
    try:
        payload = response.json()

    except ValueError:
        return None

    error = payload.get("error")

    if isinstance(error, dict):
        error_type = error.get("type")

        if isinstance(error_type, str):
            return error_type

    return None


def ensure_data_stream_template(
    session: Session,
    base_url: str,
) -> None:
    """Create the synthetic data stream index template if needed."""
    template_name = quote(
        DATA_STREAM_TEMPLATE_NAME,
        safe="",
    )

    template_url = (
        f"{base_url}/_index_template/{template_name}"
    )

    response = session.head(
        template_url,
        timeout=REQUEST_TIMEOUT_SECONDS,
        verify=VERIFY_SSL,
    )

    if response.status_code == 200:
        print(
            f"Index template "
            f"'{DATA_STREAM_TEMPLATE_NAME}' already exists."
        )
        return

    if response.status_code != 404:
        raise RuntimeError(
            "Could not check index template "
            f"'{DATA_STREAM_TEMPLATE_NAME}' "
            f"(HTTP {response.status_code})."
        )

    template_definition: Dict[str, Any] = {
        "index_patterns": [
            f"{DATA_STREAM_TYPE}-{DATA_STREAM_DATASET}-*"
        ],
        "data_stream": {},
        "priority": DATA_STREAM_TEMPLATE_PRIORITY,
        "template": INDEX_DEFINITION,
        "_meta": {
            "description": (
                "Template for synthetic network test data"
            ),
            "managed_by": (
                "elastic_synthetic_data_sender.py"
            ),
        },
    }

    response = session.put(
        template_url,
        json=template_definition,
        timeout=REQUEST_TIMEOUT_SECONDS,
        verify=VERIFY_SSL,
    )

    if response.status_code in (200, 201):
        print(
            f"Created index template "
            f"'{DATA_STREAM_TEMPLATE_NAME}'."
        )
        return

    raise RuntimeError(
        "Could not create index template "
        f"'{DATA_STREAM_TEMPLATE_NAME}' "
        f"(HTTP {response.status_code}):\n"
        f"{response_body(response)}"
    )


def ensure_data_stream(
    session: Session,
    base_url: str,
    data_stream_name: str,
) -> None:
    """Create the namespace-specific data stream if it does not exist."""
    encoded_name = quote(
        data_stream_name,
        safe="",
    )

    data_stream_url = (
        f"{base_url}/_data_stream/{encoded_name}"
    )

    response = session.get(
        data_stream_url,
        timeout=REQUEST_TIMEOUT_SECONDS,
        verify=VERIFY_SSL,
    )

    if response.status_code == 200:
        print(
            f"Data stream '{data_stream_name}' already exists."
        )
        return

    if response.status_code != 404:
        raise RuntimeError(
            f"Could not check data stream "
            f"'{data_stream_name}' "
            f"(HTTP {response.status_code}):\n"
            f"{response_body(response)}"
        )

    ensure_data_stream_template(
        session=session,
        base_url=base_url,
    )

    response = session.put(
        data_stream_url,
        timeout=REQUEST_TIMEOUT_SECONDS,
        verify=VERIFY_SSL,
    )

    if response.status_code in (200, 201):
        print(
            f"Created data stream '{data_stream_name}'."
        )
        return

    if (
        elastic_error_type(response)
        == "resource_already_exists_exception"
    ):
        print(
            f"Data stream '{data_stream_name}' already exists."
        )
        return

    raise RuntimeError(
        f"Could not create data stream "
        f"'{data_stream_name}' "
        f"(HTTP {response.status_code}):\n"
        f"{response_body(response)}"
    )


def utc_timestamp(value: datetime) -> str:
    return (
        value.astimezone(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def generate_document(
    rng: random.Random,
    namespace: str,
) -> Dict[str, Any]:
    """Generate one synthetic ECS-style network event."""
    now = datetime.now(timezone.utc)

    event_time = now - timedelta(
        seconds=rng.randint(
            0,
            24 * 60 * 60,
        )
    )

    destination_port, protocol, transport = rng.choice(
        SERVICES
    )

    allowed = rng.random() < 0.75

    action = "allow" if allowed else "deny"
    outcome = "success" if allowed else "failure"
    log_level = "info" if allowed else "warning"

    rule_id = (
        "FW-ALLOW-001"
        if allowed
        else "FW-DENY-001"
    )

    rule_name = (
        "Allow standard outbound traffic"
        if allowed
        else "Deny suspicious traffic"
    )

    source_ip = (
        f"10."
        f"{rng.randint(1, 254)}."
        f"{rng.randint(0, 255)}."
        f"{rng.randint(1, 254)}"
    )

    destination_ip = (
        f"{rng.choice(DOCUMENTATION_NETWORKS)}."
        f"{rng.randint(1, 254)}"
    )

    source_port = rng.randint(
        1024,
        65535,
    )

    event_id = str(
        uuid.uuid4()
    )

    return {
        "@timestamp": utc_timestamp(event_time),
        "synthetic": True,
        "data_stream": {
            "type": DATA_STREAM_TYPE,
            "dataset": DATA_STREAM_DATASET,
            "namespace": namespace,
        },
        "event": {
            "id": event_id,
            "kind": "event",
            "category": ["network"],
            "type": ["connection"],
            "action": action,
            "outcome": outcome,
            "dataset": DATA_STREAM_DATASET,
            "created": utc_timestamp(now),
        },
        "source": {
            "ip": source_ip,
            "port": source_port,
        },
        "destination": {
            "ip": destination_ip,
            "port": destination_port,
        },
        "network": {
            "transport": transport,
            "protocol": protocol,
            "direction": "outbound",
            "bytes": rng.randint(
                200,
                5_000_000,
            ),
        },
        "host": {
            "name": (
                f"test-host-"
                f"{rng.randint(1, 50):03d}"
            )
        },
        "user": {
            "name": rng.choice(
                USERS
            )
        },
        "rule": {
            "id": rule_id,
            "name": rule_name,
        },
        "observer": {
            "vendor": "Example Security",
            "product": "Synthetic Firewall",
        },
        "log": {
            "level": log_level,
        },
        "message": (
            f"Synthetic firewall event: "
            f"{action} "
            f"{transport.upper()} connection "
            f"from {source_ip}:{source_port} "
            f"to {destination_ip}:{destination_port}"
        ),
        "tags": [
            "synthetic",
            "api-key-test",
        ],
    }


def send_bulk_batch(
    session: Session,
    base_url: str,
    data_stream_name: str,
    documents: List[Dict[str, Any]],
) -> int:
    """Send one batch of documents with the Elasticsearch Bulk API."""
    lines: List[str] = []

    for document in documents:
        document_id = document["event"]["id"]

        lines.append(
            json.dumps(
                {
                    "create": {
                        "_index": data_stream_name,
                        "_id": document_id,
                    }
                },
                separators=(",", ":"),
            )
        )

        lines.append(
            json.dumps(
                document,
                separators=(",", ":"),
            )
        )

    payload = "\n".join(lines) + "\n"

    response = session.post(
        f"{base_url}/_bulk",
        data=payload.encode("utf-8"),
        headers={
            "Content-Type": "application/x-ndjson"
        },
        timeout=REQUEST_TIMEOUT_SECONDS,
        verify=VERIFY_SSL,
    )

    if response.status_code != 200:
        raise RuntimeError(
            "Bulk request failed "
            f"(HTTP {response.status_code}):\n"
            f"{response_body(response)}"
        )

    try:
        result = response.json()

    except ValueError as exc:
        raise RuntimeError(
            "Elasticsearch returned a non-JSON bulk response."
        ) from exc

    if result.get("errors"):
        failures = []

        for item in result.get(
            "items",
            [],
        ):
            operation = item.get(
                "create",
                {},
            )

            if operation.get(
                "status",
                500,
            ) >= 300:
                failures.append(
                    {
                        "id": operation.get("_id"),
                        "status": operation.get("status"),
                        "error": operation.get("error"),
                    }
                )

        preview = json.dumps(
            failures[:10],
            indent=2,
        )

        raise RuntimeError(
            "At least one document failed during bulk indexing. "
            f"First failures:\n{preview}"
        )

    return len(documents)


def main() -> int:
    args = parse_arguments()

    try:
        base_url = required_environment_variable(
            "ELASTICSEARCH_URL"
        ).rstrip("/")

        api_key = required_environment_variable(
            "ELASTIC_API_KEY"
        )

        if not base_url.startswith(
            (
                "https://",
                "http://",
            )
        ):
            raise ValueError(
                "ELASTICSEARCH_URL must start with "
                "'https://' or 'http://'."
            )

        data_stream_name = build_data_stream_name(
            args.namespace
        )

        print(
            f"Namespace: {args.namespace}"
        )

        print(
            f"Target data stream: {data_stream_name}"
        )

        with requests.Session() as session:
            session.headers.update(
                {
                    "Authorization": (
                        f"ApiKey {api_key}"
                    ),
                    "Accept": "application/json",
                    "User-Agent": (
                        "synthetic-network-loader/2.0"
                    ),
                }
            )

            ensure_data_stream(
                session=session,
                base_url=base_url,
                data_stream_name=data_stream_name,
            )

            rng = random.Random(
                args.seed
            )

            indexed = 0

            for offset in range(
                0,
                args.count,
                args.batch_size,
            ):
                current_batch_size = min(
                    args.batch_size,
                    args.count - offset,
                )

                documents = [
                    generate_document(
                        rng=rng,
                        namespace=args.namespace,
                    )
                    for _ in range(
                        current_batch_size
                    )
                ]

                indexed += send_bulk_batch(
                    session=session,
                    base_url=base_url,
                    data_stream_name=data_stream_name,
                    documents=documents,
                )

                print(
                    f"Indexed "
                    f"{indexed}/{args.count} "
                    f"documents."
                )

        print(
            f"Completed successfully. "
            f"Indexed {indexed} artificial documents "
            f"into '{data_stream_name}' "
            f"(namespace='{args.namespace}')."
        )

        return 0

    except (
        RequestException,
        RuntimeError,
        ValueError,
    ) as exc:
        print(
            f"ERROR: {exc}",
            file=sys.stderr,
        )

        return 1


if __name__ == "__main__":
    sys.exit(main())
