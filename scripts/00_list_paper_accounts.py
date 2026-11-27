"""Lists EVERY paper account you have, with its money and positions.

Use it to find the account that holds your real paper trades, then put its ID
in config/settings.yaml under  trading: acc_id: <ID>
READ-ONLY: it never places or cancels orders.

Run from the project folder:   python scripts/00_list_paper_accounts.py
"""

import sys  # used to return an exit code (0 = OK, 1 = failed)

import pandas as pd  # used to print the result as a wide, readable table

from ema20_algo.broker import MoomooClient, MoomooError  # our safe moomoo wrapper
from ema20_algo.config import load_settings  # settings loader
from ema20_algo.logger import get_logger  # shared logger

log = get_logger("list_accounts")  # logger for this script


def main() -> int:
    """Prints a table of all paper accounts; returns 0 if it worked, 1 if not."""
    settings = load_settings()  # read config/settings.yaml
    try:
        with MoomooClient(settings) as client:  # connect to OpenD (auto-closes at the end)
            table = client.list_paper_accounts()  # one row per paper account
    except MoomooError as e:  # moomoo said no
        log.error("FAILED - %s", e)  # show why
        return 1  # "failed" exit code
    if table.empty:  # no paper accounts at all
        log.warning("No paper accounts found.")
        return 1
    pd.set_option("display.width", 200)  # don't wrap the table on a normal screen
    pd.set_option("display.max_colwidth", 60)  # allow long ticker lists
    print("\nYOUR PAPER ACCOUNTS:\n")  # heading
    print(table.to_string(index=False))  # the table itself, without row numbers
    print("\nPick the acc_id that holds your positions and put it in config/settings.yaml (trading: acc_id: ...)")
    return 0  # success


if __name__ == "__main__":  # only run when executed directly
    sys.exit(main())  # pass the exit code back to Windows
