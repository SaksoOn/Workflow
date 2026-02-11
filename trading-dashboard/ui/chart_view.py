"""캔들차트 렌더링 모듈 (Plotly 기반)."""

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def render_candlestick_chart(
    df: pd.DataFrame,
    title: str = "차트",
    reference_price: float | None = None,
    reference_label: str = "기준선",
    height: int = 400,
) -> go.Figure:
    """캔들차트 + 거래량 바 차트 생성.

    Args:
        df: columns=[timestamp, open, high, low, close, volume]
        title: 차트 제목
        reference_price: 기준선 가격 (수평선으로 표시)
        reference_label: 기준선 라벨
        height: 차트 높이(px)
    """
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        row_heights=[0.75, 0.25],
    )

    # ── 캔들차트 ──
    fig.add_trace(
        go.Candlestick(
            x=df["timestamp"],
            open=df["open"],
            high=df["high"],
            low=df["low"],
            close=df["close"],
            increasing_line_color="#ef5350",   # 양봉 빨강 (한국 주식)
            decreasing_line_color="#1976d2",   # 음봉 파랑
            increasing_fillcolor="#ef5350",
            decreasing_fillcolor="#1976d2",
            name="캔들",
        ),
        row=1,
        col=1,
    )

    # ── 기준선 ──
    if reference_price is not None:
        fig.add_hline(
            y=reference_price,
            line_dash="dash",
            line_color="#ff9800",
            line_width=2,
            annotation_text=f"{reference_label} ({reference_price:,.0f})",
            annotation_position="top left",
            annotation_font_color="#ff9800",
            row=1,
            col=1,
        )

    # ── 거래량 바 ──
    colors = [
        "#ef5350" if row["close"] >= row["open"] else "#1976d2"
        for _, row in df.iterrows()
    ]
    fig.add_trace(
        go.Bar(
            x=df["timestamp"],
            y=df["volume"],
            marker_color=colors,
            opacity=0.7,
            name="거래량",
        ),
        row=2,
        col=1,
    )

    # ── 레이아웃 ──
    fig.update_layout(
        title=dict(text=title, font=dict(size=16)),
        height=height,
        margin=dict(l=10, r=10, t=40, b=10),
        xaxis_rangeslider_visible=False,
        showlegend=False,
        plot_bgcolor="#fafafa",
        paper_bgcolor="#ffffff",
    )

    fig.update_yaxes(title_text="가격", row=1, col=1, gridcolor="#e0e0e0")
    fig.update_yaxes(title_text="거래량", row=2, col=1, gridcolor="#e0e0e0")
    fig.update_xaxes(gridcolor="#e0e0e0")

    return fig
