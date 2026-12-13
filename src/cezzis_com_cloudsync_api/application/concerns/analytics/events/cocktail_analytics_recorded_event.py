"""Cocktail analytics recorded event for batched search query / cocktail hit entries from the Cocktails API."""

import json
import logging
import re
from typing import Any

from injector import inject
from mediatr import GenericQuery, Mediator
from pydantic import Field

from cezzis_com_cloudsync_api.application.concerns.integrations.events.integration_event import IIntegrationEvent

# Matches the boundary between a lower-case/digit and an upper-case letter, e.g. the "t|Type" in "EventType".
_CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")


def _normalize_key(key: Any) -> str:
    """Normalize a wire key (PascalCase, camelCase or snake_case) to stable snake_case."""
    return _CAMEL_BOUNDARY.sub("_", str(key)).lower()


class CocktailAnalyticsRecordedEvent(IIntegrationEvent, GenericQuery[bool]):
    """Event triggered when a batch of cocktail analytics entries arrives from the Cocktails API."""

    raw_payload: dict[str, Any] = Field(...)


@Mediator.handler
class CocktailAnalyticsRecordedEventCommandHandler:
    """Handler for CocktailAnalyticsRecordedEvent - emits one structured log record per analytics entry.

    Each entry is emitted as a single JSON log record through the existing OpenTelemetry logging
    pipeline (logger -> OTLP -> Elastic/Kibana). The batch envelope casing is produced by the .NET
    publisher, so envelope and entry keys are matched case-insensitively and re-emitted with stable
    snake_case field names.
    """

    @inject
    def __init__(self) -> None:
        """Initialize the handler."""
        self.logger = logging.getLogger("cocktail_analytics_recorded_event_command_handler")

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

        return True

    @staticmethod
    def _extract_entries(raw_payload: dict[str, Any]) -> list[Any]:
        """Pull the entries list out of the batch envelope, tolerating any casing of the envelope keys."""

        if not isinstance(raw_payload, dict):
            raise ValueError("Cocktail analytics batch payload must be a JSON object")

        normalized_payload = {_normalize_key(key): value for key, value in raw_payload.items()}
        entries = normalized_payload.get("entries")
        if entries is None:
            raise ValueError("Cocktail analytics batch payload is missing the 'entries' collection")
        if not isinstance(entries, list):
            raise ValueError("Cocktail analytics batch 'entries' must be a list")

        return entries

    def _log_entry(self, entry: dict[str, Any]) -> None:
        """Emit a single analytics entry as one JSON log record with stable snake_case field names."""

        normalized_entry = {_normalize_key(key): value for key, value in entry.items()}
        record = {
            "event_type": normalized_entry.get("event_type"),
            "locale": normalized_entry.get("locale"),
            "accept_language": normalized_entry.get("accept_language"),
            "search_text": normalized_entry.get("search_text"),
            "cocktail_id": normalized_entry.get("cocktail_id"),
            "request_path_query": normalized_entry.get("request_path_query"),
            "user_id": normalized_entry.get("user_id"),
            "recorded_at": normalized_entry.get("recorded_at"),
        }
        self.logger.info(json.dumps(record, default=str))
