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
    page_title="Cổng Thanh Toán & Đối Soát 3 Bên",
    page_icon="💳",
    layout="wide",
)

STATUS_META = {
    "MATCHED": ("Khớp 3 bên", "#2F6F5E", "#E8F3EF"),
    "AMOUNT_MISMATCH": ("Lệch tiền", "#9C4A3A", "#FBECE9"),
    "MISSING_IN_BANK": ("Thiếu ở Bank", "#8C5A2B", "#FDF3E7"),
    "MISSING_IN_MERCHANT": ("Thiếu ở Merchant", "#6E475B", "#F6ECF1"),
}

st.markdown(
    """
    <style>
        .stApp {
            background: linear-gradient(180deg, #FBF6F2 0%, #F7EFEA 100%);
            color: #2B1D1A;
        }
        .hero-card {
            background: #FFFDFB;
            border: 1px solid #EADCD3;
            border-radius: 18px;
            padding: 22px 26px;
            box-shadow: 0 8px 24px rgba(59, 40, 36, 0.05);
            margin-bottom: 18px;
        }
        .hero-tag {
            display: inline-block;
            font-size: 11px;
            font-weight: 600;
            letter-spacing: 0.08em;
            color: #8C4A5A;
            background: #F7E8EC;
            padding: 4px 10px;
            border-radius: 999px;
            margin-bottom: 8px;
        }
        .hero-title {
            font-size: 28px;
            font-weight: 700;
            color: #2B1D1A;
            margin: 0 0 4px 0;
        }
        .hero-sub {
            font-size: 14px;
            color: #7A635C;
            margin: 0;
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
    <div class="hero-card">
        <div class="hero-tag">HMAC-SHA256 · 3-WAY RECONCILIATION · VIETQR</div>
        <div class="hero-title">CỔNG THANH TOÁN &amp; HỆ THỐNG ĐỐI SOÁT TỰ ĐỘNG 3 BÊN</div>
        <div class="hero-sub">Nguyễn Thị Thanh Hiền · Đồ án 2 · Khoa Toán - Tin · Phiên bản 1.0</div>
    </div>
    """,
    unsafe_allow_html=True,
)


def sample_logs():
    merchant = pd.DataFrame(
        [
            {"order_id": "ORD-1", "amount_m": 250000},
            {"order_id": "ORD-2", "amount_m": 120000},
            {"order_id": "ORD-3", "amount_m": 500000},
            {"order_id": "ORD-4", "amount_m": 310000},
        ]
    )
    gateway = pd.DataFrame(
        [
            {"order_id": "ORD-1", "amount_g": 250000},
            {"order_id": "ORD-2", "amount_g": 120000},
            {"order_id": "ORD-3", "amount_g": 500000},
            {"order_id": "ORD-4", "amount_g": 310000},
        ]
    )
    bank = pd.DataFrame(
        [
            {"order_id": "ORD-1", "bank_amount": 250000},
            {"order_id": "ORD-3", "bank_amount": 480000},
            {"order_id": "ORD-5", "bank_amount": 190000},
        ]
    )
    return merchant, gateway, bank


def load_csv_or_none(uploaded, id_col, val_col):
    if uploaded is None:
        return None
    df = pd.read_csv(uploaded)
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
    return out


def reconcile_3way(m_df, g_df, b_df, mdr_pct: float) -> pd.DataFrame:
    df = m_df.merge(g_df, on="order_id", how="outer").merge(b_df, on="order_id", how="outer")
    df = df.sort_values("order_id").reset_index(drop=True)

    def classify(row):
        m, g, b = row["amount_m"], row["amount_g"], row["bank_amount"]
        if pd.notna(m) and pd.notna(g) and pd.notna(b) and m == g == b:
            return "MATCHED"
        if pd.notna(b) and pd.isna(m) and pd.isna(g):
            return "MISSING_IN_MERCHANT"
        if pd.notna(b) and (pd.isna(m) or pd.isna(g)):
            return "MISSING_IN_MERCHANT"
        if pd.isna(b) and (pd.notna(m) or pd.notna(g)):
            return "MISSING_IN_BANK"
        return "AMOUNT_MISMATCH"

    df["recon_status"] = df.apply(classify, axis=1)
    base = df["bank_amount"].fillna(df["amount_g"]).fillna(df["amount_m"]).fillna(0)
    df["mdr_fee"] = df.apply(
        lambda r: 0 if r["recon_status"] == "MISSING_IN_BANK" else round(float(base.loc[r.name]) * mdr_pct / 100.0),
        axis=1,
    )
    df["net_settlement"] = df.apply(
        lambda r: 0 if r["recon_status"] == "MISSING_IN_BANK" else int(round(float(base.loc[r.name]) - r["mdr_fee"])),
        axis=1,
    )
    return df


