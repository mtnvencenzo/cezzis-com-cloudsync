"""Cocktail analytics events received from the Cocktails API via Dapr input bindings."""

from cezzis_com_cloudsync_api.application.concerns.analytics.events.cocktail_analytics_recorded_event import (
    CocktailAnalyticsRecordedEvent,
    CocktailAnalyticsRecordedEventCommandHandler,
)

__all__ = [
    "CocktailAnalyticsRecordedEvent",
    "CocktailAnalyticsRecordedEventCommandHandler",
]
