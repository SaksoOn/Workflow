"""시그널 판정 및 매매 시간 관리.

3분봉 돌파 결과를 바탕으로 최종 행동 시그널을 생성한다.
"""

from dataclasses import dataclass
from datetime import datetime, time
from enum import Enum

import yaml

from core.breakout_detector import BreakoutResult, BreakoutType


class SignalAction(Enum):
    """행동 시그널."""

    WAIT = "wait"               # 대기 (조건 미충족)
    BLOCKED = "blocked"         # 매매 금지 시간
    PASS = "pass"               # 가짜 돌파 - 아무것도 안 함
    PULLBACK_WAIT = "pullback"  # 눌림 대기 (1분봉 확인 필요)
    ENTRY = "entry"             # 즉시 진입 가능
    STOP_LOSS = "stop_loss"     # 손절 시그널


SIGNAL_DISPLAY = {
    SignalAction.WAIT: {"label": "대기", "color": "gray", "icon": "⏸️"},
    SignalAction.BLOCKED: {"label": "매매금지 시간", "color": "black", "icon": "🚫"},
    SignalAction.PASS: {"label": "패스 (가짜돌파)", "color": "orange", "icon": "⚠️"},
    SignalAction.PULLBACK_WAIT: {"label": "눌림 대기", "color": "yellow", "icon": "🟡"},
    SignalAction.ENTRY: {"label": "진입 가능", "color": "green", "icon": "🟢"},
    SignalAction.STOP_LOSS: {"label": "손절", "color": "red", "icon": "🔴"},
}


@dataclass
class Signal:
    """최종 시그널."""

    action: SignalAction
    breakout_result: BreakoutResult | None
    message: str
    timestamp: datetime


class SignalEngine:
    """시그널 판정 엔진."""

    def __init__(self, config_path: str = "config.yaml"):
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)

        self.blocked_times: list[dict] = cfg["trading"]["blocked_times"]

    def is_blocked_time(self, now: datetime | None = None) -> tuple[bool, str]:
        """현재 시간이 매매 금지 시간대인지 확인."""
        if now is None:
            now = datetime.now()

        current_time = now.time()

        for block in self.blocked_times:
            start = time.fromisoformat(block["start"])
            end = time.fromisoformat(block["end"])
            if start <= current_time <= end:
                return True, block["reason"]

        return False, ""

    def evaluate(
        self,
        breakout_result: BreakoutResult | None,
        now: datetime | None = None,
    ) -> Signal:
        """돌파 결과를 기반으로 최종 시그널 생성."""
        if now is None:
            now = datetime.now()

        # ── 매매 금지 시간 체크 ──
        blocked, reason = self.is_blocked_time(now)
        if blocked:
            return Signal(
                action=SignalAction.BLOCKED,
                breakout_result=breakout_result,
                message=f"매매 금지 시간: {reason}",
                timestamp=now,
            )

        # ── 돌파 결과 없음 ──
        if breakout_result is None:
            return Signal(
                action=SignalAction.WAIT,
                breakout_result=None,
                message="분석 대기 중",
                timestamp=now,
            )

        bt = breakout_result.breakout_type
        reasons_str = " / ".join(breakout_result.reasons)

        # ── 돌파 유형별 시그널 ──
        if bt == BreakoutType.NONE:
            return Signal(
                action=SignalAction.WAIT,
                breakout_result=breakout_result,
                message=f"돌파 없음 - {reasons_str}",
                timestamp=now,
            )

        if bt == BreakoutType.FAKE:
            return Signal(
                action=SignalAction.PASS,
                breakout_result=breakout_result,
                message=f"가짜 돌파 - {reasons_str}",
                timestamp=now,
            )

        if bt == BreakoutType.WEAK:
            return Signal(
                action=SignalAction.PULLBACK_WAIT,
                breakout_result=breakout_result,
                message=f"약한 돌파 → 1분봉 눌림 대기 - {reasons_str}",
                timestamp=now,
            )

        if bt == BreakoutType.STRONG:
            return Signal(
                action=SignalAction.ENTRY,
                breakout_result=breakout_result,
                message=f"강한 돌파 → 1분봉 즉시 진입 - {reasons_str}",
                timestamp=now,
            )

        return Signal(
            action=SignalAction.WAIT,
            breakout_result=breakout_result,
            message="판정 불가",
            timestamp=now,
        )

    def check_stop_loss(
        self,
        current_price: float,
        reference_price: float,
        pullback_low: float | None = None,
    ) -> Signal | None:
        """손절 조건 체크.

        - 기준선 이탈 = 즉시 손절
        - 눌림 저점 이탈 = 즉시 손절
        """
        now = datetime.now()

        if current_price < reference_price:
            return Signal(
                action=SignalAction.STOP_LOSS,
                breakout_result=None,
                message=f"기준선({reference_price:,.0f}) 이탈 → 즉시 손절",
                timestamp=now,
            )

        if pullback_low and current_price < pullback_low:
            return Signal(
                action=SignalAction.STOP_LOSS,
                breakout_result=None,
                message=f"눌림 저점({pullback_low:,.0f}) 이탈 → 즉시 손절",
                timestamp=now,
            )

        return None
