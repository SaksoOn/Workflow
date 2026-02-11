"""5초 체크리스트 UI 컴포넌트.

차트를 열면 아래 순서대로만 확인한다:
1. 오늘 움직이는 종목인가?
2. 기준선이 보이는가?
3. 지금은 매매 가능 시간인가?
"""

import streamlit as st

from core.candle import Candle, average_volume
from core.reference_line import ReferenceLine
from core.signal import SignalEngine


def render_checklist(
    candles: list[Candle],
    ref_line: ReferenceLine | None,
    signal_engine: SignalEngine,
) -> dict[str, bool]:
    """5초 체크리스트를 렌더링하고 각 항목 결과를 반환."""
    results = {}

    st.markdown("### 5초 체크리스트")
    cols = st.columns(3)

    # ── 1. 움직이는 종목인가? ──
    with cols[0]:
        is_active = _check_active_stock(candles)
        results["active"] = is_active
        if is_active:
            st.markdown("**1. 움직이는 종목?**")
            st.markdown(":white_check_mark: 캔들 크고, 거래량 증가")
        else:
            st.markdown("**1. 움직이는 종목?**")
            st.markdown(":x: 움직임 부족 → 다음 종목")

    # ── 2. 기준선이 보이는가? ──
    with cols[1]:
        has_ref = ref_line is not None and ref_line.touch_count >= 2
        results["reference"] = has_ref
        if has_ref:
            st.markdown("**2. 기준선 보이는가?**")
            st.markdown(
                f":white_check_mark: {ref_line.description} "
                f"(터치 {ref_line.touch_count}회)"
            )
        else:
            st.markdown("**2. 기준선 보이는가?**")
            st.markdown(":x: 기준선 애매함 → 패스")

    # ── 3. 매매 가능 시간인가? ──
    with cols[2]:
        blocked, reason = signal_engine.is_blocked_time()
        is_tradable = not blocked
        results["time_ok"] = is_tradable
        if is_tradable:
            st.markdown("**3. 매매 가능 시간?**")
            st.markdown(":white_check_mark: 매매 가능")
        else:
            st.markdown("**3. 매매 가능 시간?**")
            st.markdown(f":x: {reason}")

    # ── 종합 판정 ──
    all_pass = all(results.values())
    if all_pass:
        st.success("체크리스트 통과 → 돌파 감시 중")
    else:
        st.warning("체크리스트 미통과 → 이 종목은 패스")

    return results


def _check_active_stock(candles: list[Candle], lookback: int = 10) -> bool:
    """종목이 오늘 활발하게 움직이는지 판정.

    기준:
    - 최근 캔들의 평균 몸통 크기가 전체 평균보다 큰가?
    - 최근 거래량이 이전 평균보다 높은가?
    """
    if len(candles) < lookback:
        return False

    recent = candles[-lookback:]
    older = candles[:-lookback] if len(candles) > lookback else candles

    recent_avg_body = sum(c.body_size for c in recent) / len(recent)
    older_avg_body = sum(c.body_size for c in older) / len(older) if older else 0

    recent_avg_vol = average_volume(recent, lookback)
    older_avg_vol = average_volume(older, len(older)) if older else 0

    body_active = recent_avg_body > older_avg_body * 1.2 if older_avg_body > 0 else True
    vol_active = recent_avg_vol > older_avg_vol * 1.3 if older_avg_vol > 0 else True

    return body_active or vol_active
