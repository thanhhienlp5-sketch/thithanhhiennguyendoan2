from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import io
import json
import urllib.parse
import uuid
import pandas as pd
import streamlit as st

try:
    from security_manager import SecurityManager
except Exception:
    class SecurityManager:
        def __init__(self, secret_key: str, max_drift_seconds: int = 900):
            self.secret_key = secret_key
            self.max_drift_seconds = max_drift_seconds

        @staticmethod
        def canonicalize_data(payload: dict) -> str:
            clean = {k: v for k, v in payload.items() if k != "signature"}
            return json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=False)

        def generate_signature(self, payload: dict) -> str:
            msg = self.canonicalize_data(payload).encode("utf-8")
            return hmac.new(self.secret_key.encode("utf-8"), msg, hashlib.sha256).hexdigest()

        def verify_timestamp(self, ts_str: str) -> bool:
            try:
                ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
                now = datetime.now(timezone.utc)
                return abs((now - ts).total_seconds()) <= self.max_drift_seconds
            except Exception:
                return False


def build_qr_image(text: str):
    try:
        import qrcode

        img = qrcode.make(text)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        return buf
    except Exception:
        return (
            "https://api.qrserver.com/v1/create-qr-code/?size=240x240&data="
            + urllib.parse.quote(text)
        )


