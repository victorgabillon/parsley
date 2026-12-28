"""Logger module for the Parsley application."""

import logging

_parsley_logger: logging.Logger = logging.getLogger("parsley_app")
_parsley_logger.addHandler(logging.NullHandler())


def get_parsley_logger() -> logging.Logger:
    """Return the shared Parsley logger instance."""
    return _parsley_logger


def set_parsley_logger(new_logger: logging.Logger) -> None:
    """Update the shared logger configuration using another logger.

    The logger identity stays the same, but its level and handlers
    are replaced.
    """
    logger = get_parsley_logger()

    logger.handlers.clear()
    for handler in new_logger.handlers:
        logger.addHandler(handler)

    logger.setLevel(new_logger.level)


def set_verbosity(level: int) -> None:
    """Set verbosity level of the shared Parsley logger."""
    logger = get_parsley_logger()
    logger.setLevel(level)

    for handler in logger.handlers:
        handler.setLevel(level)
