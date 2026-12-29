from datetime import datetime, timezone
import hashlib
import hmac
import io
import json
import urllib.parse

import altair as alt
import pandas as pd
import qrcode
import streamlit as st

st.set_page_config(
    page_title="Cổng Thanh Toán & Đối Soát 3 Bên | Power BI Style",
    page_icon="📊",
    layout="wide",
)

GITHUB_REPO_RAW_BASE = (
    "https://raw.githubusercontent.com/thanhhienlp5-sketch/thithanhhiennguyendoan2/main"
)

STATUS_META = {
    "MATCHED": ("Khớp 3 bên", "#2E7D6B", "#E6F4F0"),
    "AMOUNT_MISMATCH": ("Lệch số tiền", "#C0564B", "#FCECE9"),
    "MISSING_IN_BANK": ("Thiếu ở Ngân hàng", "#C4843D", "#FDF3E6"),
    "MISSING_IN_MERCHANT": ("Thiếu ở Merchant", "#8A5A75", "#F6ECF2"),
}

st.markdown(
    """
    <style>
        .stApp {
            background: #F6F2EE;
            color: #2B1D1A;
        }
        .block-container {
            padding-top: 1.4rem;
            padding-bottom: 2rem;
            max-width: 1420px;
        }
        .pbi-header {
            background: linear-gradient(135deg, #2F1F1C 0%, #4A302B 65%, #7B4352 100%);
            color: #FFFDFB;
            border-radius: 16px;
            padding: 20px 26px;
            margin-bottom: 16px;
            box-shadow: 0 10px 26px rgba(47, 31, 28, 0.14);
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
        }
        .pbi-badge {
            display: inline-block;
            font-size: 11px;
            font-weight: 600;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            background: rgba(255, 255, 255, 0.14);
            color: #F7DCE2;
            padding: 4px 10px;
            border-radius: 999px;
            margin-bottom: 6px;
        }
        .pbi-title {
            font-size: 24px;
            font-weight: 700;
            margin: 0 0 4px 0;
            letter-spacing: -0.01em;
        }
        .pbi-sub {
            font-size: 13px;
            color: #E7D8D3;
            margin: 0;
        }
        .pbi-meta-box {
            background: rgba(255, 255, 255, 0.10);
            border: 1px solid rgba(255, 255, 255, 0.18);
            border-radius: 12px;
            padding: 10px 16px;
            text-align: right;
            font-size: 12px;
            color: #F5EAE6;
        }
        .kpi-card {
            background: #FFFFFF;
            border: 1px solid #E8DDD5;
            border-radius: 14px;
            padding: 16px 18px;
            box-shadow: 0 4px 14px rgba(43, 29, 26, 0.04);
            height: 100%;
        }
        .kpi-label {
            font-size: 11.5px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: #7A635C;
            margin-bottom: 6px;
        }
        .kpi-value {
            font-size: 26px;
            font-weight: 700;
            color: #261916;
            line-height: 1.15;
            margin-bottom: 8px;
        }
        .kpi-sub {
            font-size: 12px;
            font-weight: 500;
            margin-bottom: 8px;
        }
        .progress-track {
            width: 100%;
            height: 6px;
            background: #EFE7E1;
            border-radius: 999px;
            overflow: hidden;
        }
        .panel-box {
            background: #FFFFFF;
            border: 1px solid #E8DDD5;
            border-radius: 14px;
            padding: 16px 18px 8px 18px;
            box-shadow: 0 4px 14px rgba(43, 29, 26, 0.04);
            margin-bottom: 14px;
        }
        .panel-title {
            font-size: 14px;
            font-weight: 700;
            color: #2B1D1A;
            margin-bottom: 2px;
        }
        .panel-caption {
            font-size: 12px;
            color: #856E67;
            margin-bottom: 10px;
        }
        div.stButton > button[kind="primary"] {
            background: #8C4A5A;
            border: none;
            color: #FFFDFB;
            border-radius: 10px;
            font-weight: 600;
        }
        div.stButton > button[kind="primary"]:hover {
            background: #733948;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="pbi-header">
        <div>
            <div class="pbi-badge">HMAC-SHA256 · 3-WAY RECONCILIATION · VIETQR</div>
            <div class="pbi-title">HỆ THỐNG ĐỐI SOÁT GIAO DỊCH TỰ ĐỘNG 3 BÊN</div>
            <div class="pbi-sub">Nguyễn Thị Thanh Hiền · Đồ án 2 · Khoa Toán - Tin · Đại học Bách Khoa Hà Nội</div>
        </div>
        <div class="pbi-meta-box">
            <div><strong>Chu kỳ đối soát:</strong> T+0 Batch</div>
            <div><strong>Cơ chế khóa:</strong> Full Outer Join (order_id)</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


def fmt_vnd(val) -> str:
    if pd.isna(val):
        return "—"
    return f"{int(round(float(val))):,} ₫".replace(",", ".")


def sample_logs():
    rows = [
        ("ORD-101", "08:15", "VietQR", "H'AMORISE Store", 450000, 450000, 450000),
        ("ORD-102", "08:42", "Thẻ Napas", "Coffee House HN", 185000, 185000, 185000),
        ("ORD-103", "09:10", "VietQR", "BookStore BK", 620000, 620000, 620000),
        ("ORD-104", "09:35", "Ví điện tử", "H'AMORISE Store", 320000, 320000, None),
        ("ORD-105", "10:05", "VietQR", "TechGear VN", 1450000, 1450000, 1450000),
        ("ORD-106", "10:28", "Thẻ quốc tế", "Luxury Scent", 2100000, 2100000, 2050000),
        ("ORD-107", "11:12", "VietQR", "Coffee House HN", 140000, 140000, 140000),
        ("ORD-108", "11:48", "Thẻ Napas", "BookStore BK", 540000, 540000, 540000),
        ("ORD-109", "12:20", "Ví điện tử", "H'AMORISE Store", 290000, 290000, 290000),
        ("ORD-110", "13:05", "VietQR", "TechGear VN", 980000, 980000, 980000),
        ("ORD-111", "13:40", "Thẻ Napas", "Luxury Scent", 760000, 760000, None),
        ("ORD-112", "14:15", "VietQR", "H'AMORISE Store", 510000, 510000, 510000),
        ("ORD-113", "14:50", "Ví điện tử", "Coffee House HN", 230000, 230000, 230000),
        ("ORD-114", "15:18", "VietQR", "BookStore BK", 840000, 840000, 800000),
        ("ORD-115", "15:55", "Thẻ quốc tế", "TechGear VN", 1750000, 1750000, 1750000),
        ("ORD-116", "16:30", "VietQR", "H'AMORISE Store", 390000, 390000, 390000),
        ("ORD-117", "17:05", "Thẻ Napas", "Coffee House HN", 410000, 410000, 410000),
        ("ORD-118", "17:42", "Ví điện tử", "Luxury Scent", 670000, 670000, 670000),
        ("ORD-119", "18:15", "VietQR", "TechGear VN", 1280000, 1280000, 1280000),
        ("ORD-120", "18:50", "VietQR", "H'AMORISE Store", 480000, 480000, None),
        ("ORD-121", "19:22", "Thẻ quốc tế", "Luxury Scent", 1920000, 1920000, 1920000),
        ("ORD-122", "20:05", "VietQR", "BookStore BK", 350000, 350000, 350000),
        ("ORD-123", "20:40", "Ví điện tử", "H'AMORISE Store", None, None, 275000),
        ("ORD-124", "21:15", "Thẻ Napas", "TechGear VN", None, 430000, 430000),
    ]
    m_rows = [
        {"order_id": r[0], "time": r[1], "channel": r[2], "merchant": r[3], "amount_m": r[4]}
        for r in rows
        if r[4] is not None
    ]
    g_rows = [
        {"order_id": r[0], "time": r[1], "channel": r[2], "merchant": r[3], "amount_g": r[5]}
        for r in rows
        if r[5] is not None
    ]
    b_rows = [
        {"order_id": r[0], "time": r[1], "channel": r[2], "merchant": r[3], "bank_amount": r[6]}
        for r in rows
        if r[6] is not None
    ]
    return pd.DataFrame(m_rows), pd.DataFrame(g_rows), pd.DataFrame(b_rows)


def normalize_ledger_df(df: pd.DataFrame, val_col: str) -> pd.DataFrame:
    cols = {c.lower().strip(): c for c in df.columns}
    oid = cols.get("order_id") or cols.get("orderid") or df.columns[0]
    amt = (
        cols.get(val_col)
        or cols.get("amount")
        or (df.columns[1] if len(df.columns) > 1 else df.columns[0])
    )
    out = pd.DataFrame(
        {
            "order_id": df[oid].astype(str).str.strip(),
            val_col: pd.to_numeric(df[amt], errors="coerce"),
        }
    )
    for extra in ("channel", "time", "merchant"):
        if extra in cols:
            out[extra] = df[cols[extra]].astype(str)
    return out


def load_csv_or_none(uploaded, val_col: str):
    if uploaded is None:
        return None
    df = pd.read_csv(uploaded)
    return normalize_ledger_df(df, val_col)


@st.cache_data(ttl=300, show_spinner=False)
def fetch_github_csv(raw_url: str) -> pd.DataFrame:
    return pd.read_csv(raw_url)


def load_github_3way(base_raw_url: str, m_file: str, g_file: str, b_file: str):
    base = base_raw_url.rstrip("/")
    m_raw = fetch_github_csv(f"{base}/{m_file.lstrip('/')}")
    g_raw = fetch_github_csv(f"{base}/{g_file.lstrip('/')}")
    b_raw = fetch_github_csv(f"{base}/{b_file.lstrip('/')}")
    return (
        normalize_ledger_df(m_raw, "amount_m"),
        normalize_ledger_df(g_raw, "amount_g"),
        normalize_ledger_df(b_raw, "bank_amount"),
    )


def reconcile_3way(m_df, g_df, b_df, mdr_pct: float) -> pd.DataFrame:
    m_core = m_df[["order_id", "amount_m"]].drop_duplicates("order_id")
    g_core = g_df[["order_id", "amount_g"]].drop_duplicates("order_id")
    b_core = b_df[["order_id", "bank_amount"]].drop_duplicates("order_id")

    df = m_core.merge(g_core, on="order_id", how="outer").merge(b_core, on="order_id", how="outer")

    meta_frames = [
        d[[c for c in ("order_id", "channel", "time", "merchant") if c in d.columns]]
        for d in (m_df, g_df, b_df)
    ]
    meta = pd.concat(meta_frames, ignore_index=True).drop_duplicates("order_id")
    df = df.merge(meta, on="order_id", how="left")

    for col, fallback in [("channel", "VietQR"), ("time", "12:00"), ("merchant", "Merchant Mặc định")]:
        if col not in df.columns:
            df[col] = fallback
        df[col] = df[col].fillna(fallback).astype(str)

    for amt_col in ("amount_m", "amount_g", "bank_amount"):
        if amt_col not in df.columns:
            df[amt_col] = float("nan")
        df[amt_col] = pd.to_numeric(df[amt_col], errors="coerce")

    df = df.sort_values(["time", "order_id"]).reset_index(drop=True)

    def classify(row):
        m, g, b = row["amount_m"], row["amount_g"], row["bank_amount"]
        if pd.notna(m) and pd.notna(g) and pd.notna(b) and m == g == b:
            return "MATCHED"
        if pd.notna(b) and (pd.isna(m) or pd.isna(g)):
            return "MISSING_IN_MERCHANT"
        if pd.isna(b) and (pd.notna(m) or pd.notna(g)):
            return "MISSING_IN_BANK"
        return "AMOUNT_MISMATCH"

    df["recon_status"] = df.apply(classify, axis=1)
    df["expected_amount"] = df["amount_m"].fillna(df["amount_g"]).fillna(df["bank_amount"]).fillna(0.0)
    df["actual_bank"] = df["bank_amount"].fillna(0.0)
    df["discrepancy"] = df["actual_bank"] - df["expected_amount"]

    df["mdr_fee"] = [
        0 if status == "MISSING_IN_BANK" else int(round(float(bank) * mdr_pct / 100.0))
        for status, bank in zip(df["recon_status"], df["actual_bank"])
    ]
    df["net_settlement"] = [
        0 if status == "MISSING_IN_BANK" else int(round(float(bank) - fee))
        for status, bank, fee in zip(df["recon_status"], df["actual_bank"], df["mdr_fee"])
    ]
    return df


def render_pbi_kpis(df: pd.DataFrame) -> None:
    total_cnt = len(df)
    total_gmv = float(df["expected_amount"].sum()) if total_cnt else 0.0

    matched_df = df[df["recon_status"] == "MATCHED"]
    matched_cnt = len(matched_df)
    matched_val = float(matched_df["actual_bank"].sum()) if matched_cnt else 0.0
    match_rate = (matched_cnt / total_cnt * 100) if total_cnt else 0.0

    issue_df = df[df["recon_status"] != "MATCHED"]
    issue_cnt = len(issue_df)
    issue_abs = float(issue_df["discrepancy"].abs().sum()) if issue_cnt else 0.0
    issue_rate = (issue_cnt / total_cnt * 100) if total_cnt else 0.0

    net_total = float(df["net_settlement"].sum()) if total_cnt else 0.0
    mdr_total = float(df["mdr_fee"].sum()) if total_cnt else 0.0
    net_ratio = (net_total / total_gmv * 100) if total_gmv else 0.0

    cards = [
        ("Tổng giá trị lô (GMV)", fmt_vnd(total_gmv), f"{total_cnt} giao dịch ghi nhận", "#3B2824", 100),
        (
            "Giá trị khớp 3 bên",
            fmt_vnd(matched_val),
            f"{matched_cnt}/{total_cnt} đơn khớp ({match_rate:.1f}%)",
            "#2E7D6B",
            min(100, max(5, int(match_rate))) if total_cnt else 0,
        ),
        (
            "Giá trị lệch / treo",
            fmt_vnd(issue_abs),
            f"{issue_cnt} đơn cần tra soát ({issue_rate:.1f}%)",
            "#C0564B",
            min(100, max(5, int(issue_rate))) if issue_cnt else 0,
        ),
        (
            "Thực nhận sau MDR",
            fmt_vnd(net_total),
            f"Phí MDR đã trừ: {fmt_vnd(mdr_total)}",
            "#8C4A5A",
            min(100, max(5, int(net_ratio))) if total_cnt else 0,
        ),
    ]

    cols = st.columns(4, gap="medium")
    for col, (title, val, sub, color, pct) in zip(cols, cards):
        col.markdown(
            f"""
            <div class="kpi-card" style="border-top: 4px solid {color};">
                <div class="kpi-label">{title}</div>
                <div class="kpi-value">{val}</div>
                <div class="kpi-sub" style="color:{color};">{sub}</div>
                <div class="progress-track">
                    <div style="width:{pct}%;height:100%;background:{color};border-radius:999px;"></div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_pbi_charts(df: pd.DataFrame) -> None:
    if df.empty:
        st.info("Không có giao dịch nào khớp với bộ lọc hiện tại.")
        return

    r1_left, r1_right = st.columns([1, 1.55], gap="medium")

    with r1_left:
        st.markdown(
            """
            <div class="panel-box">
                <div class="panel-title">Tỷ trọng trạng thái đối soát</div>
                <div class="panel-caption">Phân bổ số lượng đơn theo kết quả đối sánh 3 bên</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        donut_df = df["recon_status"].value_counts().rename_axis("status").reset_index(name="count")
        donut_df["label"] = donut_df["status"].map(lambda s: STATUS_META.get(s, (s, "#3B2824", "#EEE"))[0])
        donut_df["pct"] = (donut_df["count"] / donut_df["count"].sum() * 100).round(1)
        present = set(df["recon_status"])
        domain = [STATUS_META[k][0] for k in STATUS_META if k in present]
        colors = [STATUS_META[k][1] for k in STATUS_META if k in present]

        base = alt.Chart(donut_df).encode(
            theta=alt.Theta("count:Q", stack=True),
            color=alt.Color(
                "label:N",
                scale=alt.Scale(domain=domain, range=colors),
                legend=alt.Legend(title=None, orient="bottom", columns=2),
            ),
            tooltip=[
                alt.Tooltip("label:N", title="Trạng thái"),
                alt.Tooltip("count:Q", title="Số đơn"),
                alt.Tooltip("pct:Q", title="Tỷ lệ (%)"),
            ],
        )
        ring = base.mark_arc(innerRadius=54, outerRadius=92, cornerRadius=4, padAngle=0.02)
        center_text = (
            alt.Chart(pd.DataFrame({"txt": [f"{len(df)} đơn"]}))
            .mark_text(fontSize=18, fontWeight="bold", color="#2B1D1A")
            .encode(text="txt:N")
        )
        st.altair_chart((ring + center_text).properties(height=275), use_container_width=True)

    with r1_right:
        st.markdown(
            """
            <div class="panel-box">
                <div class="panel-title">Đối chiếu dòng tiền 3 bên theo kênh thanh toán</div>
                <div class="panel-caption">So sánh tổng tiền ghi nhận tại Merchant, Gateway và Sao kê Ngân hàng (VNĐ)</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        ch_df = (
            df.groupby("channel", as_index=False)[["amount_m", "amount_g", "bank_amount"]]
            .sum()
            .rename(
                columns={
                    "amount_m": "1. Merchant",
                    "amount_g": "2. Gateway",
                    "bank_amount": "3. Ngân hàng",
                }
            )
            .melt(id_vars="channel", var_name="Nguồn dữ liệu", value_name="Số tiền")
        )
        grouped = (
            alt.Chart(ch_df)
            .mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5)
            .encode(
                x=alt.X("channel:N", title=None, axis=alt.Axis(labelAngle=0, labelFontWeight="bold")),
                xOffset="Nguồn dữ liệu:N",
                y=alt.Y("Số tiền:Q", title="Giá trị (VNĐ)", axis=alt.Axis(format="~s", gridColor="#EFE8E2")),
                color=alt.Color(
                    "Nguồn dữ liệu:N",
                    scale=alt.Scale(
                        domain=["1. Merchant", "2. Gateway", "3. Ngân hàng"],
                        range=["#3B2824", "#C4843D", "#2E7D6B"],
                    ),
                    legend=alt.Legend(title=None, orient="top"),
                ),
                tooltip=[
                    alt.Tooltip("channel:N", title="Kênh"),
                    alt.Tooltip("Nguồn dữ liệu:N", title="Hệ thống"),
                    alt.Tooltip("Số tiền:Q", title="Tổng tiền (VNĐ)", format=",.0f"),
                ],
            )
            .properties(height=275)
        )
        st.altair_chart(grouped, use_container_width=True)

    r2_left, r2_right = st.columns([1.45, 1], gap="medium")

    with r2_left:
        st.markdown(
            """
            <div class="panel-box">
                <div class="panel-title">Xu hướng giá trị giao dịch theo khung giờ</div>
                <div class="panel-caption">Theo dõi nhịp giao dịch trong ngày và điểm rơi đối soát</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        trend_df = df.copy()
        trend_df["hour"] = trend_df["time"].astype(str).str.slice(0, 2) + ":00"
        hourly = (
            trend_df.groupby("hour", as_index=False)
            .agg(gmv=("expected_amount", "sum"), orders=("order_id", "count"))
            .sort_values("hour")
        )
        area = (
            alt.Chart(hourly)
            .mark_area(
                line={"color": "#8C4A5A", "strokeWidth": 2.5},
                color=alt.Gradient(
                    gradient="linear",
                    stops=[
                        alt.GradientStop(color="rgba(140, 74, 90, 0.32)", offset=0),
                        alt.GradientStop(color="rgba(140, 74, 90, 0.02)", offset=1),
                    ],
                    x1=1,
                    x2=1,
                    y1=1,
                    y2=0,
                ),
            )
            .encode(
                x=alt.X("hour:N", title=None, axis=alt.Axis(labelAngle=0)),
                y=alt.Y("gmv:Q", title="Doanh số (VNĐ)", axis=alt.Axis(format="~s", gridColor="#EFE8E2")),
                tooltip=[
                    alt.Tooltip("hour:N", title="Khung giờ"),
                    alt.Tooltip("gmv:Q", title="Tổng giá trị (VNĐ)", format=",.0f"),
                    alt.Tooltip("orders:Q", title="Số đơn"),
                ],
            )
        )
        points = area.mark_circle(size=55, color="#8C4A5A")
        st.altair_chart((area + points).properties(height=240), use_container_width=True)

    with r2_right:
        st.markdown(
            """
            <div class="panel-box">
                <div class="panel-title">Giá trị lệch theo nhóm nguyên nhân</div>
                <div class="panel-caption">Tổng giá trị chênh lệch tuyệt đối cần xử lý tra soát (VNĐ)</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        var_df = df[df["recon_status"] != "MATCHED"].copy()
        if var_df.empty:
            st.success("100% giao dịch trong bộ lọc hiện tại đã khớp hoàn toàn!")
        else:
            var_df["abs_diff"] = var_df["discrepancy"].abs()
            var_sum = (
                var_df.groupby("recon_status", as_index=False)["abs_diff"]
                .sum()
                .sort_values("abs_diff", ascending=False)
            )
            var_sum["label"] = var_sum["recon_status"].map(lambda s: STATUS_META.get(s, (s, "#C0564B", "#EEE"))[0])
            hbar = (
                alt.Chart(var_sum)
                .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, size=28, color="#C0564B")
                .encode(
                    y=alt.Y("label:N", sort="-x", title=None),
                    x=alt.X("abs_diff:Q", title="Giá trị lệch (VNĐ)", axis=alt.Axis(format="~s", gridColor="#EFE8E2")),
                    tooltip=[
                        alt.Tooltip("label:N", title="Nguyên nhân"),
                        alt.Tooltip("abs_diff:Q", title="Giá trị lệch (VNĐ)", format=",.0f"),
                    ],
                )
                .properties(height=240)
            )
            st.altair_chart(hbar, use_container_width=True)


def render_pbi_table(df: pd.DataFrame) -> None:
    st.markdown(
        """
        <div class="panel-box">
            <div class="panel-title">Bảng chi tiết đối soát &amp; hàng đợi tra soát ngoại lệ</div>
            <div class="panel-caption">Tích hợp thanh giá trị (Data Bars) và cảnh báo chênh lệch từng giao dịch</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    err_count = int((df["recon_status"] != "MATCHED").sum()) if len(df) else 0
    sub_all, sub_err = st.tabs([f"Tất cả giao dịch ({len(df)})", f"Cần tra soát ngoại lệ ({err_count})"])
    max_amt = float(df["expected_amount"].max()) if len(df) else 1.0

    def show_grid(sub_df: pd.DataFrame, key_suffix: str):
        c_dl, c_note = st.columns([1.2, 4])
        csv_bytes = sub_df.to_csv(index=False).encode("utf-8-sig")
        c_dl.download_button(
            "⬇ Xuất báo cáo CSV",
            data=csv_bytes,
            file_name=f"bao_cao_doi_soat_{key_suffix}.csv",
            use_container_width=True,
            key=f"dl_{key_suffix}",
        )
        c_note.caption("Mẹo: Bấm vào tiêu đề cột để sắp xếp tăng/giảm theo giá trị lệch hoặc phí MDR.")

        view = sub_df.copy()
        view["status_vi"] = view["recon_status"].map(lambda s: STATUS_META.get(s, (s, "", ""))[0])
        display_df = view[
            [
                "order_id",
                "time",
                "channel",
                "merchant",
                "expected_amount",
                "amount_m",
                "amount_g",
                "bank_amount",
                "discrepancy",
                "status_vi",
                "mdr_fee",
                "net_settlement",
            ]
        ].rename(
            columns={
                "order_id": "Mã đơn",
                "time": "Giờ",
                "channel": "Kênh",
                "merchant": "Đối tác",
                "expected_amount": "Giá trị đơn",
                "amount_m": "Merchant (đ)",
                "amount_g": "Gateway (đ)",
                "bank_amount": "Bank (đ)",
                "discrepancy": "Chênh lệch (đ)",
                "status_vi": "Trạng thái",
                "mdr_fee": "Phí MDR (đ)",
                "net_settlement": "Thực nhận (đ)",
            }
        )

        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Giá trị đơn": st.column_config.ProgressColumn(
                    "Giá trị đơn (Data Bar)",
                    format="%,.0f ₫",
                    min_value=0,
                    max_value=max(max_amt, 1.0),
                ),
                "Merchant (đ)": st.column_config.NumberColumn(format="%,.0f"),
                "Gateway (đ)": st.column_config.NumberColumn(format="%,.0f"),
                "Bank (đ)": st.column_config.NumberColumn(format="%,.0f"),
                "Chênh lệch (đ)": st.column_config.NumberColumn(format="%+,.0f"),
                "Phí MDR (đ)": st.column_config.NumberColumn(format="%,.0f"),
                "Thực nhận (đ)": st.column_config.NumberColumn(format="%,.0f"),
            },
        )

    with sub_all:
        show_grid(df, "all")
    with sub_err:
        err_df = df[df["recon_status"] != "MATCHED"]
        if err_df.empty:
            st.success("Không có giao dịch ngoại lệ nào trong phạm vi đang lọc.")
        else:
            show_grid(err_df, "exceptions")


def make_qr_image(payload: str) -> bytes:
    qr = qrcode.QRCode(box_size=6, border=2)
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#2B1D1A", back_color="#FFFDFB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


tab1, tab2 = st.tabs(
    [
        "📊 I. Dashboard Đối Soát Tự Động 3 Bên",
        "🔐 II. Kiểm Thử Thanh Toán & Bảo Mật API (HMAC / VietQR)",
    ]
)

with tab1:
    with st.expander("⚙️ Nguồn dữ liệu đầu vào & tham số MDR", expanded=True):
        gh_col, gh_btn_col = st.columns([3.2, 1.2])
        gh_base = gh_col.text_input(
            "GitHub Raw Base URL (3 file mẫu trong repo)",
            value=GITHUB_REPO_RAW_BASE,
        )
        load_github = gh_btn_col.button("☁ Tải 3 CSV từ GitHub", type="primary", use_container_width=True)

        g1, g2, g3 = st.columns(3)
        gh_m = g1.text_input("File Merchant", value="merchant_web.csv")
        gh_g = g2.text_input("File Gateway", value="gateway_web.csv")
        gh_b = g3.text_input("File Ngân hàng", value="bank_web.csv")

        st.divider()
        c1, c2, c3 = st.columns(3)
        f_m = c1.file_uploader("1. Bảng kê Merchant (CSV)", type=["csv"], key="m_csv")
        f_g = c2.file_uploader("2. Nhật ký Gateway (CSV)", type=["csv"], key="g_csv")
        f_b = c3.file_uploader("3. Sao kê ngân hàng (CSV)", type=["csv"], key="b_csv")

        p1, p2, p3 = st.columns([1.2, 1.4, 1.6])
        mdr = p1.number_input("Tỷ lệ phí MDR (%):", min_value=0.0, max_value=10.0, value=1.5, step=0.1)
        load_24 = p2.button("📥 Nạp mẫu 24 đơn", use_container_width=True)
        run_custom = p3.button("▶ Chạy đối soát từ file tải lên", use_container_width=True)

        if load_github:
            try:
                m_df, g_df, b_df = load_github_3way(gh_base, gh_m, gh_g, gh_b)
                st.session_state["recon_df"] = reconcile_3way(m_df, g_df, b_df, mdr)
                st.session_state["recon_schema"] = "recon_v2"
                st.session_state["recon_source"] = f"GitHub: {gh_m}, {gh_g}, {gh_b}"
            except Exception as exc:
                st.error(f"Không tải được CSV từ GitHub (kiểm tra đã push 3 file lên nhánh main chưa): {exc}")
        elif load_24:
            m_df, g_df, b_df = sample_logs()
            st.session_state["recon_df"] = reconcile_3way(m_df, g_df, b_df, mdr)
            st.session_state["recon_schema"] = "recon_v2"
            st.session_state["recon_source"] = "Mẫu nội bộ 24 đơn"
        elif run_custom:
            m_df = load_csv_or_none(f_m, "amount_m")
            g_df = load_csv_or_none(f_g, "amount_g")
            b_df = load_csv_or_none(f_b, "bank_amount")
            if m_df is None or g_df is None or b_df is None:
                st.warning("Chưa tải đủ cả 3 file CSV — đang dùng tạm mẫu 24 đơn.")
                m_df, g_df, b_df = sample_logs()
                st.session_state["recon_source"] = "Mẫu nội bộ 24 đơn (thiếu file upload)"
            else:
                st.session_state["recon_source"] = "File CSV tải lên từ máy"
            st.session_state["recon_df"] = reconcile_3way(m_df, g_df, b_df, mdr)
            st.session_state["recon_schema"] = "recon_v2"

    if "recon_df" not in st.session_state or st.session_state.get("recon_schema") != "recon_v2":
        st.info(
            "Chưa có dữ liệu đối soát. Bấm **Tải 3 CSV từ GitHub**, **Nạp mẫu 24 đơn** hoặc tải 3 file CSV rồi bấm **Chạy đối soát từ file tải lên**."
        )
    else:
        if st.session_state.get("recon_source"):
            st.caption(f"Nguồn dữ liệu hiện tại: {st.session_state['recon_source']}")
        full_df = st.session_state["recon_df"]

        s1, s2, s3 = st.columns([1.4, 1.6, 1.2])
        channels = sorted(full_df["channel"].dropna().unique().tolist())
        sel_channels = s1.multiselect("Slicer · Kênh thanh toán", channels, default=channels)

        statuses = sorted(full_df["recon_status"].dropna().unique().tolist())
        sel_statuses = s2.multiselect(
            "Slicer · Trạng thái đối soát",
            statuses,
            default=statuses,
            format_func=lambda s: STATUS_META.get(s, (s, "", ""))[0],
        )
        search_oid = s3.text_input("Tìm kiếm nhanh (Mã đơn / Đối tác)", placeholder="VD: ORD-106").strip().upper()

        filtered = full_df.copy()
        if sel_channels:
            filtered = filtered[filtered["channel"].isin(sel_channels)]
        if sel_statuses:
            filtered = filtered[filtered["recon_status"].isin(sel_statuses)]
        if search_oid:
            mask = filtered["order_id"].astype(str).str.upper().str.contains(search_oid, na=False) | filtered[
                "merchant"
            ].astype(str).str.upper().str.contains(search_oid, na=False)
            filtered = filtered[mask]

        render_pbi_kpis(filtered)
        st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
        render_pbi_charts(filtered)
        render_pbi_table(filtered)

with tab2:
    st.markdown(
        """
        <div class="panel-box">
            <div class="panel-title">Mô phỏng xác thực chữ ký HMAC-SHA256 &amp; sinh mã VietQR</div>
            <div class="panel-caption">Kiểm thử tính toàn vẹn gói tin Webhook và chống tấn công phát lại (Replay Attack)</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    s1, s2 = st.columns([1.35, 1], gap="large")
    with s1:
        order_id = st.text_input("Mã đơn hàng", value="ORD-125")
        amount = st.number_input("Số tiền thanh toán (VNĐ)", min_value=1000, value=450000, step=10000)
        secret = st.text_input("Merchant Secret Key", value="hust_payment_gateway_2026", type="password")
        scenario = st.selectbox(
            "Kịch bản kiểm thử bảo mật",
            [
                "Hợp lệ (HTTP 200 OK)",
                "Giả mạo số tiền / sai chữ ký (HTTP 401 - Invalid Signature)",
                "Gói tin quá hạn > 5 phút (HTTP 401 - Replay Attack)",
            ],
        )
        run_qr = st.button("🔐 Tạo chữ ký & kiểm tra VietQR", type="primary", use_container_width=True)

        if run_qr:
            ts = int(datetime.now(timezone.utc).timestamp()) - (600 if "quá hạn" in scenario else 0)
            payload = json.dumps({"order_id": order_id, "amount": int(amount), "ts": ts}, separators=(",", ":"))
            sig = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
            if "Giả mạo" in scenario:
                sig = "00" + sig[2:]
            st.session_state["qr_demo"] = {
                "order_id": order_id,
                "amount": int(amount),
                "scenario": scenario,
                "ts": ts,
                "payload": payload,
                "sig": sig,
            }

        demo = st.session_state.get("qr_demo")
        if demo:
            if "Hợp lệ" in demo["scenario"]:
                st.success("HTTP 200 OK — Chữ ký HMAC-SHA256 hợp lệ & timestamp nằm trong cửa sổ cho phép.")
            else:
                st.error("HTTP 401 Unauthorized — Từ chối giao dịch do sai chữ ký hoặc hết hạn timestamp.")
            st.code(
                f"POST /api/v1/webhook/reconcile\n"
                f"X-Timestamp: {demo['ts']}\n"
                f"X-Signature: {demo['sig']}\n\n"
                f"Payload: {demo['payload']}",
                language="http",
            )

    with s2:
        demo = st.session_state.get("qr_demo")
        if not demo:
            st.info("Bấm **Tạo chữ ký & kiểm tra VietQR** để kiểm tra.")
        elif "Hợp lệ" not in demo["scenario"]:
            st.warning("Giao dịch bị từ chối (HTTP 401) — không sinh mã VietQR.")
        else:
            qr_text = f"VIETQR|ORD={demo['order_id']}|AMT={demo['amount']}|ADD={urllib.parse.quote(demo['order_id'])}"
            st.image(
                make_qr_image(qr_text),
                caption=f"Mã VietQR thanh toán · {demo['order_id']} ({fmt_vnd(demo['amount'])})",
                width=260,
            )