st.set_page_config(
    page_title="Cổng Thanh Toán & Đối Soát Tự Động 3 Bên",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

      html, body, [class*="css"] {
        font-family: 'Plus Jakarta Sans', 'Segoe UI', sans-serif;
      }

      .stApp {
        background:
          radial-gradient(circle at 10% 0%, rgba(244, 214, 222, 0.55), transparent 40%),
          radial-gradient(circle at 92% 6%, rgba(235, 214, 182, 0.45), transparent 38%),
          #fcfaf8;
      }

      [data-testid="stMainBlockContainer"], .block-container {
        padding-top: 1.4rem !important;
        padding-bottom: 2.2rem !important;
        padding-left: 2.2rem !important;
        padding-right: 2.2rem !important;
        max-width: 100% !important;
        width: 100% !important;
      }

      .hero-card {
        background: linear-gradient(120deg, #fffdfb 0%, #fdf4f5 55%, #fbf5eb 100%);
        color: #2c211d;
        padding: 24px 30px;
        border-radius: 18px;
        border: 1px solid #ead8d2;
        box-shadow: 0 10px 28px rgba(140, 102, 88, 0.08);
        margin-bottom: 16px;
      }

      .hero-badge {
        display: inline-flex;
        align-items: center;
        background: #f8e6ea;
        color: #9d4b5d;
        border: 1px solid #eccad2;
        padding: 4px 12px;
        border-radius: 999px;
        font-size: 12px;
        font-weight: 700;
        letter-spacing: 0.04em;
        margin-bottom: 10px;
      }

      .hero-title {
        font-size: 28px;
        font-weight: 800;
        line-height: 1.22;
        margin: 0 0 6px 0;
        color: #251b18;
        letter-spacing: -0.02em;
      }

      .hero-sub {
        font-size: 14px;
        color: #6f5d56;
        margin: 0;
      }

      .kpi-grid {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 16px;
        margin: 12px 0 16px 0;
      }

      .kpi-box {
        background: #ffffff;
        border: 1px solid #efe4df;
        border-radius: 14px;
        padding: 16px 20px;
        box-shadow: 0 4px 14px rgba(120, 90, 78, 0.05);
      }

      .kpi-label {
        font-size: 12px;
        font-weight: 600;
        color: #87736b;
      }

      .kpi-val {
        font-size: 26px;
        font-weight: 800;
        color: #2c211d;
        margin-top: 4px;
      }

      .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background: #f5eee9;
        padding: 6px;
        border-radius: 14px;
        border: 1px solid #eadfd8;
      }

      .stTabs [data-baseweb="tab"] {
        border-radius: 10px;
        padding: 10px 20px;
        font-weight: 600;
        color: #6c5952;
      }

      .stTabs [aria-selected="true"] {
        background: #ffffff !important;
        color: #a44a5e !important;
        box-shadow: 0 2px 8px rgba(120, 90, 78, 0.08);
      }

      [data-testid="stFileUploaderDropzone"] {
        background: #ffffff !important;
        border: 1.5px dashed #dfbdb8 !important;
        border-radius: 14px !important;
      }

      .stButton > button[kind="primary"] {
        background: linear-gradient(135deg, #c96479 0%, #b34d63 100%);
        border: none;
        color: #ffffff;
        font-weight: 700;
        border-radius: 12px;
        padding: 0.65rem 1.1rem;
        box-shadow: 0 8px 18px rgba(179, 77, 99, 0.2);
      }

      .stButton > button[kind="primary"]:hover {
        filter: brightness(1.04);
      }

      .ok-box {
        background: #f0fdf4;
        border: 1px solid #bbf7d0;
        border-left: 5px solid #16a34a;
        padding: 13px 16px;
        border-radius: 12px;
        color: #166534;
        margin: 10px 0 12px 0;
      }

      .err-box {
        background: #fff5f5;
        border: 1px solid #fecaca;
        border-left: 5px solid #dc2626;
        padding: 13px 16px;
        border-radius: 12px;
        color: #991b1b;
        margin: 10px 0 12px 0;
      }

      .qr-card {
        background: #ffffff;
        border: 1px solid #efe4df;
        border-radius: 14px;
        padding: 14px;
        text-align: center;
        margin-top: 8px;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Tùy chỉnh chữ báo cáo")
    title_text = st.text_input(
        "Tiêu đề hệ thống",
        value="CỔNG THANH TOÁN & HỆ THỐNG ĐỐI SOÁT TỰ ĐỘNG 3 BÊN",
    )
    subtitle_text = st.text_input(
        "Dòng thông tin",
        value="Nguyễn Thị Thanh Hiền 20237433 - Đồ án 2 - Khoa Toán - Tin | Phiên bản 1.0",
    )
    secret_key = st.text_input("Khóa bí mật HMAC", value="demo-secret-key-2026", type="password")
    max_drift = st.number_input("Ngưỡng Time Drift (giây)", min_value=10, value=900, step=30)

st.markdown(
    f"""
    <div class="hero-card">
      <div class="hero-badge">HMAC-SHA256 · 3-WAY RECONCILIATION · VIETQR</div>
      <div class="hero-title">{title_text}</div>
      <div class="hero-sub">{subtitle_text}</div>
    </div>
    """,
    unsafe_allow_html=True,
)

tab1, tab2 = st.tabs([
    "I. Đối soát tự động (3-Way Reconciliation)",
    "II. Kiểm thử thanh toán & bảo mật API",
])

with tab1:
    st.subheader("Nhập dữ liệu bảng kê đối soát theo lô")
    st.caption("Tải lên 3 tệp CSV xuất cuối ngày từ Merchant, Gateway và Ngân hàng (hoặc bấm nạp dữ liệu mẫu để demo nhanh).")

    c1, c2, c3 = st.columns(3)
    fm = c1.file_uploader("1. Bảng kê Merchant (CSV)", type=["csv"], key="fm")
    fg = c2.file_uploader("2. Nhật ký Gateway (CSV)", type=["csv"], key="fg")
    fb = c3.file_uploader("3. Sao kê ngân hàng (CSV)", type=["csv"], key="fb")

    p1, p2, p3 = st.columns([1, 1.4, 0.8])
    mdr_pct = p1.number_input("Cấu hình MDR (%):", min_value=0.0, max_value=20.0, value=1.50, step=0.10)
    p2.selectbox("Phương thức đối soát:", ["Full Outer Join (Đối sánh 3 bên theo order_id)"])
    with p3:
        st.write("")
        st.write("")
        if st.button("Nạp mẫu 3 bên", use_container_width=True):
            st.session_state["sample_ready"] = True

    run_recon = st.button("▶ BẮT ĐẦU CHẠY THUẬT TOÁN ĐỐI SOÁT", type="primary", use_container_width=True)

    if fm and fg and fb:
        df_m, df_g, df_b = pd.read_csv(fm), pd.read_csv(fg), pd.read_csv(fb)
        has_data = True
    elif st.session_state.get("sample_ready"):
        df_m = pd.DataFrame({"order_id": ["ORD-1", "ORD-2", "ORD-3", "ORD-4"], "amount_m": [250000, 120000, 500000, 310000]})
        df_g = pd.DataFrame({"order_id": ["ORD-1", "ORD-2", "ORD-3", "ORD-4"], "amount_g": [250000, 120000, 500000, 310000]})
        df_b = pd.DataFrame({"order_id": ["ORD-1", "ORD-3", "ORD-5"], "bank_amount": [250000, 480000, 190000]})
        has_data = True
    else:
        has_data = False

    if not has_data:
        st.info('Chưa có đủ dữ liệu. Vui lòng tải lên đầy đủ 3 tệp CSV (hoặc bấm "Nạp mẫu 3 bên") rồi bấm Bắt đầu chạy thuật toán đối soát.')
    elif run_recon:
        merged = (
            df_m.merge(df_g, on="order_id", how="outer")
            .merge(df_b, on="order_id", how="outer")
        )

        def classify(row):
            hm = pd.notna(row.get("amount_m"))
            hg = pd.notna(row.get("amount_g"))
            hb = pd.notna(row.get("bank_amount"))
            if hm and hg and not hb:
                return "MISSING_IN_BANK"
            if hb and not hm:
                return "MISSING_IN_MERCHANT"
            if hm and hb and abs(float(row["amount_m"]) - float(row["bank_amount"])) > 0:
                return "AMOUNT_MISMATCH"
            if hm and hg and hb:
                return "MATCHED"
            return "DATA_INCONSISTENCY"

        merged["recon_status"] = merged.apply(classify, axis=1)
        base_amt = merged["bank_amount"].fillna(0) if "bank_amount" in merged else 0
        merged["mdr_fee"] = (base_amt * mdr_pct / 100.0).round(2)
        merged["net_settlement"] = (base_amt - merged["mdr_fee"]).round(2)

        total_tx = len(merged)
        matched_tx = int((merged["recon_status"] == "MATCHED").sum())
        diff_tx = total_tx - matched_tx

        st.markdown(
            f"""
            <div class="kpi-grid">
              <div class="kpi-box"><div class="kpi-label">Tổng giao dịch</div><div class="kpi-val">{total_tx}</div></div>
              <div class="kpi-box"><div class="kpi-label">Khớp 3 bên (MATCHED)</div><div class="kpi-val">{matched_tx}</div></div>
              <div class="kpi-box"><div class="kpi-label">Lệch / Thiếu</div><div class="kpi-val">{diff_tx}</div></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        col_tbl, col_ch = st.columns([1.6, 1])
        with col_tbl:
            st.markdown("**Bảng kết quả đối soát chi tiết**")
            st.dataframe(merged, use_container_width=True, hide_index=True)
            st.download_button(
                "Tải báo cáo CSV",
                data=merged.to_csv(index=False).encode("utf-8-sig"),
                file_name="bao_cao_doi_soat_3_ben.csv",
                mime="text/csv",
            )
        with col_ch:
            st.markdown("**Phân bố trạng thái**")
            st.bar_chart(merged["recon_status"].value_counts())

with tab2:
    left, right = st.columns([1, 1.1], gap="medium")

    with left:
        st.subheader("1. Cấu hình gói tin (Payload)")
        merchant_id = st.text_input("Mã đối tác (merchant_id):", value="MERCHANT_HUST_01")
        order_id = st.text_input("Mã đơn hàng (order_id):", value=f"ORD-{uuid.uuid4().hex[:6].upper()}")
        amount = st.number_input("Số tiền thanh toán (VNĐ):", min_value=1000, value=250000, step=1000)

        scenario = st.radio(
            "Chọn kịch bản kiểm thử bảo mật:",
            [
                "Kịch bản 1: Giao dịch hợp lệ (HMAC-SHA256 đúng, thời gian hiện tại)",
                "Kịch bản 2: Tấn công sửa đổi tham số (Sửa số tiền thành 10.000đ sau khi ký)",
                "Kịch bản 3: Tấn công phát lại gói tin (Replay Attack - Trễ 30 phút)",
            ],
        )
        submit = st.button("Gửi yêu cầu tới Cổng thanh toán", type="primary", use_container_width=True)

    with right:
        st.subheader("2. Kết quả phản hồi từ Cổng thanh toán")
        if submit:
            sec = SecurityManager(secret_key=secret_key, max_drift_seconds=int(max_drift))
            now_utc = datetime.now(timezone.utc)
            signed_payload = {
                "merchant_id": merchant_id,
                "order_id": order_id,
                "amount": int(amount),
                "currency": "VND",
                "timestamp": now_utc.isoformat(),
            }
            signature = sec.generate_signature(signed_payload)

            sent_payload = dict(signed_payload)
            if scenario.startswith("Kịch bản 2"):
                sent_payload["amount"] = 10000
            elif scenario.startswith("Kịch bản 3"):
                sent_payload["timestamp"] = (now_utc - timedelta(minutes=30)).isoformat()

            st.json({**sent_payload, "signature": signature})

            ts_ok = sec.verify_timestamp(sent_payload["timestamp"])
            expected_sig = sec.generate_signature(sent_payload)
            sig_ok = hmac.compare_digest(expected_sig, signature)

            if scenario.startswith("Kịch bản 1") and ts_ok and sig_ok:
                tx_code = f"GM {uuid.uuid4().hex[:7].upper()}"
                st.markdown(
                    f'<div class="ok-box"><b>HTTP 200 OK — Giao dịch được chấp nhận!</b><br/>Mã giao dịch: <code>{tx_code}</code></div>',
                    unsafe_allow_html=True,
                )
                qr_text = f"VIETQR|{merchant_id}|{order_id}|{int(amount)}|VND|{tx_code}"
                st.markdown('<div class="qr-card">', unsafe_allow_html=True)
                st.image(build_qr_image(qr_text), caption="Mã VietQR động mô phỏng", width=220)
                st.markdown("</div>", unsafe_allow_html=True)
            elif not sig_ok:
                st.markdown(
                    '<div class="err-box"><b>HTTP 401 — TỪ CHỐI GIAO DỊCH (CHẶN TẤN CÔNG THÀNH CÔNG)</b><br/><br/>'
                    'Chi tiết: <code>{"detail":{"status":"REJECTED","reason":"INVALID_SIGNATURE"}}</code></div>',
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    '<div class="err-box"><b>HTTP 401 — TỪ CHỐI GIAO DỊCH (CHẶN TẤN CÔNG THÀNH CÔNG)</b><br/><br/>'
                    'Chi tiết: <code>{"detail":{"status":"REJECTED","reason":"EXPIRED_TIMESTAMP"}}</code></div>',
                    unsafe_allow_html=True,
                )
        else:
            st.caption("Chọn kịch bản ở cột bên trái và bấm **Gửi yêu cầu tới Cổng thanh toán** để xem payload, mã trạng thái và VietQR.")

