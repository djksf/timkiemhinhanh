"""
app.py - Giao dien web cho cong cu: tai anh len -> OCR -> tu khoa -> ket qua tim kiem.

Cach chay (tu thu muc goc nhom_X):
    python -m streamlit run ma_nguon/app.py

Dat file nay cung thu muc voi pipeline.py, ocr.py, keywords.py, search.py.
"""

import html
import os
import tempfile
import time

import streamlit as st

from pipeline import run_pipeline

st.set_page_config(page_title="Tìm kiếm bằng hình ảnh", page_icon="🔎", layout="wide")

CSS = """
<style>
.block-container {padding-top: 2rem; max-width: 1200px;}
.hero {
    background: linear-gradient(135deg, #1e3a8a 0%, #2563eb 55%, #38bdf8 100%);
    padding: 28px 32px; border-radius: 16px; color: #ffffff; margin-bottom: 16px;
}
.hero-title {font-size: 2.1rem; font-weight: 800; line-height: 1.2; margin: 0;}
.hero-sub {margin: 8px 0 0 0; font-size: 1.05rem; opacity: .92;}
.steps {display: flex; gap: 10px; flex-wrap: wrap; margin: 0 0 20px 0;}
.step {
    flex: 1 1 160px; padding: 12px 14px; border-radius: 12px;
    border: 1px solid rgba(128,128,128,.28); background: rgba(128,128,128,.07);
}
.step b {display: block; color: #2563eb; font-size: .85rem; letter-spacing: .04em;}
.step span {font-size: .95rem;}
.sec-title {font-size: 1.15rem; font-weight: 700; margin: 6px 0 8px 0;}
.card {
    border: 1px solid rgba(128,128,128,.28); border-radius: 12px;
    padding: 14px 16px; margin-bottom: 12px; background: rgba(128,128,128,.06);
}
.ocr-text {white-space: pre-wrap; font-size: 1rem; line-height: 1.55;}
.pill {
    display: inline-block; padding: 5px 14px; margin: 3px 8px 3px 0; border-radius: 999px;
    background: #2563eb; color: #ffffff; font-size: .95rem; font-weight: 600;
}
.res {display: flex; gap: 14px; align-items: flex-start;}
.res-num {
    flex: 0 0 34px; height: 34px; border-radius: 50%; background: #2563eb; color: #fff;
    display: flex; align-items: center; justify-content: center; font-weight: 700;
}
.res-title a {font-size: 1.08rem; font-weight: 700; text-decoration: none; color: #2563eb;}
.res-title a:hover {text-decoration: underline;}
.res-snip {margin-top: 4px; font-size: .95rem; opacity: .88;}
.res-url {margin-top: 4px; font-size: .8rem; opacity: .6; word-break: break-all;}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


def clean(text):
    """Giai ma roi escape de hien thi an toan trong HTML (tranh hien &quot; ...)."""
    return html.escape(html.unescape(str(text or "")))


@st.cache_data(show_spinner=False, max_entries=20)
def process(file_bytes, suffix):
    """Chay pipeline cho 1 anh. Co cache de bam nut khac khong phai chay lai."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(file_bytes)
        path = tmp.name
    try:
        t0 = time.perf_counter()
        result = run_pipeline(path)
        result["thoi_gian"] = time.perf_counter() - t0
    finally:
        os.remove(path)
    return result


# ---------- Thanh ben ----------
with st.sidebar:
    st.markdown("### 📘 Hướng dẫn")
    st.markdown(
        "1. Tải một ảnh có chữ lên (biển hiệu, tờ rơi, áp phích...)\n"
        "2. Chờ công cụ đọc chữ và rút từ khóa\n"
        "3. Xem các kết quả liên quan từ Wikipedia"
    )
    st.markdown("### ⚙️ Công nghệ")
    st.markdown(
        "- **OCR:** EasyOCR (tiếng Việt + tiếng Anh)\n"
        "- **Rút từ khóa:** làm sạch văn bản, bỏ từ dừng, chọn từ nổi bật\n"
        "- **Tìm kiếm:** API Wikipedia"
    )
    st.caption("Lần đầu chạy sẽ chậm vì phải tải mô hình OCR.")

