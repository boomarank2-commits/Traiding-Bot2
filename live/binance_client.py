import json
import urllib.parse
import urllib.request


class BinanceClient:
    def __init__(self, api_key: str = "", api_secret: str = "") -> None:
        self.api_key = api_key
        self.api_secret = api_secret

    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_secret)

    def read_price(self, symbol: str) -> float:
        params = urllib.parse.urlencode({"symbol": symbol})
        url = f"https://api.binance.com/api/v3/ticker/price?{params}"
        with urllib.request.urlopen(url, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return float(payload["price"])
