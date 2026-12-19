"""Test cases for CocktailAnalyticsRecordedEvent and CocktailAnalyticsRecordedEventCommandHandler."""

import json
import logging
import time
from typing import Any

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
                "UserAgent": "Mozilla/5.0 (compatible; Googlebot/2.1)",
                "SearchText": "mojito",
                "ResultCount": 0,
                "RequestPathQuery": "/search/semantic?q=mojito",
                "UserId": None,
                "RecordedAt": "2026-12-13T00:00:00Z",
            },
            {
                "EventType": "cocktail_hit",
                "Locale": "en-US",
                "AcceptLanguage": "en-US,en;q=0.9",
                "UserAgent": "curl/8.5.0",
                "CocktailId": "absinthe-frappe",
                "RequestPathQuery": "/cocktails/absinthe-frappe",
                "UserId": None,
                "RecordedAt": "2026-12-13T00:00:01Z",
            },
        ],
    }


def _cloud_event_envelope(data: Any) -> dict:
    """A Dapr CloudEvent envelope as delivered to an app route by the sidecar."""
    return {
        "id": "67d3f6a1-0000-0000-0000-000000000001",
        "source": "cezzis-com-cocktails-api",
        "specversion": "1.0",
        "type": "com.cezzis.cocktails.analytics.recorded",
        "datacontenttype": "application/json",
        "data": data,
        "topic": "cocktails-analytics",
        "pubsubname": "cezzis-com-cloudsync-api-cloudsync",
    }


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
    async def test_handle_emits_one_log_record_per_entry(self, otel_log_records):
        """Test that each entry in the batch is emitted as one OTel log record carrying the entry fields as attributes."""
        handler = CocktailAnalyticsRecordedEventCommandHandler()
        event = CocktailAnalyticsRecordedEvent(raw_payload=_pascal_case_batch())

        result = await handler.handle(event)

        assert result is True

        assert len(otel_log_records) == 2

        search_attributes = otel_log_records[0].log_record.attributes
        assert search_attributes["event_type"] == "search_query"
        assert search_attributes["locale"] == "en-US"
        assert search_attributes["accept_language"] == "en-US,en;q=0.9"
        assert search_attributes["user_agent"] == "Mozilla/5.0 (compatible; Googlebot/2.1)"
        assert search_attributes["search_text"] == "mojito"
        assert search_attributes["result_count"] == 0  # zero is a real value, not dropped like None
        assert "cocktail_id" not in search_attributes  # None values are dropped
        assert search_attributes["request_path_query"] == "/search/semantic?q=mojito"
        assert "user_id" not in search_attributes
        assert search_attributes["recorded_at"] == "2026-12-13T00:00:00Z"

        hit_attributes = otel_log_records[1].log_record.attributes
        assert hit_attributes["event_type"] == "cocktail_hit"
        assert hit_attributes["user_agent"] == "curl/8.5.0"
        assert "result_count" not in hit_attributes
        assert "search_text" not in hit_attributes
        assert hit_attributes["cocktail_id"] == "absinthe-frappe"

    @pytest.mark.anyio
    async def test_handle_accepts_camel_case_envelope(self, otel_log_records):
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

        result = await handler.handle(event)

        assert result is True

        assert len(otel_log_records) == 1
        assert otel_log_records[0].log_record.attributes["event_type"] == "search_query"
        assert otel_log_records[0].log_record.attributes["search_text"] == "mojito"

    @pytest.mark.anyio
    async def test_handle_empty_entries_emits_nothing(self, otel_log_records):
        """Test that a batch with an empty entries list emits no records but still succeeds."""
        handler = CocktailAnalyticsRecordedEventCommandHandler()
        event = CocktailAnalyticsRecordedEvent(raw_payload={"batchId": "b1", "entries": []})

        result = await handler.handle(event)

        assert result is True
        assert otel_log_records == []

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
    async def test_handle_drops_non_dict_entries(self, caplog, otel_log_records):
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

        assert len(otel_log_records) == 1
        assert otel_log_records[0].log_record.attributes["event_type"] == "search_query"

        warning_records = [record for record in caplog.records if record.levelno == logging.WARNING]
        assert len(warning_records) == 1

    @pytest.mark.anyio
    async def test_handle_cloud_event_wrapped_batch(self, otel_log_records):
        """Test that a Dapr CloudEvent-wrapped batch (object data) is unwrapped and processed."""
        handler = CocktailAnalyticsRecordedEventCommandHandler()
        event = CocktailAnalyticsRecordedEvent(raw_payload=_cloud_event_envelope(_pascal_case_batch()))

        result = await handler.handle(event)

        assert result is True
        assert len(otel_log_records) == 2
        assert otel_log_records[0].log_record.attributes["event_type"] == "search_query"
        assert otel_log_records[1].log_record.attributes["event_type"] == "cocktail_hit"

    @pytest.mark.anyio
    async def test_handle_cloud_event_wrapped_with_json_string_data(self, otel_log_records):
        """Test that a CloudEvent whose data field is a JSON-encoded string is unwrapped and processed."""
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
        event = CocktailAnalyticsRecordedEvent(raw_payload=_cloud_event_envelope(json.dumps(payload)))

        result = await handler.handle(event)

        assert result is True
        assert len(otel_log_records) == 1
        assert otel_log_records[0].log_record.attributes["event_type"] == "search_query"
        assert otel_log_records[0].log_record.attributes["search_text"] == "mojito"

    @pytest.mark.anyio
    async def test_handle_double_wrapped_cloud_event(self, otel_log_records):
        """Test that nested CloudEvent envelopes are unwrapped down to the batch carrying entries."""
        handler = CocktailAnalyticsRecordedEventCommandHandler()
        inner = _cloud_event_envelope(
            {"batchId": "b1", "entries": [{"eventType": "search_query", "searchText": "mojito"}]}
        )
        outer = _cloud_event_envelope(inner)
        event = CocktailAnalyticsRecordedEvent(raw_payload=outer)

        result = await handler.handle(event)

        assert result is True
        assert len(otel_log_records) == 1
        assert otel_log_records[0].log_record.attributes["search_text"] == "mojito"

    @pytest.mark.anyio
    async def test_handle_logs_success_with_structured_counts(self, caplog, otel_log_records):
        """Test that a successful run logs exactly one INFO record whose counts are structured properties, not message text."""
        handler = CocktailAnalyticsRecordedEventCommandHandler()
        event = CocktailAnalyticsRecordedEvent(
            raw_payload={"batchId": "b1", "entries": [{"eventType": "search_query"}, "not-a-dict"]}
        )

        with caplog.at_level(logging.INFO, logger=HANDLER_LOGGER):
            result = await handler.handle(event)

        assert result is True

        info_records = [record for record in caplog.records if record.levelno == logging.INFO]
        assert len(info_records) == 1
        assert info_records[0].getMessage() == "Cocktail analytics batch processed successfully"
        assert info_records[0].entries_emitted == 1
        assert info_records[0].entries_dropped == 1

    @pytest.mark.anyio
    async def test_handle_uses_entry_recorded_at_as_log_timestamp(self, otel_log_records):
        """Test that the OTel log record timestamp is the entry's recorded_at (event time), not processing time."""
        handler = CocktailAnalyticsRecordedEventCommandHandler()
        payload = {
            "batchId": "b1",
            "entries": [
                {
                    "eventType": "search_query",
                    "searchText": "mojito",
                    "recordedAt": "2026-12-13T00:00:00Z",
                }
            ],
        }
        event = CocktailAnalyticsRecordedEvent(raw_payload=payload)

        result = await handler.handle(event)

        assert result is True
        assert len(otel_log_records) == 1
        # 2026-12-13T00:00:00Z in epoch nanoseconds
        assert otel_log_records[0].log_record.timestamp == 1797120000000000000
        # The observed timestamp remains the (now) processing time, not the event time
        assert otel_log_records[0].log_record.observed_timestamp >= 1797120000000000000

    @pytest.mark.anyio
    async def test_handle_normalises_offset_recorded_at_to_instant(self, otel_log_records):
        """Test that a recorded_at with a non-UTC offset resolves to the same instant as its UTC form."""
        handler = CocktailAnalyticsRecordedEventCommandHandler()
        payload = {
            "batchId": "b1",
            "entries": [
                {"eventType": "search_query", "searchText": "mojito", "recordedAt": "2026-12-13T02:00:00+02:00"}
            ],
        }
        event = CocktailAnalyticsRecordedEvent(raw_payload=payload)

        result = await handler.handle(event)

        assert result is True
        assert otel_log_records[0].log_record.timestamp == 1797120000000000000

    @pytest.mark.anyio
    async def test_handle_falls_back_to_now_when_recorded_at_missing(self, otel_log_records):
        """Test that an entry without recorded_at still gets a plausible processing-time timestamp."""
        handler = CocktailAnalyticsRecordedEventCommandHandler()
        event = CocktailAnalyticsRecordedEvent(
            raw_payload={"batchId": "b1", "entries": [{"eventType": "search_query"}]}
        )

        before_ns = time.time_ns()
        result = await handler.handle(event)
        after_ns = time.time_ns()

        assert result is True
        assert before_ns <= otel_log_records[0].log_record.timestamp <= after_ns

    @pytest.mark.anyio
    async def test_handle_falls_back_to_now_when_recorded_at_unparseable(self, otel_log_records):
        """Test that a malformed recorded_at falls back to the current time rather than dropping the entry."""
        handler = CocktailAnalyticsRecordedEventCommandHandler()
        payload = {
            "batchId": "b1",
            "entries": [{"eventType": "search_query", "searchText": "mojito", "recordedAt": "not-a-timestamp"}],
        }
        event = CocktailAnalyticsRecordedEvent(raw_payload=payload)

        before_ns = time.time_ns()
        result = await handler.handle(event)
        after_ns = time.time_ns()

        assert result is True
        assert len(otel_log_records) == 1
        assert before_ns <= otel_log_records[0].log_record.timestamp <= after_ns
