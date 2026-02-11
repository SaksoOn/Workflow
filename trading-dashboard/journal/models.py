"""매매일지 데이터 모델."""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class JournalEntry:
    """단일 매매 기록."""

    id: int | None = None
    timestamp: datetime = field(default_factory=datetime.now)
    stock_code: str = ""
    stock_name: str = ""
    reference_line: float = 0.0
    reference_type: str = ""         # "당일 고가" / "당일 저가"
    breakout_met: bool = False       # 돌파 조건 충족 여부
    volume_ok: bool = False          # 거래량 조건 충족
    close_above: bool = False        # 종가 기준선 위
    decision: str = ""               # "진입" / "패스" / "손절"
    result: str = ""                 # "1R 도달" / "손절" / "보합"
    followed_rules: bool = True      # 원칙 지킴 여부
    notes: str = ""                  # 메모
