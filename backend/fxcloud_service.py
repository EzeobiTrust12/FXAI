"""VPS service skeleton for Fxcloud's demo-first trading loop."""
from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
LOGGER = logging.getLogger("fxcloud")


@dataclass(frozen=True)
class Settings:
    mode: str = os.getenv("FXCLOUD_MODE", "paper").lower()
    symbol: str = os.getenv("FXCLOUD_SYMBOL", "EUR_USD")
    poll_seconds: int = int(os.getenv("FXCLOUD_POLL_SECONDS", "5"))
    oanda_env: str = os.getenv("OANDA_ENV", "practice").lower()
    oanda_account_id: str = os.getenv("OANDA_ACCOUNT_ID", "")
    oanda_token: str = os.getenv("OANDA_TOKEN", "")

    @property
    def oanda_url(self) -> str:
        host = "api-fxpractice.oanda.com" if self.oanda_env == "practice" else "api-fxtrade.oanda.com"
        return f"https://{host}/v3"


class OandaMarketData:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def price(self) -> dict[str, object]:
        if not self.settings.oanda_token or not self.settings.oanda_account_id:
            return {"source": "paper", "symbol": self.settings.symbol, "bid": None, "ask": None}

        endpoint = f"{self.settings.oanda_url}/accounts/{self.settings.oanda_account_id}/pricing?instruments={self.settings.symbol}"
        request = Request(endpoint, headers={"Authorization": f"Bearer {self.settings.oanda_token}"})
        try:
            with urlopen(request, timeout=10) as response:
                payload = json.loads(response.read().decode("utf-8"))
            quote = payload["prices"][0]
            return {
                "source": "oanda",
                "symbol": quote["instrument"],
                "bid": float(quote["bids"][0]["price"]),
                "ask": float(quote["asks"][0]["price"]),
                "time": quote.get("time"),
            }
        except (HTTPError, URLError, KeyError, IndexError, ValueError) as error:
            LOGGER.warning("Price request failed: %s", error)
            return {"source": "error", "symbol": self.settings.symbol, "bid": None, "ask": None}


class PaperExecution:
    def submit(self, side: str, symbol: str, units: int, price: float) -> dict[str, object]:
        order = {
            "id": f"paper-{int(time.time())}",
            "mode": "paper",
            "side": side,
            "symbol": symbol,
            "units": units,
            "price": price,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        LOGGER.info("PAPER ORDER %s", order)
        return order


class FxcloudBot:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.market_data = OandaMarketData(settings)
        self.execution = PaperExecution()

    def evaluate(self, quote: dict[str, object]) -> str:
        # Placeholder for a trained model. It deliberately produces no live order.
        if quote["bid"] is None:
            return "WAIT_FOR_DATA"
        return "WAIT"

    def run_once(self) -> None:
        quote = self.market_data.price()
        decision = self.evaluate(quote)
        LOGGER.info("symbol=%s decision=%s quote=%s", self.settings.symbol, decision, quote)

    def run_forever(self) -> None:
        LOGGER.info("Fxcloud started in %s mode for %s", self.settings.mode, self.settings.symbol)
        while True:
            self.run_once()
            time.sleep(max(1, self.settings.poll_seconds))


if __name__ == "__main__":
    settings = Settings()
    if settings.mode != "paper":
        raise SystemExit("Live execution is not enabled in this starter service. Keep FXCLOUD_MODE=paper while testing.")
    FxcloudBot(settings).run_forever()
