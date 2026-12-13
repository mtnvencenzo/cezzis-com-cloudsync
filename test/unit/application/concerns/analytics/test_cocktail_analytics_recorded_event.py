"""Test cases for CocktailAnalyticsRecordedEvent and CocktailAnalyticsRecordedEventCommandHandler."""

import json
import logging

import pytest

from cezzis_com_cloudsync_api.application.concerns.analytics.events.cocktail_analytics_recorded_event import (
    CocktailAnalyticsRecordedEvent,
    CocktailAnalyticsRecordedEventCommandHandler,
)

HANDLER_LOGGER = "cocktail_analytics_recorded_event_command_handler"


def _pascal_case_batch() -> dict:
    """A batch envelope shaped like the .NET publisher output (PascalCase wire keys)."""
    return {
        "BatchId": "b1",
        "PublishedAt": "2026-12-13T00:00:00Z",
        "Entries": [
            {
                "EventType": "search_query",
                "Locale": "en-US",
                "AcceptLanguage": "en-US,en;q=0.9",
                "SearchText": "mojito",
                "RequestPathQuery": "/search/semantic?q=mojito",
                "UserId": None,
                "RecordedAt": "2026-12-13T00:00:00Z",
            },
            {
                "EventType": "cocktail_hit",
                "Locale": "en-US",
                "AcceptLanguage": "en-US,en;q=0.9",
                "CocktailId": "absinthe-frappe",
                "RequestPathQuery": "/cocktails/absinthe-frappe",
                "UserId": None,
                "RecordedAt": "2026-12-13T00:00:01Z",
            },
        ],
    }


def _is_json_record(record: logging.LogRecord) -> bool:
    """True when the log record message parses as a JSON object (analytics entries)."""
    try:
        parsed = json.loads(record.getMessage())
    except (TypeError, ValueError):
        return False
    return isinstance(parsed, dict)


class TestCocktailAnalyticsRecordedEvent:
    """Test cases for CocktailAnalyticsRecordedEvent model."""

    def test_create_with_raw_payload(self):
        """Test creating event with raw payload."""
        payload = _pascal_case_batch()
        event = CocktailAnalyticsRecordedEvent(raw_payload=payload)
        assert event.raw_payload == payload

    def test_raw_payload_is_required(self):
        """Test that raw_payload is a required field."""
        with pytest.raises(Exception):  # noqa: B017
            CocktailAnalyticsRecordedEvent(raw_payload=None)  # type: ignore[arg-type]

    def test_no_extra_base_fields(self):
        """Test that no wasted base fields (correlation_id, id, creation_date) are generated."""
        event = CocktailAnalyticsRecordedEvent(raw_payload={"key": "value"})
        field_names = set(type(event).model_fields.keys())
        assert "correlation_id" not in field_names


class TestCocktailAnalyticsRecordedEventCommandHandler:
    """Test cases for CocktailAnalyticsRecordedEventCommandHandler."""

    @pytest.mark.anyio
    async def test_handle_emits_one_log_record_per_entry(self, caplog):
        """Test that each entry in the batch is emitted as one JSON log record with snake_case fields."""
        handler = CocktailAnalyticsRecordedEventCommandHandler()
        event = CocktailAnalyticsRecordedEvent(raw_payload=_pascal_case_batch())

        with caplog.at_level(logging.INFO, logger=HANDLER_LOGGER):
            result = await handler.handle(event)

        assert result is True

        json_records = [json.loads(record.getMessage()) for record in caplog.records]
        assert len(json_records) == 2

        search_record = json_records[0]
        assert search_record["event_type"] == "search_query"
        assert search_record["locale"] == "en-US"
        assert search_record["accept_language"] == "en-US,en;q=0.9"
        assert search_record["search_text"] == "mojito"
        assert search_record["cocktail_id"] is None
        assert search_record["request_path_query"] == "/search/semantic?q=mojito"
        assert search_record["user_id"] is None
        assert search_record["recorded_at"] == "2026-12-13T00:00:00Z"

        hit_record = json_records[1]
        assert hit_record["event_type"] == "cocktail_hit"
        assert hit_record["search_text"] is None
        assert hit_record["cocktail_id"] == "absinthe-frappe"

    @pytest.mark.anyio
    async def test_handle_accepts_camel_case_envelope(self, caplog):
        """Test that a camelCase batch envelope (as opposed to PascalCase) is handled identically."""
        handler = CocktailAnalyticsRecordedEventCommandHandler()
        payload = {
            "batchId": "b1",
            "publishedAt": "2026-12-13T00:00:00Z",
            "entries": [
                {
                    "eventType": "search_query",
                    "locale": "en-US",
                    "searchText": "mojito",
                    "recordedAt": "2026-12-13T00:00:00Z",
                }
            ],
        }
        event = CocktailAnalyticsRecordedEvent(raw_payload=payload)

        with caplog.at_level(logging.INFO, logger=HANDLER_LOGGER):
            result = await handler.handle(event)

        assert result is True

        json_records = [json.loads(record.getMessage()) for record in caplog.records]
        assert len(json_records) == 1
        assert json_records[0]["event_type"] == "search_query"
        assert json_records[0]["search_text"] == "mojito"

    @pytest.mark.anyio
    async def test_handle_empty_entries_emits_nothing(self, caplog):
        """Test that a batch with an empty entries list emits no records but still succeeds."""
        handler = CocktailAnalyticsRecordedEventCommandHandler()
        event = CocktailAnalyticsRecordedEvent(raw_payload={"batchId": "b1", "entries": []})

        with caplog.at_level(logging.INFO, logger=HANDLER_LOGGER):
            result = await handler.handle(event)

        assert result is True
        assert caplog.records == []

    @pytest.mark.anyio
    async def test_handle_missing_entries_returns_false(self):
        """Test that a batch missing the entries collection is logged and returns False without raising."""
        handler = CocktailAnalyticsRecordedEventCommandHandler()
        event = CocktailAnalyticsRecordedEvent(raw_payload={"batchId": "b1"})

        result = await handler.handle(event)

        assert result is False

    @pytest.mark.anyio
    async def test_handle_entries_not_a_list_returns_false(self):
        """Test that a batch whose entries is not a list is logged and returns False without raising."""
        handler = CocktailAnalyticsRecordedEventCommandHandler()
        event = CocktailAnalyticsRecordedEvent(raw_payload={"batchId": "b1", "entries": "not-a-list"})

        result = await handler.handle(event)

        assert result is False

    @pytest.mark.anyio
    async def test_handle_drops_non_dict_entries(self, caplog):
        """Test that non-dict entries are dropped (with a warning) while valid entries are still emitted."""
        handler = CocktailAnalyticsRecordedEventCommandHandler()
        payload = {
            "batchId": "b1",
            "entries": [
                "not-a-dict",
                {"eventType": "search_query", "searchText": "mojito"},
            ],
        }
        event = CocktailAnalyticsRecordedEvent(raw_payload=payload)

        with caplog.at_level(logging.INFO, logger=HANDLER_LOGGER):
            result = await handler.handle(event)

        assert result is True

        json_records = [json.loads(record.getMessage()) for record in caplog.records if _is_json_record(record)]
        assert len(json_records) == 1
        assert json_records[0]["event_type"] == "search_query"

        warning_records = [record for record in caplog.records if record.levelno == logging.WARNING]
        assert len(warning_records) == 1
