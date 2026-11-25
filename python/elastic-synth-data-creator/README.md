# Elastic Synthetic Network Data Sender

A Python-based utility designed to generate and ingest synthetic network security events into Elasticsearch for testing, development, and demonstration purposes.

The script generates ECS-style firewall events containing source and destination IP addresses, network protocols, connection actions, firewall rules, and other security-related metadata.

It supports namespace-specific Elasticsearch data streams, automatically creates missing data streams and their required index template, and uses the Elasticsearch Bulk API for efficient data ingestion.

**Key features:**
- Configurable event count and bulk batch size.
- Namespace-specific ingestion for environment isolation.
- Automatic data stream and index template creation.
- Synthetic firewall traffic with allow/deny actions.
- Randomized event generation with optional reproducible seeds.
- API key authentication.
- HTTP response validation and bulk indexing error handling.

**Intended use:** Elasticsearch ingestion testing, dashboard development, namespace isolation validation, and security analytics demonstrations.

**Security note:** TLS certificate verification is currently disabled in the script. This configuration should only be used in controlled testing environments.
