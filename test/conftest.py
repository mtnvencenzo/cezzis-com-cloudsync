"""Shared pytest fixtures for the cloudsync unit test suite."""

from typing import Any

import pytest
from opentelemetry._logs import set_logger_provider
from opentelemetry.sdk._logs import LoggerProvider, LogRecordProcessor


class _CapturingLogRecordProcessor(LogRecordProcessor):
    """A LogRecordProcessor that accumulates emitted log records in memory so tests can assert on them."""

    def __init__(self) -> None:
        self.records: list[Any] = []

    def on_emit(self, log_data: Any) -> None:
        self.records.append(log_data)

    def shutdown(self) -> None:
        pass

    def force_flush(self, timeout_millis: int = 0) -> bool:
        return True


@pytest.fixture(scope="session")
def _otel_log_capture_processor() -> _CapturingLogRecordProcessor:
    """Install a process-wide capturing OTel LoggerProvider (the API permits setting it once per process)."""
    processor = _CapturingLogRecordProcessor()
    provider = LoggerProvider(resource=None)
    provider.add_log_record_processor(processor)
    set_logger_provider(provider)
    return processor


@pytest.fixture
def otel_log_records(_otel_log_capture_processor: _CapturingLogRecordProcessor) -> list[Any]:
    """Return the list of OTel log records emitted during the current test (cleared first)."""
    _otel_log_capture_processor.records.clear()
    return _otel_log_capture_processor.records
