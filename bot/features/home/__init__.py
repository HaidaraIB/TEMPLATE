"""/start, /admin and the home buttons. Other features import `fallbacks()` from here."""

from bot.core.feature import Feature
from bot.features.home.handlers import fallbacks, handlers

feature = Feature(name="home", handlers=handlers)

__all__ = ["fallbacks", "feature"]
