"""3분봉 단타 체크 대시보드 - 메인 앱.

실행: streamlit run app.py
"""

import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st
import yaml

# 프로젝트 루트를 path에 추가
sys.path.insert(0, str(Path(__file__).parent))

from core.breakout_detector import BreakoutDetector
from core.candle import Candle, candles_from_dataframe
from core.market_data import KISClient, generate_sample_candles
from core.reference_line import find_reference_lines, select_primary_line
from core.signal import SignalEngine
from journal.models import JournalEntry
from journal.recorder import get_stats, load_entries, save_entry
from ui.chart_view import render_candlestick_chart
from ui.checklist import render_checklist
from ui.signal_panel import render_signal_panel

# ── 페이지 설정 ──────────────────────────────────────────
st.set_page_config(
    page_title="3분봉 단타 대시보드",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ── 설정 로드 ────────────────────────────────────────────
@st.cache_resource
def load_config():
    config_path = Path(__file__).parent / "config.yaml"
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


config = load_config()


# ── 사이드바: 종목 선택 + 모드 ────────────────────────────
st.sidebar.title("3분봉 단타 대시보드")
st.sidebar.markdown("---")

# 데이터 소스 선택
data_mode = st.sidebar.radio(
    "데이터 소스",
    ["샘플 데이터 (데모)", "한국투자증권 API"],
    index=0,
)

# 종목 선택
watchlist = config["watchlist"]
stock_options = {f"{s['name']} ({s['code']})": s for s in watchlist}
selected_label = st.sidebar.selectbox("감시 종목", list(stock_options.keys()))
selected_stock = stock_options[selected_label]

# 페이지 네비게이션
page = st.sidebar.radio(
    "화면",
    ["실시간 감시", "매매일지", "통계"],
    index=0,
)

st.sidebar.markdown("---")
st.sidebar.markdown(
    """
    **사용법**
    1. 종목 선택
    2. 체크리스트 확인
    3. 시그널 대기
    4. 결과 기록
    """
)


# ── 데이터 로드 ──────────────────────────────────────────
def load_candle_data(stock_code: str, interval: int) -> pd.DataFrame:
    """선택된 소스에서 캔들 데이터를 로드."""
    if data_mode == "샘플 데이터 (데모)":
        return generate_sample_candles(
            interval_minutes=interval,
            count=60,
            base_price=70000.0,
        )
    else:
        try:
            config_path = str(Path(__file__).parent / "config.yaml")
            client = KISClient(config_path=config_path)
            return client.fetch_minute_candles(stock_code, interval=interval)
        except Exception as e:
            st.error(f"API 호출 실패: {e}")
            st.info("샘플 데이터로 전환합니다.")
            return generate_sample_candles(interval_minutes=interval)


# ══════════════════════════════════════════════════════════
# 페이지 1: 실시간 감시
# ══════════════════════════════════════════════════════════
if page == "실시간 감시":
    # 헤더
    now = datetime.now()
    col_h1, col_h2, col_h3 = st.columns([3, 1, 1])
    with col_h1:
        st.title(f"📊 {selected_stock['name']}")
    with col_h2:
        st.metric("현재 시간", now.strftime("%H:%M:%S"))
    with col_h3:
        if st.button("🔄 새로고침"):
            st.rerun()

    st.markdown("---")

    # ── 데이터 로드 ──
    df_3min = load_candle_data(selected_stock["code"], interval=3)
    df_1min = load_candle_data(selected_stock["code"], interval=1)

    if df_3min.empty:
        st.warning("캔들 데이터가 없습니다.")
        st.stop()

    candles_3min = candles_from_dataframe(df_3min)

    # ── 기준선 계산 ──
    day_high = df_3min["high"].max()
    day_low = df_3min["low"].min()

    ref_lines = find_reference_lines(candles_3min, day_high, day_low)
    current_price = candles_3min[-1].close if candles_3min else 0
    primary_line = select_primary_line(ref_lines, current_price)

    # ── 5초 체크리스트 ──
    config_path = str(Path(__file__).parent / "config.yaml")
    signal_engine = SignalEngine(config_path=config_path)
    checklist_results = render_checklist(candles_3min, primary_line, signal_engine)

    st.markdown("---")

    # ── 차트 영역 (3분봉 + 1분봉) ──
    col_chart1, col_chart2 = st.columns(2)

    with col_chart1:
        fig_3min = render_candlestick_chart(
            df_3min,
            title=f"3분봉 (판단용) - {selected_stock['name']}",
            reference_price=primary_line.price if primary_line else None,
            reference_label=primary_line.description if primary_line else "",
        )
        st.plotly_chart(fig_3min, use_container_width=True)

    with col_chart2:
        ref_price = primary_line.price if primary_line else None
        fig_1min = render_candlestick_chart(
            df_1min,
            title=f"1분봉 (실행용) - {selected_stock['name']}",
            reference_price=ref_price,
            reference_label="기준선",
        )
        st.plotly_chart(fig_1min, use_container_width=True)

    st.markdown("---")

    # ── 돌파 감지 + 시그널 ──
    breakout_cfg = config["trading"]["breakout"]
    detector = BreakoutDetector(
        volume_multiplier=breakout_cfg["volume_multiplier"],
        volume_lookback=breakout_cfg["volume_lookback"],
        body_to_wick_ratio=breakout_cfg["body_to_wick_ratio"],
        strong_volume_multiplier=breakout_cfg["strong_volume_multiplier"],
    )

    if primary_line:
        breakout_result = detector.detect(candles_3min, primary_line)
        signal = signal_engine.evaluate(breakout_result)
    else:
        signal = signal_engine.evaluate(None)

    st.subheader("시그널 판정")
    render_signal_panel(signal)

    st.markdown("---")

    # ── 기준선 정보 ──
    st.subheader("기준선 정보")
    ref_cols = st.columns(len(ref_lines)) if ref_lines else []
    for i, ref in enumerate(ref_lines):
        with ref_cols[i]:
            st.metric(
                ref.description,
                f"{ref.price:,.0f}",
                delta=f"터치 {ref.touch_count}회",
            )

    st.markdown("---")

    # ── 빠른 기록 영역 ──
    st.subheader("매매 기록 (빠른 입력)")
    with st.form("quick_journal", clear_on_submit=True):
        rec_cols = st.columns([1, 1, 1, 1, 2])
        with rec_cols[0]:
            decision = st.selectbox("내 판단", ["진입", "패스", "손절"])
        with rec_cols[1]:
            result = st.selectbox("결과", ["1R 도달", "손절", "보합", "미확인"])
        with rec_cols[2]:
            followed = st.checkbox("원칙 지킴", value=True)
        with rec_cols[3]:
            notes = st.text_input("메모")
        with rec_cols[4]:
            submitted = st.form_submit_button("기록 저장", use_container_width=True)

        if submitted:
            entry = JournalEntry(
                stock_code=selected_stock["code"],
                stock_name=selected_stock["name"],
                reference_line=primary_line.price if primary_line else 0,
                reference_type=primary_line.line_type if primary_line else "",
                breakout_met=signal.action.value
                in ("entry", "pullback")
                if signal
                else False,
                volume_ok=breakout_result.volume_ratio >= breakout_cfg["volume_multiplier"]
                if primary_line
                else False,
                close_above=candles_3min[-1].close > primary_line.price
                if primary_line and candles_3min
                else False,
                decision=decision,
                result=result,
                followed_rules=followed,
                notes=notes,
            )
            entry_id = save_entry(entry)
            st.success(f"기록 저장 완료 (ID: {entry_id})")


# ══════════════════════════════════════════════════════════
# 페이지 2: 매매일지
# ══════════════════════════════════════════════════════════
elif page == "매매일지":
    st.title("📝 매매일지")

    entries = load_entries()

    if not entries:
        st.info("아직 기록된 매매일지가 없습니다.")
    else:
        # 테이블로 표시
        rows = []
        for e in entries:
            rows.append(
                {
                    "시간": e.timestamp.strftime("%m/%d %H:%M"),
                    "종목": e.stock_name,
                    "기준선": f"{e.reference_line:,.0f}",
                    "돌파조건": "O" if e.breakout_met else "X",
                    "거래량": "O" if e.volume_ok else "X",
                    "종가위": "O" if e.close_above else "X",
                    "판단": e.decision,
                    "결과": e.result,
                    "원칙준수": "O" if e.followed_rules else "X",
                    "메모": e.notes,
                }
            )

        df_journal = pd.DataFrame(rows)
        st.dataframe(df_journal, use_container_width=True, hide_index=True)


# ══════════════════════════════════════════════════════════
# 페이지 3: 통계
# ══════════════════════════════════════════════════════════
elif page == "통계":
    st.title("📈 매매 통계")

    entries = load_entries()
    stats = get_stats(entries)

    if stats["total"] == 0:
        st.info("기록된 데이터가 없습니다. 먼저 매매일지를 기록해주세요.")
    else:
        # 핵심 지표
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("총 기록", f"{stats['total']}건")
        with col2:
            st.metric("진입 횟수", f"{stats['entries_count']}건")
        with col3:
            st.metric("승률", f"{stats['win_rate']:.1f}%")
        with col4:
            st.metric("원칙 준수율", f"{stats['rules_followed_rate']:.1f}%")

        st.markdown("---")

        # 승/패 비율
        col_s1, col_s2 = st.columns(2)
        with col_s1:
            st.subheader("진입 vs 패스")
            st.markdown(
                f"- 진입: **{stats['entries_count']}건**\n"
                f"- 패스: **{stats['pass_count']}건**"
            )
        with col_s2:
            st.subheader("승 vs 패")
            st.markdown(
                f"- 승 (1R 도달): **{stats['win_count']}건**\n"
                f"- 패 (손절): **{stats['loss_count']}건**"
            )

        st.markdown("---")
        st.markdown(
            "> 이 시스템의 목적은 '수익'이 아니라 "
            "**불필요한 행동을 없애는 것**이다."
        )
