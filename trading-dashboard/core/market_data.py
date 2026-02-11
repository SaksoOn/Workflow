"""한국투자증권 API 연동 - 분봉 시세 조회."""

from datetime import datetime, timedelta

import pandas as pd
import requests
import yaml


class KISClient:
    """한국투자증권 REST API 클라이언트."""

    def __init__(self, config_path: str = "config.yaml"):
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)

        api_cfg = cfg["kis_api"]
        self.app_key = api_cfg["app_key"]
        self.app_secret = api_cfg["app_secret"]
        self.account_no = api_cfg["account_no"]
        self.env = api_cfg["environment"]

        if self.env == "prod":
            self.base_url = api_cfg["base_url_prod"]
        else:
            self.base_url = api_cfg["base_url_virtual"]

        self._access_token: str | None = None
        self._token_expires: datetime | None = None

    # ── 인증 ──────────────────────────────────────────────

    def _get_token(self) -> str:
        """OAuth 토큰 발급. 캐시된 토큰이 유효하면 재사용."""
        now = datetime.now()
        if self._access_token and self._token_expires and now < self._token_expires:
            return self._access_token

        url = f"{self.base_url}/oauth2/tokenP"
        body = {
            "grant_type": "client_credentials",
            "appkey": self.app_key,
            "appsecret": self.app_secret,
        }
        resp = requests.post(url, json=body, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        self._access_token = data["access_token"]
        # 토큰 유효시간보다 1분 일찍 갱신
        expires_in = int(data.get("expires_in", 86400))
        self._token_expires = now + timedelta(seconds=expires_in - 60)
        return self._access_token

    def _headers(self, tr_id: str) -> dict:
        """API 호출 공통 헤더."""
        return {
            "content-type": "application/json; charset=utf-8",
            "authorization": f"Bearer {self._get_token()}",
            "appkey": self.app_key,
            "appsecret": self.app_secret,
            "tr_id": tr_id,
        }

    # ── 분봉 조회 ─────────────────────────────────────────

    def fetch_minute_candles(
        self,
        stock_code: str,
        interval: int = 3,
        count: int = 60,
    ) -> pd.DataFrame:
        """분봉 데이터 조회.

        Args:
            stock_code: 종목코드 (예: "005930")
            interval: 분봉 간격 (1, 3, 5, 10, 15, 30, 60)
            count: 조회할 캔들 수

        Returns:
            columns: [timestamp, open, high, low, close, volume]
        """
        # 국내주식 분봉 조회 API
        url = f"{self.base_url}/uapi/domestic-stock/v1/quotations/inquire-time-itemchartprice"
        tr_id = "FHKST03010200"

        now = datetime.now()
        time_str = now.strftime("%H%M%S")

        params = {
            "FID_ETC_CLS_CODE": "",
            "FID_COND_MRKT_DIV_CODE": "J",
            "FID_INPUT_ISCD": stock_code,
            "FID_INPUT_HOUR_1": time_str,
            "FID_PW_DATA_INCU_YN": "N",
        }

        resp = requests.get(
            url,
            headers=self._headers(tr_id),
            params=params,
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()

        rows = []
        for item in data.get("output2", [])[:count]:
            dt_str = item.get("stck_bsop_date", "") + item.get("stck_cntg_hour", "")
            try:
                ts = datetime.strptime(dt_str, "%Y%m%d%H%M%S")
            except ValueError:
                continue

            rows.append(
                {
                    "timestamp": ts,
                    "open": float(item.get("stck_oprc", 0)),
                    "high": float(item.get("stck_hgpr", 0)),
                    "low": float(item.get("stck_lwpr", 0)),
                    "close": float(item.get("stck_prpr", 0)),
                    "volume": int(item.get("cntg_vol", 0)),
                }
            )

        df = pd.DataFrame(rows)
        if not df.empty:
            df = df.sort_values("timestamp").reset_index(drop=True)
        return df

    # ── 현재가 조회 ───────────────────────────────────────

    def fetch_current_price(self, stock_code: str) -> dict:
        """현재가 및 당일 고가/저가 조회."""
        url = f"{self.base_url}/uapi/domestic-stock/v1/quotations/inquire-price"
        tr_id = "FHKST01010100"

        params = {
            "FID_COND_MRKT_DIV_CODE": "J",
            "FID_INPUT_ISCD": stock_code,
        }

        resp = requests.get(
            url,
            headers=self._headers(tr_id),
            params=params,
            timeout=10,
        )
        resp.raise_for_status()
        output = resp.json().get("output", {})

        return {
            "current_price": float(output.get("stck_prpr", 0)),
            "day_high": float(output.get("stck_hgpr", 0)),
            "day_low": float(output.get("stck_lwpr", 0)),
            "day_open": float(output.get("stck_oprc", 0)),
            "volume": int(output.get("acml_vol", 0)),
            "change_rate": float(output.get("prdy_ctrt", 0)),
        }


# ── 데모용 샘플 데이터 생성 ────────────────────────────────

def generate_sample_candles(
    interval_minutes: int = 3,
    count: int = 60,
    base_price: float = 70000.0,
) -> pd.DataFrame:
    """API 없이 테스트할 수 있는 샘플 캔들 데이터 생성."""
    import random

    random.seed(42)
    now = datetime.now().replace(second=0, microsecond=0)
    rows = []
    price = base_price

    for i in range(count):
        ts = now - timedelta(minutes=interval_minutes * (count - i))
        change = random.uniform(-0.02, 0.025) * price
        o = price
        c = price + change
        h = max(o, c) + random.uniform(0, abs(change) * 0.5)
        l = min(o, c) - random.uniform(0, abs(change) * 0.5)
        vol = random.randint(5000, 50000)

        # 가끔 거래량 급증 (돌파 시뮬레이션)
        if i > 0 and i % 15 == 0:
            vol *= 4
            c = o + abs(change) * 2

        rows.append(
            {
                "timestamp": ts,
                "open": round(o, 0),
                "high": round(h, 0),
                "low": round(l, 0),
                "close": round(c, 0),
                "volume": vol,
            }
        )
        price = c

    return pd.DataFrame(rows)
