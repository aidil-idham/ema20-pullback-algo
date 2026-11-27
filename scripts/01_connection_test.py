"""STEP 1 - Connection test.

Checks that Python can reach OpenD, read a live quote, find your paper account
and read its funds + positions. READ-ONLY: it never places or cancels orders.

Run from the project folder:   python scripts/01_connection_test.py
"""

import sys  # used to return an exit code (0 = OK, 1 = failed)

from ema20_algo.broker import MoomooClient, MoomooError  # our safe moomoo wrapper
from ema20_algo.config import ConfigError, load_settings  # settings loader + its error type
from ema20_algo.logger import get_logger  # shared logger

log = get_logger("connection_test")  # logger for this script


def main() -> int:
    """Runs every check and returns 0 if all passed, 1 if anything failed."""
    try:
        settings = load_settings()  # read + validate config/settings.yaml
    except ConfigError as e:  # bad or missing settings
        log.error("Settings problem: %s", e)  # explain what is wrong
        return 1  # stop with "failed"

    try:
        with MoomooClient(settings) as client:  # connects, checks login, finds paper account; auto-closes
            log.info("CHECK 1 PASSED - OpenD logged in, paper account %s", client.acc_id)

            snap = client.snapshot([settings.test_ticker]).iloc[0]  # live snapshot for the test ticker (first row)
            log.info(
                "CHECK 2 PASSED - %s last=%s volume=%s (updated %s)",
                snap.get("code"),
                snap.get("last_price"),
                snap.get("volume"),
                snap.get("update_time"),
            )

            info = client.account_info()  # cash / equity of the paper account
            log.info(
                "CHECK 3 PASSED - total assets=%s cash=%s buying power=%s",
                info.get("total_assets"),
                info.get("cash"),
                info.get("power"),
            )

            pos = client.positions()  # all open paper positions
            log.info("CHECK 4 PASSED - %d open position(s)", len(pos))
            if not pos.empty:  # only print the table if there is something in it
                cols = [
                    c
                    for c in ["code", "stock_name", "qty", "cost_price", "nominal_price", "pl_val", "pl_ratio"]
                    if c in pos.columns
                ]  # keep only columns this SDK version returns
                print(pos[cols].to_string(index=False))  # print as a clean table
    except MoomooError as e:  # any moomoo failure ends up here with a clear message
        log.error("FAILED - %s", e)
        return 1  # "failed" exit code
    except Exception:  # anything unexpected (e.g. OpenD not running)
        log.exception("Unexpected error - is OpenD open and logged in?")  # prints the full error trace
        return 1

    log.info("ALL CHECKS PASSED - ready for step 2")  # everything worked
    return 0  # "success" exit code


if __name__ == "__main__":  # only run when executed directly
    sys.exit(main())  # pass the exit code back to Windows
