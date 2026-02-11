"""시그널 상태 패널 UI 컴포넌트."""

import streamlit as st

from core.signal import Signal, SignalAction, SIGNAL_DISPLAY


def render_signal_panel(signal: Signal | None) -> None:
    """시그널 상태를 시각적으로 표시."""
    if signal is None:
        st.info("분석 대기 중...")
        return

    display = SIGNAL_DISPLAY[signal.action]

    # 시그널 상태 카드
    _render_signal_card(signal, display)

    # 상세 판정 근거
    if signal.breakout_result and signal.breakout_result.reasons:
        with st.expander("판정 근거 상세"):
            for reason in signal.breakout_result.reasons:
                st.markdown(f"- {reason}")

            col1, col2 = st.columns(2)
            with col1:
                st.metric(
                    "거래량 배율",
                    f"{signal.breakout_result.volume_ratio:.1f}x",
                )
            with col2:
                st.metric(
                    "몸통/꼬리 비율",
                    f"{signal.breakout_result.body_wick_ratio:.1f}",
                )


def _render_signal_card(signal: Signal, display: dict) -> None:
    """시그널 상태 카드 렌더링."""
    action = signal.action

    if action == SignalAction.ENTRY:
        st.success(f"{display['icon']} **{display['label']}** - {signal.message}")
    elif action == SignalAction.PULLBACK_WAIT:
        st.warning(f"{display['icon']} **{display['label']}** - {signal.message}")
    elif action == SignalAction.STOP_LOSS:
        st.error(f"{display['icon']} **{display['label']}** - {signal.message}")
    elif action == SignalAction.BLOCKED:
        st.error(f"{display['icon']} **{display['label']}** - {signal.message}")
    elif action == SignalAction.PASS:
        st.warning(f"{display['icon']} **{display['label']}** - {signal.message}")
    else:
        st.info(f"{display['icon']} **{display['label']}** - {signal.message}")
