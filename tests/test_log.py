import json
import logging

from kryvanta.config import Settings
from kryvanta.log import JsonFormatter, configure_logging


def test_json_formatter() -> None:
    record = logging.LogRecord("x", logging.INFO, __file__, 1, "hello %s", ("w",), None)
    data = json.loads(JsonFormatter().format(record))
    assert data["msg"] == "hello w"
    assert data["level"] == "INFO"


def test_configure_sets_level() -> None:
    configure_logging(Settings(log_level="WARNING"))
    assert logging.getLogger().level == logging.WARNING
