"""A safe wrapper around the moomoo SDK.

Why a wrapper?
- One place to open/close connections (OpenD limits how many you can have).
- moomoo functions return (ret, data) pairs; we turn failures into clear exceptions.
- A hard safety guard: this client ONLY works with the paper (SIMULATE) environment.
"""

from __future__ import annotations  # modern type hints on older Python

import pandas as pd  # moomoo returns results as pandas DataFrames
from moomoo import (
    RET_OK,  # success code returned by every moomoo call
    Currency,  # currency options, e.g. Currency.USD
    OpenQuoteContext,  # market data connection
    OpenSecTradeContext,  # stock/ETF trading connection
    SecurityFirm,  # broker entities (FUTUMY = moomoo Malaysia, etc.)
    TrdEnv,  # SIMULATE (paper) or REAL
    TrdMarket,  # markets, e.g. TrdMarket.US
)

from ema20_algo.config import Settings  # our typed settings object
from ema20_algo.logger import get_logger  # shared logger

log = get_logger(__name__)  # logger named after this module

# Entities to try when auto-detecting (moomoo Malaysia first, since that's the main user)
FIRM_ORDER = ["FUTUMY", "FUTUINC", "FUTUSG", "FUTUSECURITIES", "FUTUAU", "FUTUCA", "FUTUJP"]


class MoomooError(RuntimeError):
    """Raised when a moomoo call fails, with moomoo's own error message inside."""


def _check(ret, data, what: str):
    """Turns moomoo's (ret, data) result into either the data or a MoomooError."""
    if ret != RET_OK:  # anything other than RET_OK is a failure
        raise MoomooError(f"{what} failed: {data}")  # data holds the error text on failure
    return data  # on success, data is the actual result