def render_kpi_row(df: pd.DataFrame) -> None:
    total = len(df)
    matched = int((df["recon_status"] == "MATCHED").sum())
    mismatch = total - matched
    rate = (matched / total * 100) if total else 0.0

    cards = [
        ("Tổng giao dịch", f"{total}", "Lô đối soát hiện tại", "#3B2824"),
        ("Khớp 3 bên", f"{matched}", f"{rate:.1f}% tỷ lệ khớp", "#2F6F5E"),
        ("Lệch / Thiếu", f"{mismatch}", "Cần rà soát đối chiếu", "#A45A68"),
    ]
    cols = st.columns(3, gap="medium")
    for col, (label, val, sub, accent) in zip(cols, cards):
        col.markdown(
            f"""
            <div style="
                background:#FCF9F6;border:1px solid #EADCD3;border-top:3px solid {accent};
                border-radius:14px;padding:16px 18px;box-shadow:0 4px 14px rgba(59,40,36,0.04);
            ">
                <div style="font-size:12px;letter-spacing:.04em;text-transform:uppercase;color:#7A635C;">{label}</div>
                <div style="font-size:30px;font-weight:700;color:#2B1D1A;line-height:1.15;margin:4px 0;">{val}</div>
                <div style="font-size:12px;color:{accent};font-weight:500;">{sub}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_reconciliation_section(df: pd.DataFrame) -> None:
    st.markdown("### Tổng quan & Chi tiết đối soát")
    c_filter, c_search, c_dl = st.columns([2, 2, 1])
    statuses = sorted(df["recon_status"].dropna().unique().tolist())
    selected = c_filter.multiselect("Lọc trạng thái", statuses, default=statuses)
    query = c_search.text_input("Tìm mã đơn (order_id)", placeholder="VD: ORD-3").strip().upper()

    view = df[df["recon_status"].isin(selected)].copy() if selected else df.copy()
    if query:
        view = view[view["order_id"].astype(str).str.upper().str.contains(query, na=False)]

    csv_bytes = view.to_csv(index=False).encode("utf-8-sig")
    c_dl.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    c_dl.download_button("Tải CSV", data=csv_bytes, file_name="doi_soat_3_ben.csv", use_container_width=True)

    left, right = st.columns([1.45, 1], gap="large")
    with left:
        display_df = view.rename(
            columns={
                "order_id": "Mã đơn",
                "amount_m": "Merchant (đ)",
                "amount_g": "Gateway (đ)",
                "bank_amount": "Bank (đ)",
                "recon_status": "Trạng thái",
                "mdr_fee": "Phí MDR (đ)",
                "net_settlement": "Thực nhận (đ)",
            }
        )
        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Merchant (đ)": st.column_config.NumberColumn(format="%d"),
                "Gateway (đ)": st.column_config.NumberColumn(format="%d"),
                "Bank (đ)": st.column_config.NumberColumn(format="%d"),
                "Phí MDR (đ)": st.column_config.NumberColumn(format="%d"),
                "Thực nhận (đ)": st.column_config.NumberColumn(format="%d"),
            },
        )

    with right:
        chart_df = (
            df["recon_status"]
            .value_counts()
            .rename_axis("status")
            .reset_index(name="count")
        )
        chart_df["label"] = chart_df["status"].map(lambda s: STATUS_META.get(s, (s, "#3B2824", "#EEE"))[0])
        domain = [STATUS_META[k][0] for k in STATUS_META if k in set(df["recon_status"])]
        colors = [STATUS_META[k][1] for k in STATUS_META if k in set(df["recon_status"])]

        bars = (
            alt.Chart(chart_df)
            .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=34)
            .encode(
                x=alt.X("label:N", sort="-y", title=None, axis=alt.Axis(labelAngle=-20, labelColor="#4A3732")),
                y=alt.Y("count:Q", title="Số đơn", axis=alt.Axis(tickMinStep=1, gridColor="#EFE5DE")),
                color=alt.Color("label:N", scale=alt.Scale(domain=domain, range=colors), legend=None),
                tooltip=["label:N", "count:Q"],
            )
            .properties(height=270)
            .configure_view(strokeWidth=0)
        )
        st.altair_chart(bars, use_container_width=True)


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
        "I. Đối soát tự động (3-Way Reconciliation)",
        "II. Kiểm thử thanh toán & bảo mật API",
    ]
)

with tab1:
    st.subheader("Nhập dữ liệu bảng kê đối soát theo lô")
    c1, c2, c3 = st.columns(3)
    f_m = c1.file_uploader("1. Bảng kê Merchant (CSV)", type=["csv"], key="m_csv")
    f_g = c2.file_uploader("2. Nhật ký Gateway (CSV)", type=["csv"], key="g_csv")
    f_b = c3.file_uploader("3. Sao kê ngân hàng (CSV)", type=["csv"], key="b_csv")

    p1, p2, p3 = st.columns([1.2, 2.2, 1.1])
    mdr = p1.number_input("Cấu hình MDR (%):", min_value=0.0, max_value=10.0, value=1.5, step=0.1)
    p2.selectbox("Phương thức đối soát:", ["Full Outer Join (Đối sánh 3 bên theo order_id)"])
    p3.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
    load_sample = p3.button("Nạp mẫu 3 bên", use_container_width=True)

    run_btn = st.button("▶ BẮT ĐẦU CHẠY THUẬT TOÁN ĐỐI SOÁT", type="primary", use_container_width=True)

    if load_sample:
        m_df, g_df, b_df = sample_logs()
        st.session_state["recon_df"] = reconcile_3way(m_df, g_df, b_df, mdr)
    elif run_btn:
        m_df = load_csv_or_none(f_m, "order_id", "amount_m")
        g_df = load_csv_or_none(f_g, "order_id", "amount_g")
        b_df = load_csv_or_none(f_b, "order_id", "bank_amount")
        if m_df is None or g_df is None or b_df is None:
            m_df, g_df, b_df = sample_logs()
        st.session_state["recon_df"] = reconcile_3way(m_df, g_df, b_df, mdr)

    if "recon_df" in st.session_state:
        df_res = st.session_state["recon_df"]
        st.divider()
        render_kpi_row(df_res)
        st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
        render_reconciliation_section(df_res)

with tab2:
    st.subheader("Mô phỏng chữ ký HMAC-SHA256 & tạo mã VietQR")
    s1, s2 = st.columns([1.2, 1], gap="large")
    with s1:
        order_id = st.text_input("Mã đơn hàng", value="ORD-108")
        amount = st.number_input("Số tiền (VNĐ)", min_value=1000, value=250000, step=1000)
        secret = st.text_input("Secret Key", value="hust_demo_secret_key", type="password")
        scenario = st.selectbox(
            "Kịch bản kiểm thử",
            [
                "Hợp lệ (HTTP 200 OK)",
                "Giả mạo dữ liệu (HTTP 401 - Invalid Signature)",
                "Replay Attack (HTTP 401 - Expired Timestamp)",
            ],
        )
        ts = int(datetime.now(timezone.utc).timestamp()) - (600 if "Replay" in scenario else 0)
        payload = json.dumps({"order_id": order_id, "amount": int(amount), "ts": ts}, separators=(",", ":"))
        sig = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
        if "Giả mạo" in scenario:
            sig = "00" + sig[2:]

        if "Hợp lệ" in scenario:
            st.success("HTTP 200 OK — Chữ ký HMAC-SHA256 hợp lệ & timestamp trong cửa sổ cho phép.")
        else:
            st.error("HTTP 401 Unauthorized — Từ chối giao dịch do sai chữ ký hoặc hết hạn timestamp.")
        st.code(f"X-Timestamp: {ts}\nX-Signature: {sig}", language="text")

    with s2:
        qr_text = f"VIETQR|ORD={order_id}|AMT={int(amount)}|ADD={urllib.parse.quote(order_id)}"
        st.image(make_qr_image(qr_text), caption=f"VietQR tạm tính · {order_id}", width=250)
