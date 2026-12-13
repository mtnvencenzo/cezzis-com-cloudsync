"""Test cases for SchedulerOptions availability test population."""

import os
from unittest.mock import patch

from cezzis_com_cloudsync_api.domain.config.scheduler_options import AvailabilityTest, SchedulerOptions


class TestSchedulerOptionsAvailabilityTests:
    """Test cases for the populate_availability_tests validator."""

    def test_validator_builds_all_tests_marked_as_bot(self):
        """Test that validator-built availability tests are marked with client_type='bot'."""
        with patch.dict(os.environ, {}, clear=True):
            options = SchedulerOptions()

        assert len(options.availability_tests) == 4
        assert [test.name for test in options.availability_tests] == [
            "Cocktails API",
            "Accounts API",
            "Cezzis.com",
            "AISearch API",
        ]
        assert all(test.client_type == "bot" for test in options.availability_tests)

    def test_validator_explicit_tests_are_preserved(self):
        """Test that an explicitly provided availability tests list is not replaced by the validator."""
        explicit = [AvailabilityTest(name="Custom", expected_status_code=200, url="http://custom/ping")]

        with patch.dict(os.environ, {}, clear=True):
            options = SchedulerOptions(availability_tests=explicit)

        assert len(options.availability_tests) == 1
        assert options.availability_tests[0].name == "Custom"
        assert options.availability_tests[0].client_type is None
