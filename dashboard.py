import altair as alt
import pandas as pd
import streamlit as st

STATUS_META = {
    "MATCHED": ("Khớp 3 bên", "#2F6F5E", "#E8F3EF"),
    "AMOUNT_MISMATCH": ("Lệch tiền", "#9C4A3A", "#FBECE9"),
    "MISSING_IN_BANK": ("Thiếu ở Bank", "#8C5A2B", "#FDF3E7"),
    "MISSING_IN_MERCHANT": ("Thiếu ở Merchant", "#6E475B", "#F6ECF1"),
}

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
        display_df = view.rename(columns={
            "order_id": "Mã đơn",
            "amount_m": "Merchant (đ)",
            "amount_g": "Gateway (đ)",
            "bank_amount": "Bank (đ)",
            "recon_status": "Trạng thái",
            "mdr_fee": "Phí MDR (đ)",
            "net_settlement": "Thực nhận (đ)",
        })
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
