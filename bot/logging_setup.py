import logging
from logging.handlers import RotatingFileHandler

from bot.config import Settings

FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"


def setup_logging(settings: Settings) -> None:
    log_dir = settings.data_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        format=FORMAT,
        level=settings.log_level.upper(),
        handlers=[
            logging.StreamHandler(),
            RotatingFileHandler(
                log_dir / "bot.log", maxBytes=5_000_000, backupCount=3, encoding="utf-8"
            ),
        ],
    )
    logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per API call otherwise
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
