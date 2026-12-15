"""/start, /admin and the home buttons. Other features build conversations with
`conversation()` from here, which wires the shared fallbacks and timeout.
"""

from bot.core.feature import Feature
from bot.features.home.handlers import conversation, fallbacks, handlers

feature = Feature(name="home", handlers=handlers)

__all__ = ["conversation", "fallbacks", "feature"]
