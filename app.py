"""
app.py - Giao dien cho cong cu: anh -> OCR -> tu khoa -> ket qua tim kiem.

Chay (tu thu muc goc nhom_X):
    python -m streamlit run ma_nguon/app.py
"""

import html
import os
import tempfile
import time

import streamlit as st

from pipeline import run_pipeline

st.set_page_config(page_title="Tìm kiếm bằng hình ảnh", layout="wide")

CSS = """
<style>
.block-container {padding-top: 2.2rem; max-width: 1150px;}
.page-title {font-size: 1.75rem; font-weight: 700; margin: 0 0 2px 0;}
.page-sub {font-size: .95rem; opacity: .65; margin: 0 0 22px 0;}
.label {
    font-size: .78rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase;
    opacity: .6; margin: 18px 0 8px 0;
}
.box {
    border: 1px solid rgba(128,128,128,.3); border-radius: 8px;
    padding: 12px 16px; background: rgba(128,128,128,.05);
}
.ocr-text {white-space: pre-wrap; line-height: 1.6; font-size: .98rem;}
.tag {
    display: inline-block; padding: 3px 12px; margin: 2px 6px 2px 0; border-radius: 4px;
    border: 1px solid rgba(128,128,128,.4); background: rgba(128,128,128,.1); font-size: .92rem;
}
.res {padding: 12px 0; border-bottom: 1px solid rgba(128,128,128,.25);}
.res:last-child {border-bottom: none;}
.res-title a {font-size: 1.05rem; font-weight: 600; text-decoration: none;}
.res-title a:hover {text-decoration: underline;}
.res-snip {margin-top: 3px; font-size: .93rem; line-height: 1.5; opacity: .85;}
.res-url {margin-top: 3px; font-size: .78rem; opacity: .55; word-break: break-all;}
.meta {font-size: .82rem; opacity: .6; margin-top: 14px;}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


def clean(text):
    """Giai ma roi escape de hien thi an toan trong HTML."""
    return html.escape(html.unescape(str(text or "")))


@st.cache_data(show_spinner=False, max_entries=20)
def process(file_bytes, suffix):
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


st.markdown(
    '<div class="page-title">Tìm kiếm bằng hình ảnh</div>'
    '<div class="page-sub">Nhận dạng chữ trong ảnh, rút từ khóa và tìm nội dung liên quan.</div>',
    unsafe_allow_html=True,
)

uploaded = st.file_uploader(
    "Chọn ảnh", type=["jpg", "jpeg", "png", "bmp", "webp"], label_visibility="collapsed"
)

if uploaded is None:
    st.stop()

suffix = os.path.splitext(uploaded.name)[1] or ".jpg"
with st.spinner("Đang xử lý..."):
    result = process(uploaded.getvalue(), suffix)

ocr_text = (result.get("ocr") or "").strip()
keywords = result.get("tu_khoa") or []
found = result.get("ket_qua") or []

col_img, col_out = st.columns([1, 2], gap="large")

with col_img:
    st.markdown('<div class="label">Ảnh đầu vào</div>', unsafe_allow_html=True)
    st.image(uploaded, use_container_width=True)

with col_out:
    st.markdown('<div class="label">Văn bản nhận dạng</div>', unsafe_allow_html=True)
    if ocr_text:
        st.markdown(
            f'<div class="box ocr-text">{clean(ocr_text)}</div>', unsafe_allow_html=True
        )
    else:
        st.warning("Không nhận dạng được chữ trong ảnh.")

    st.markdown('<div class="label">Từ khóa</div>', unsafe_allow_html=True)
    if keywords:
        tags = "".join(f'<span class="tag">{clean(k)}</span>' for k in keywords)
        st.markdown(f'<div class="box">{tags}</div>', unsafe_allow_html=True)
    else:
        st.info("Không rút được từ khóa.")

    st.markdown('<div class="label">Kết quả tìm kiếm</div>', unsafe_allow_html=True)
    if found:
        items = ""
        for k in found:
            title = clean(k.get("title", "")) or "(không có tiêu đề)"
            url = k.get("url", "") or ""
            link = (
                f'<a href="{html.escape(url, quote=True)}" target="_blank">{title}</a>'
                if url
                else title
            )
            items += (
                '<div class="res">'
                f'<div class="res-title">{link}</div>'
                f'<div class="res-snip">{clean(k.get("snippet", ""))}</div>'
                f'<div class="res-url">{clean(url)}</div>'
                "</div>"
            )
        st.markdown(f'<div class="box">{items}</div>', unsafe_allow_html=True)
    else:
        st.info("Không có kết quả phù hợp.")

    if result.get("loi"):
        st.error(f"Lỗi xử lý: {result['loi']}")

    st.markdown(
        f'<div class="meta">Thời gian xử lý: {result.get("thoi_gian", 0):.1f} giây</div>',
        unsafe_allow_html=True,
    )
