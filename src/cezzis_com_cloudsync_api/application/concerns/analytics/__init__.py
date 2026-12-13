"""Analytics concerns for handling batched cocktail analytics events."""

from cezzis_com_cloudsync_api.application.concerns.analytics.events import (
    CocktailAnalyticsRecordedEvent,
    CocktailAnalyticsRecordedEventCommandHandler,
)

__all__ = [
    "CocktailAnalyticsRecordedEvent",
    "CocktailAnalyticsRecordedEventCommandHandler",
]
