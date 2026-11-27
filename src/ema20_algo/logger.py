"""One place to set up logging: messages go to the screen AND to a log file in logs/."""

from __future__ import annotations  # modern type hints on older Python

import logging  # Python's built-in logging system
from datetime import datetime  # used to put today's date in the log file name

from ema20_algo.config import PROJECT_ROOT  # project folder, so logs always land in <project>/logs

LOG_DIR = PROJECT_ROOT / "logs"  # folder where log files are saved
LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"  # time | level | module | message


def get_logger(name: str = "ema20_algo") -> logging.Logger:
    """Returns a logger that prints to the console and writes to logs/YYYY-MM-DD.log."""
    logger = logging.getLogger(name)  # get (or create) a logger with this name
    if logger.handlers:  # if we already set it up before...
        return logger  # ...return it as-is so lines don't print twice
    logger.setLevel(logging.INFO)  # show INFO and more serious messages

    console = logging.StreamHandler()  # handler that prints to the terminal
    console.setFormatter(logging.Formatter(LOG_FORMAT, "%H:%M:%S"))  # short time format on screen
    logger.addHandler(console)  # attach it to the logger

    LOG_DIR.mkdir(exist_ok=True)  # create the logs folder if it doesn't exist yet
    log_file = LOG_DIR / f"{datetime.now():%Y-%m-%d}.log"  # one log file per day
    file_handler = logging.FileHandler(log_file, encoding="utf-8")  # handler that writes to that file
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT))  # full date+time in the file
    logger.addHandler(file_handler)  # attach it to the logger

    logger.propagate = False  # don't also send messages to the root logger (avoids duplicates)
    return logger  # ready to use: logger.info("hello")
