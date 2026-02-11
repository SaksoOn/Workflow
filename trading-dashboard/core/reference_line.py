"""기준선 계산 모듈.

기준선 = 당일 고가 또는 당일 저가
가격이 여러 번 닿았던 수평선을 자동 탐지한다.
"""

from dataclasses import dataclass

from core.candle import Candle


@dataclass
class ReferenceLine:
    """기준선 정보."""

    price: float
    line_type: str  # "high" | "low" | "resistance" | "support"
    touch_count: int  # 가격이 해당 레벨에 닿은 횟수
    description: str


def find_reference_lines(
    candles: list[Candle],
    day_high: float,
    day_low: float,
    tolerance_pct: float = 0.002,
) -> list[ReferenceLine]:
    """당일 고가/저가 기반 기준선 + 빈도 기반 레벨 탐지.

    Args:
        candles: 캔들 리스트
        day_high: 당일 고가
        day_low: 당일 저가
        tolerance_pct: 터치 판정 허용 오차 (0.2%)

    Returns:
        기준선 리스트 (터치 횟수 내림차순)
    """
    lines: list[ReferenceLine] = []

    # ── 1) 당일 고가 기준선 ──
    high_touches = _count_touches(candles, day_high, tolerance_pct)
    lines.append(
        ReferenceLine(
            price=day_high,
            line_type="high",
            touch_count=high_touches,
            description=f"당일 고가 {day_high:,.0f}",
        )
    )

    # ── 2) 당일 저가 기준선 ──
    low_touches = _count_touches(candles, day_low, tolerance_pct)
    lines.append(
        ReferenceLine(
            price=day_low,
            line_type="low",
            touch_count=low_touches,
            description=f"당일 저가 {day_low:,.0f}",
        )
    )

    # 터치 횟수 내림차순 정렬
    lines.sort(key=lambda x: x.touch_count, reverse=True)
    return lines


def select_primary_line(
    lines: list[ReferenceLine],
    current_price: float,
) -> ReferenceLine | None:
    """현재가 근처에서 가장 의미있는 기준선 1개 선택.

    현재가 위에 있으면 → 고가 기준선 (저항)
    현재가 아래에 있으면 → 저가 기준선 (지지)
    """
    if not lines:
        return None

    above_lines = [l for l in lines if l.price >= current_price]
    below_lines = [l for l in lines if l.price < current_price]

    # 현재가 바로 위의 저항선 우선
    if above_lines:
        return min(above_lines, key=lambda l: l.price - current_price)
    # 없으면 바로 아래 지지선
    if below_lines:
        return max(below_lines, key=lambda l: current_price - l.price)

    return lines[0]


def _count_touches(
    candles: list[Candle],
    level: float,
    tolerance_pct: float,
) -> int:
    """캔들이 특정 가격 레벨에 닿은 횟수."""
    tolerance = level * tolerance_pct
    count = 0
    for c in candles:
        # 캔들의 고가~저가 범위가 레벨 근처를 지나면 터치로 판정
        if c.low - tolerance <= level <= c.high + tolerance:
            count += 1
    return count
