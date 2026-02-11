"""돌파 감지 엔진.

3분봉 캔들이 기준선을 돌파했는지 판정한다.
"""

from dataclasses import dataclass
from enum import Enum

from core.candle import Candle, average_volume
from core.reference_line import ReferenceLine


class BreakoutType(Enum):
    """돌파 유형."""

    NONE = "none"           # 돌파 아님
    FAKE = "fake"           # 가짜 돌파 (꼬리만 넘김)
    WEAK = "weak"           # 약한 돌파 (눌림 대기 필요)
    STRONG = "strong"       # 강한 돌파 (즉시 진입 가능)


@dataclass
class BreakoutResult:
    """돌파 판정 결과."""

    breakout_type: BreakoutType
    candle: Candle
    reference_line: ReferenceLine
    volume_ratio: float       # 평균 대비 거래량 배율
    body_wick_ratio: float    # 몸통 대비 위꼬리 비율
    reasons: list[str]        # 판정 근거


class BreakoutDetector:
    """돌파 감지기."""

    def __init__(
        self,
        volume_multiplier: float = 1.5,
        volume_lookback: int = 5,
        body_to_wick_ratio: float = 1.5,
        strong_volume_multiplier: float = 2.5,
    ):
        self.volume_multiplier = volume_multiplier
        self.volume_lookback = volume_lookback
        self.body_to_wick_ratio = body_to_wick_ratio
        self.strong_volume_multiplier = strong_volume_multiplier

    def detect(
        self,
        candles: list[Candle],
        ref_line: ReferenceLine,
    ) -> BreakoutResult:
        """최신 캔들의 돌파 여부 판정.

        판정 순서:
        1. 종가가 기준선 위인가?
        2. 거래량이 평균 대비 증가했는가?
        3. 몸통이 위꼬리보다 큰가?
        4. 강한 돌파인가? (거래량 급증 + 몸통 큼)
        """
        if len(candles) < 2:
            return self._no_breakout(candles[-1] if candles else None, ref_line)

        latest = candles[-1]
        prev_candles = candles[:-1]
        avg_vol = average_volume(prev_candles, self.volume_lookback)
        reasons: list[str] = []

        # 거래량 비율
        vol_ratio = latest.volume / avg_vol if avg_vol > 0 else 0.0

        # 몸통 vs 위꼬리 비율
        bw_ratio = (
            latest.body_size / latest.upper_wick
            if latest.upper_wick > 0
            else float("inf")
        )

        level = ref_line.price

        # ── 1단계: 종가가 기준선 위인가? ──
        close_above = latest.close > level
        if not close_above:
            # 꼬리만 넘긴 경우 → 가짜 돌파
            if latest.high > level:
                reasons.append(f"꼬리만 기준선({level:,.0f}) 위로 넘김, 종가는 아래")
                return BreakoutResult(
                    breakout_type=BreakoutType.FAKE,
                    candle=latest,
                    reference_line=ref_line,
                    volume_ratio=vol_ratio,
                    body_wick_ratio=bw_ratio,
                    reasons=reasons,
                )
            reasons.append("기준선 미도달")
            return BreakoutResult(
                breakout_type=BreakoutType.NONE,
                candle=latest,
                reference_line=ref_line,
                volume_ratio=vol_ratio,
                body_wick_ratio=bw_ratio,
                reasons=reasons,
            )

        reasons.append(f"종가({latest.close:,.0f}) > 기준선({level:,.0f})")

        # ── 2단계: 몸통이 기준선을 관통하는가? ──
        body_low = min(latest.open, latest.close)
        body_pierces = body_low < level < latest.close
        if body_pierces:
            reasons.append("몸통이 기준선을 관통")

        # ── 3단계: 거래량 확인 ──
        vol_ok = vol_ratio >= self.volume_multiplier
        if vol_ok:
            reasons.append(f"거래량 {vol_ratio:.1f}배 증가 (기준: {self.volume_multiplier}배)")
        else:
            reasons.append(f"거래량 부족 ({vol_ratio:.1f}배)")

        # ── 4단계: 몸통 vs 위꼬리 ──
        wick_ok = bw_ratio >= self.body_to_wick_ratio
        if wick_ok:
            reasons.append(f"몸통/위꼬리 비율 {bw_ratio:.1f} (양호)")
        else:
            reasons.append(f"위꼬리 비중 높음 (비율: {bw_ratio:.1f})")

        # ── 판정 ──
        if vol_ok and wick_ok and vol_ratio >= self.strong_volume_multiplier:
            return BreakoutResult(
                breakout_type=BreakoutType.STRONG,
                candle=latest,
                reference_line=ref_line,
                volume_ratio=vol_ratio,
                body_wick_ratio=bw_ratio,
                reasons=reasons,
            )

        if close_above and vol_ok:
            return BreakoutResult(
                breakout_type=BreakoutType.WEAK,
                candle=latest,
                reference_line=ref_line,
                volume_ratio=vol_ratio,
                body_wick_ratio=bw_ratio,
                reasons=reasons,
            )

        # 종가는 위지만 거래량 부족
        reasons.append("돌파 조건 미충족 (거래량 또는 캔들 형태 부족)")
        return BreakoutResult(
            breakout_type=BreakoutType.FAKE,
            candle=latest,
            reference_line=ref_line,
            volume_ratio=vol_ratio,
            body_wick_ratio=bw_ratio,
            reasons=reasons,
        )

    def _no_breakout(
        self, candle: Candle | None, ref_line: ReferenceLine
    ) -> BreakoutResult:
        """데이터 부족 시 기본 결과."""
        return BreakoutResult(
            breakout_type=BreakoutType.NONE,
            candle=candle,
            reference_line=ref_line,
            volume_ratio=0.0,
            body_wick_ratio=0.0,
            reasons=["데이터 부족"],
        )
