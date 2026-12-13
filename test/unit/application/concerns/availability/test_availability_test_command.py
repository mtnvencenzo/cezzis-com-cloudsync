"""Test cases for AvailabilityTestCommand and AvailabilityTestCommandHandler."""

from unittest.mock import MagicMock, patch

import pytest

from cezzis_com_cloudsync_api.application.concerns.availability.commands.availability_test_command import (
    AvailabilityTestCommand,
    AvailabilityTestCommandHandler,
)
from cezzis_com_cloudsync_api.domain.config.scheduler_options import AvailabilityTest

MODULE = "cezzis_com_cloudsync_api.application.concerns.availability.commands.availability_test_command"


def _create_command(**test_kwargs) -> AvailabilityTestCommand:
    """Helper to build an AvailabilityTestCommand with sensible probe defaults."""
    defaults = {
        "name": "Test API",
        "url": "http://test/api/v1/health/ping",
        "expected_status_code": 200,
    }
    defaults.update(test_kwargs)
    return AvailabilityTestCommand(AvailabilityTest(**defaults))


class TestAvailabilityTestCommandHandler:
    """Test cases for AvailabilityTestCommandHandler."""

    @pytest.mark.anyio
    async def test_client_type_header_sent_when_set(self):
        """Test that X-Client-Type is sent when the availability test defines a client type."""
        command = _create_command(client_type="bot")
        handler = AvailabilityTestCommandHandler()

        mocked_response = MagicMock(status_code=200, content=b"pong")
        with patch(f"{MODULE}.httpx.get", return_value=mocked_response) as mocked_get:
            result = await handler.handle(command)

        assert result is True
        headers = mocked_get.call_args.kwargs["headers"]
        assert headers["X-Client-Type"] == "bot"

    @pytest.mark.anyio
    async def test_client_type_header_not_sent_when_unset(self):
        """Test that X-Client-Type is omitted when the availability test has no client type."""
        command = _create_command()
        handler = AvailabilityTestCommandHandler()

        mocked_response = MagicMock(status_code=200, content=b"pong")
        with patch(f"{MODULE}.httpx.get", return_value=mocked_response) as mocked_get:
            result = await handler.handle(command)

        assert result is True
        headers = mocked_get.call_args.kwargs["headers"]
        assert "X-Client-Type" not in headers

    @pytest.mark.anyio
    async def test_authorization_header_and_client_type_sent_together(self):
        """Test that a custom authorization header and the client type marker are both sent."""
        command = _create_command(authorization_header="X-Key: secret", client_type="bot")
        handler = AvailabilityTestCommandHandler()

        mocked_response = MagicMock(status_code=200, content=b"pong")
        with patch(f"{MODULE}.httpx.get", return_value=mocked_response) as mocked_get:
            result = await handler.handle(command)

        assert result is True
        headers = mocked_get.call_args.kwargs["headers"]
        assert headers == {"X-Key": "secret", "X-Client-Type": "bot"}

    @pytest.mark.anyio
    async def test_unexpected_status_code_returns_false(self):
        """Test that a mismatched status code is reported as a failure."""
        command = _create_command(expected_status_code=200, client_type="bot")
        handler = AvailabilityTestCommandHandler()

        mocked_response = MagicMock(status_code=500, content=b"")
        with patch(f"{MODULE}.httpx.get", return_value=mocked_response):
            result = await handler.handle(command)

        assert result is False

    @pytest.mark.anyio
    async def test_exception_returns_false(self):
        """Test that an exception during the probe is reported as a failure without raising."""
        command = _create_command()
        handler = AvailabilityTestCommandHandler()

        with patch(f"{MODULE}.httpx.get", side_effect=RuntimeError("boom")):
            result = await handler.handle(command)

        assert result is False
