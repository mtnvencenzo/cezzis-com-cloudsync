"""Cocktail analytics recorded event for batched search query / cocktail hit entries from the Cocktails API."""

import json
import logging
import re
import time
from datetime import datetime, timezone
from typing import Any

from injector import inject
from mediatr import GenericQuery, Mediator
from opentelemetry._logs import SeverityNumber, get_logger
from pydantic import Field

from cezzis_com_cloudsync_api.application.concerns.integrations.events.integration_event import IIntegrationEvent

# Matches the boundary between a lower-case/digit and an upper-case letter, e.g. the "t|Type" in "EventType".
_CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def _normalize_key(key: Any) -> str:
    """Normalize a wire key (PascalCase, camelCase or snake_case) to stable snake_case."""
    return _CAMEL_BOUNDARY.sub("_", str(key)).lower()


# Upper bound on how many CloudEvent envelopes will be peeled off a payload so a
# pathological payload cannot cause unbounded work.
_MAX_CLOUD_EVENT_DEPTH = 4


def _unwrap_cloud_event(payload: dict[str, Any]) -> dict[str, Any]:
    """Peel Dapr CloudEvent envelopes off an incoming payload.

    Every message Dapr publishes through a pubsub component is wrapped in a CloudEvent
    envelope (``specversion``/``type``/``data``/...), so the batch envelope produced by the
    .NET Cocktails API reaches this service nested under ``data`` rather than at the top
    level. The unwrap is bounded and stops at the first payload carrying ``entries``, so
    unwrapped (raw) deliveries keep working unchanged. A ``data`` field that is a
    JSON-encoded string is decoded before further unwrapping.
    """
    current: Any = payload
    for _ in range(_MAX_CLOUD_EVENT_DEPTH):
        if not isinstance(current, dict):
            break
        normalized = {_normalize_key(key): value for key, value in current.items()}
        if "entries" in normalized:
            break
        data = normalized.get("data")
        if data is None:
            break
        current = json.loads(data) if isinstance(data, str) else data

    return current if isinstance(current, dict) else payload


def _recorded_at_nanoseconds(value: Any) -> int:
    """Parse an entry's recorded_at wire value (ISO 8601, e.g. 2026-12-13T00:00:00Z) into OTel nanoseconds.

    The .NET publisher stamps RecordedAt at capture time; using it as the log record's timestamp keeps
    Elastic's @timestamp aligned with when events actually happened rather than when CloudSync processed
    them (queue delays would otherwise smear events across the processing window). Naive timestamps are
    assumed UTC; anything missing or unparseable falls back to the current time.
    """
    if isinstance(value, str) and value:
        try:
            parsed = datetime.fromisoformat(value)
        except ValueError:
            parsed = None
        if parsed is not None:
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            nanos = int(parsed.timestamp() * 1_000_000_000)
            if nanos > 0:
                return nanos
    return time.time_ns()


class CocktailAnalyticsRecordedEvent(IIntegrationEvent, GenericQuery[bool]):
    """Event triggered when a batch of cocktail analytics entries arrives from the Cocktails API."""

    raw_payload: dict[str, Any] = Field(...)


@Mediator.handler
class CocktailAnalyticsRecordedEventCommandHandler:
    """Handler for CocktailAnalyticsRecordedEvent - emits one OTel log record per analytics entry.

    Each entry is emitted as a single OpenTelemetry log record whose fields are carried as log-record
    attributes (not a JSON body), so Elastic receives structured fields that can be queried and
    aggregated directly in Kibana. The batch envelope produced by the .NET publisher arrives
    wrapped in a Dapr CloudEvent envelope, so the handler peels the wrapping and matches
    envelope and entry keys case-insensitively, re-emitting them with stable snake_case
    attribute names.
    """

    @inject
    def __init__(self) -> None:
        """Initialize the handler."""
        self.logger = logging.getLogger("cocktail_analytics_recorded_event_command_handler")
        self._otel_logger = get_logger("cocktail_analytics_recorded_event_command_handler")

    async def handle(self, event: CocktailAnalyticsRecordedEvent) -> bool:
        """Emit one log record per analytics entry carried by the batch."""

        try:
            entries = self._extract_entries(event.raw_payload)
        except Exception as ex:
            self.logger.exception("Malformed cocktail analytics batch payload; dropping batch", exc_info=ex)
            return False

        malformed_count = 0
        for entry in entries:
            if isinstance(entry, dict):
                self._log_entry(entry)
            else:
                malformed_count += 1

        if malformed_count:
            self.logger.warning("Dropped %d malformed entry/entries from cocktail analytics batch", malformed_count)

        self.logger.info(
            "Cocktail analytics batch processed successfully",
            extra={"entries_emitted": len(entries) - malformed_count, "entries_dropped": malformed_count},
        )

        return True

    @staticmethod
    def _extract_entries(raw_payload: dict[str, Any]) -> list[Any]:
        """Pull the entries list out of the batch envelope, tolerating any casing of the envelope keys and any CloudEvent wrapping."""

        if not isinstance(raw_payload, dict):
            raise ValueError("Cocktail analytics batch payload must be a JSON object")

        batch = _unwrap_cloud_event(raw_payload)
        normalized_payload = {_normalize_key(key): value for key, value in batch.items()}
        entries = normalized_payload.get("entries")
        if entries is None:
            raise ValueError("Cocktail analytics batch payload is missing the 'entries' collection")
        if not isinstance(entries, list):
            raise ValueError("Cocktail analytics batch 'entries' must be a list")

        return entries

    def _log_entry(self, entry: dict[str, Any]) -> None:
        """Emit a single analytics entry as one OTel log record with stable snake_case attribute names.

        The entry fields are carried as OTel log-record attributes rather than a JSON body so Elastic
        receives them as structured fields for Kibana dashboards and aggregations. ``None`` values are
        dropped (dashboards treat absent fields as null) and any non-scalar value is coerced with
        ``str()`` so it remains a valid OTel attribute value.
        """

        normalized_entry = {_normalize_key(key): value for key, value in entry.items()}
        record = {
            "event_type": normalized_entry.get("event_type"),
            "locale": normalized_entry.get("locale"),
            "accept_language": normalized_entry.get("accept_language"),
            "user_agent": normalized_entry.get("user_agent"),
            "search_text": normalized_entry.get("search_text"),
            "result_count": normalized_entry.get("result_count"),
            "cocktail_id": normalized_entry.get("cocktail_id"),
            "request_path_query": normalized_entry.get("request_path_query"),
            "user_id": normalized_entry.get("user_id"),
            "recorded_at": normalized_entry.get("recorded_at"),
        }
        attributes = {
            key: value if isinstance(value, (str, int, float)) else str(value)
            for key, value in record.items()
            if value is not None
        }
        self._otel_logger.emit(
            severity_number=SeverityNumber.INFO,
            severity_text="INFO",
            timestamp=_recorded_at_nanoseconds(normalized_entry.get("recorded_at")),
            observed_timestamp=time.time_ns(),
            attributes=attributes,
        )
