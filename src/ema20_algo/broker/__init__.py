"""Broker layer: everything that talks to moomoo lives here, so the strategy code never touches the SDK directly."""

from ema20_algo.broker.moomoo_client import MoomooClient, MoomooError  # re-export so others can import from ema20_algo.broker

__all__ = ["MoomooClient", "MoomooError"]  # the public names of this package
