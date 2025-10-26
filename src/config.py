from constants import CONFIG
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from models.config import Config


_config = None


def get_config() -> "Config":
    global _config
    if not _config:
        from models.config import Config

        _config = Config.model_validate(CONFIG)
    return _config