class MoomooClient:
    """Use it with 'with', so connections always close:

    with MoomooClient(settings) as client:
        print(client.snapshot(["US.EOG"]))
    """

    def __init__(self, settings: Settings):
        if settings.trading.environment != "SIMULATE":  # SAFETY GUARD - checked before ANY connection is made
            raise MoomooError("Refusing to start: only SIMULATE (paper) trading is enabled.")
        self.settings = settings  # keep the settings for later
        self.trd_env = TrdEnv.SIMULATE  # every trading call below uses paper only
        self.market = getattr(TrdMarket, settings.trading.market)  # e.g. "US" -> TrdMarket.US
        self.quote_ctx: OpenQuoteContext | None = None  # market data connection (opened in connect())
        self.trade_ctx: OpenSecTradeContext | None = None  # trading connection (opened in connect())
        self.acc_id: int | None = None  # paper account ID (found in connect())
        self.firm_name: str | None = None  # which broker entity the account is under

    # ---------- connection lifecycle ----------
    def __enter__(self) -> MoomooClient:
        self.connect()  # open connections when the 'with' block starts
        return self  # 'as client' receives this object

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()  # always close, even if an error happened inside 'with'

    def connect(self) -> None:
        """Opens the quote connection, checks OpenD login, and finds the paper account."""
        host, port = self.settings.opend.host, self.settings.opend.port  # where OpenD is
        log.info("Connecting to OpenD at %s:%s", host, port)  # tell the user what we're doing
        self.quote_ctx = OpenQuoteContext(host=host, port=port)  # open the market data connection
        state = self.global_state()  # ask OpenD for its status
        if not (state.get("qot_logined") and state.get("trd_logined")):  # both logins must be OK
            raise MoomooError("OpenD is running but not logged in. Log in inside the OpenD window.")
        log.info("OpenD %s is up and logged in", state.get("server_ver"))  # success message
        self._find_paper_account()  # open trading + pick the paper account

    def close(self) -> None:
        """Closes every open connection."""
        for ctx in (self.quote_ctx, self.trade_ctx):  # loop over both connections
            if ctx is not None:  # only close ones that were opened
                ctx.close()  # release the connection inside OpenD
        self.quote_ctx = self.trade_ctx = None  # mark both as closed
        log.info("Connections closed")  # confirm in the log

    def _find_paper_account(self) -> None:
        """Opens a trade connection under the right entity and stores the first paper account ID."""
        configured = self.settings.trading.security_firm  # entity from settings (or None)
        names = [configured] if configured else FIRM_ORDER  # try only that one, or all of them
        for name in names:  # loop over candidate entities
            firm = getattr(SecurityFirm, name, None)  # look up the entity in the SDK
            if firm is None:  # unknown name in this SDK version
                continue  # skip it
            ctx = OpenSecTradeContext(  # open a trade connection for this entity
                filter_trdmarket=self.market,  # only accounts for our market
                host=self.settings.opend.host,
                port=self.settings.opend.port,
                security_firm=firm,
            )
            ret, accs = ctx.get_acc_list()  # list all accounts under this entity
            if ret == RET_OK and not accs.empty:  # request worked and returned something
                paper = accs[accs["trd_env"] == TrdEnv.SIMULATE]  # keep only paper accounts
                wanted = self.settings.trading.acc_id  # the account pinned in settings.yaml (or None)
                if wanted is not None:  # if the user pinned a specific account...
                    paper = paper[paper["acc_id"].astype(int) == int(wanted)]  # ...keep only that one
                if not paper.empty:  # found at least one
                    self.trade_ctx = ctx  # keep this connection open
                    self.acc_id = int(paper.iloc[0]["acc_id"])  # remember the paper account ID
                    self.firm_name = name  # remember which entity worked
                    log.info("Using paper account %s (entity %s)", self.acc_id, name)
                    return  # done
            ctx.close()  # nothing useful here; close and try next
        if self.settings.trading.acc_id is not None:  # a pinned account was asked for but not found
            raise MoomooError(
                f"Paper account {self.settings.trading.acc_id} not found. "
                "Run scripts/00_list_paper_accounts.py to see the valid IDs."
            )
        raise MoomooError(  # no paper account anywhere
            "No paper account found. Open the moomoo app > Paper Trading once to activate it, "
            "or set trading.security_firm: null in settings.yaml to auto-detect."
        )

    # ---------- discovery ----------
    def list_paper_accounts(self) -> pd.DataFrame:
        """Every paper account under every entity, with its cash and number of positions.
        Used to find which account holds your real paper positions."""
        rows = []  # one dictionary per paper account will be collected here
        for name in FIRM_ORDER:  # check every broker entity
            firm = getattr(SecurityFirm, name, None)  # look up the entity in the SDK
            if firm is None:  # this SDK version doesn't have it
                continue  # skip it
            ctx = OpenSecTradeContext(  # temporary trade connection for this entity
                filter_trdmarket=self.market,
                host=self.settings.opend.host,
                port=self.settings.opend.port,
                security_firm=firm,
            )
            try:  # make sure the temporary connection is always closed
                ret, accs = ctx.get_acc_list()  # all accounts under this entity
                if ret != RET_OK or accs.empty:  # nothing here
                    continue  # try the next entity (the finally block still closes ctx)
                for _, acc in accs[accs["trd_env"] == TrdEnv.SIMULATE].iterrows():  # loop over paper accounts
                    acc_id = int(acc["acc_id"])  # this account's ID
                    ret_i, info = ctx.accinfo_query(trd_env=TrdEnv.SIMULATE, acc_id=acc_id, currency=Currency.USD)
                    ret_p, pos = ctx.position_list_query(trd_env=TrdEnv.SIMULATE, acc_id=acc_id)
                    rows.append(
                        {  # collect the facts about this account
                            "entity": name,  # which moomoo entity it's under
                            "acc_id": acc_id,  # the ID to put in settings.yaml
                            "type": acc.get("sim_acc_type", "?"),  # STOCK / OPTION / FUTURES paper account
                            "markets": acc.get("trdmarket_auth", "?"),  # which markets it can trade
                            "total_assets_usd": info.iloc[0].get("total_assets") if ret_i == RET_OK else "error",
                            "positions": len(pos) if ret_p == RET_OK else "error",  # how many open positions
                            "tickers": ", ".join(pos["code"].tolist()) if ret_p == RET_OK and not pos.empty else "",
                        }
                    )
            finally:
                ctx.close()  # always release the temporary connection
        return pd.DataFrame(rows)  # one row per paper account

    # ---------- market data ----------
    def global_state(self) -> dict:
        """OpenD status: version and whether quote/trade logins are OK."""
        return _check(*self.quote_ctx.get_global_state(), "get_global_state")  # * unpacks (ret, data)

    def snapshot(self, codes: list[str]) -> pd.DataFrame:
        """Latest price, volume etc. for a list of tickers."""
        return _check(*self.quote_ctx.get_market_snapshot(codes), "get_market_snapshot")

    # ---------- account (paper only) ----------
    def account_info(self) -> pd.Series:
        """Cash, total assets and buying power of the paper account, in USD."""
        data = _check(
            *self.trade_ctx.accinfo_query(trd_env=self.trd_env, acc_id=self.acc_id, currency=Currency.USD),
            "accinfo_query",
        )
        return data.iloc[0]  # result is a 1-row table; return that row

    def positions(self) -> pd.DataFrame:
        """All open positions in the paper account."""
        return _check(
            *self.trade_ctx.position_list_query(trd_env=self.trd_env, acc_id=self.acc_id),
            "position_list_query",
        )