# ---------- Tieu de ----------
st.markdown(
    """
<div class="hero">
  <div class="hero-title">🔎 Tìm kiếm bằng hình ảnh</div>
  <p class="hero-sub">Tải ảnh lên, công cụ sẽ đọc chữ trong ảnh, rút từ khóa và tìm nội dung liên quan.</p>
</div>
<div class="steps">
  <div class="step"><b>BƯỚC 1</b><span>Ảnh đầu vào</span></div>
  <div class="step"><b>BƯỚC 2</b><span>OCR: đọc chữ trong ảnh</span></div>
  <div class="step"><b>BƯỚC 3</b><span>Rút từ khóa quan trọng</span></div>
  <div class="step"><b>BƯỚC 4</b><span>Tìm kiếm và hiển thị kết quả</span></div>
</div>
""",
    unsafe_allow_html=True,
)

uploaded = st.file_uploader(
    "Kéo thả hoặc chọn ảnh có chữ",
    type=["jpg", "jpeg", "png", "bmp", "webp"],
)

if uploaded is None:
    st.info("Hãy tải một ảnh lên để bắt đầu.")
    st.stop()

suffix = os.path.splitext(uploaded.name)[1] or ".jpg"
with st.spinner("Đang đọc chữ, rút từ khóa và tìm kiếm..."):
    result = process(uploaded.getvalue(), suffix)

ocr_text = (result.get("ocr") or "").strip()
keywords = result.get("tu_khoa") or []
found = result.get("ket_qua") or []

# ---------- Chi so tong quan ----------
m1, m2, m3, m4 = st.columns(4)
m1.metric("Ký tự đọc được", len(ocr_text))
m2.metric("Số từ khóa", len(keywords))
m3.metric("Số kết quả", len(found))
m4.metric("Thời gian xử lý", f"{result.get('thoi_gian', 0):.1f} giây")

st.write("")
col_img, col_out = st.columns([1, 2], gap="large")

# ---------- Cot trai: anh goc ----------
with col_img:
    st.markdown('<div class="sec-title">1. Ảnh gốc</div>', unsafe_allow_html=True)
    st.image(uploaded, use_container_width=True)
    st.caption(uploaded.name)

# ---------- Cot phai: ket qua ----------
with col_out:
    st.markdown('<div class="sec-title">2. Văn bản OCR</div>', unsafe_allow_html=True)
    if ocr_text:
        st.markdown(
            f'<div class="card ocr-text">{clean(ocr_text)}</div>', unsafe_allow_html=True
        )
    else:
        st.warning("Không đọc được chữ nào trong ảnh. Hãy thử ảnh rõ hơn.")

    st.markdown('<div class="sec-title">3. Từ khóa</div>', unsafe_allow_html=True)
    if keywords:
        pills = "".join(f'<span class="pill">{clean(k)}</span>' for k in keywords)
        st.markdown(f'<div class="card">{pills}</div>', unsafe_allow_html=True)
    else:
        st.info("Chưa rút được từ khóa.")

    st.markdown('<div class="sec-title">4. Kết quả tìm kiếm</div>', unsafe_allow_html=True)
    if found:
        for i, k in enumerate(found, 1):
            title = clean(k.get("title", "")) or "(không có tiêu đề)"
            url = k.get("url", "") or ""
            snippet = clean(k.get("snippet", ""))
            link = (
                f'<a href="{html.escape(url, quote=True)}" target="_blank">{title}</a>'
                if url
                else title
            )
            st.markdown(
                f"""
<div class="card res">
  <div class="res-num">{i}</div>
  <div>
    <div class="res-title">{link}</div>
    <div class="res-snip">{snippet}</div>
    <div class="res-url">{clean(url)}</div>
  </div>
</div>
""",
                unsafe_allow_html=True,
            )
    else:
        st.info(
            "Không có kết quả phù hợp. Có thể từ khóa chưa rõ, mất mạng, "
            "hoặc Wikipedia không có bài về nội dung này."
        )

    if result.get("loi"):
        st.error(f"Lỗi khi xử lý: {result['loi']}")

st.divider()
st.caption("Đồ án Tìm kiếm bằng hình ảnh: OCR → Rút từ khóa → Tìm kiếm → Hiển thị kết quả")
