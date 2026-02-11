"""캔들 데이터 모델 및 분석 유틸리티."""

from dataclasses import dataclass
from datetime import datetime

import pandas as pd


@dataclass
class Candle:
    """단일 캔들 데이터."""

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int

    @property
    def body_size(self) -> float:
        """몸통 크기 (절대값)."""
        return abs(self.close - self.open)

    @property
    def upper_wick(self) -> float:
        """위꼬리 길이."""
        return self.high - max(self.open, self.close)

    @property
    def lower_wick(self) -> float:
        """아래꼬리 길이."""
        return min(self.open, self.close) - self.low

    @property
    def is_bullish(self) -> bool:
        """양봉 여부."""
        return self.close > self.open

    @property
    def total_range(self) -> float:
        """캔들 전체 범위 (고가 - 저가)."""
        return self.high - self.low

    @property
    def body_ratio(self) -> float:
        """전체 범위 대비 몸통 비율. 범위가 0이면 0 반환."""
        if self.total_range == 0:
            return 0.0
        return self.body_size / self.total_range


def candles_from_dataframe(df: pd.DataFrame) -> list[Candle]:
    """DataFrame을 Candle 리스트로 변환.

    DataFrame 컬럼: timestamp, open, high, low, close, volume
    """
    candles = []
    for _, row in df.iterrows():
        candles.append(
            Candle(
                timestamp=row["timestamp"],
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                volume=int(row["volume"]),
            )
        )
    return candles


def average_volume(candles: list[Candle], lookback: int = 5) -> float:
    """최근 N개 캔들의 평균 거래량."""
    if not candles:
        return 0.0
    recent = candles[-lookback:]
    return sum(c.volume for c in recent) / len(recent)
