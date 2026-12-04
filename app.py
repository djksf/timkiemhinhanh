"""
app.py - Giao dien web nho cho cong cu: tai anh len -> OCR -> tu khoa -> ket qua tim kiem.

Cach chay (tu thu muc goc nhom_X):
    pip install streamlit
    streamlit run ma_nguon/app.py

Dat file nay cung thu muc voi pipeline.py, ocr.py, keywords.py, search.py.
"""

import os
import tempfile

import streamlit as st

from pipeline import run_pipeline

st.set_page_config(page_title="Tim kiem bang hinh anh", layout="wide")
st.title("Tìm kiếm bằng hình ảnh")
st.caption("Ảnh → OCR (đọc chữ) → Rút từ khóa → Tìm kiếm → Kết quả liên quan")

uploaded = st.file_uploader("Chọn ảnh có chữ", type=["jpg", "jpeg", "png", "bmp", "webp"])

if uploaded is not None:
    col_img, col_out = st.columns([1, 2])

    with col_img:
        st.subheader("1. Ảnh gốc")
        st.image(uploaded, use_container_width=True)

    # luu anh tam de ham run_ocr doc duoc bang duong dan
    suffix = os.path.splitext(uploaded.name)[1] or ".jpg"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(uploaded.getbuffer())
        tmp_path = tmp.name

    with col_out:
        with st.spinner("Đang xử lý..."):
            result = run_pipeline(tmp_path)
        os.remove(tmp_path)

        st.subheader("2. Văn bản OCR")
        if result["ocr"].strip():
            st.text_area("Chữ đọc được", result["ocr"], height=150, label_visibility="collapsed")
        else:
            st.warning("Không đọc được chữ nào trong ảnh.")

        st.subheader("3. Từ khóa")
        if result["tu_khoa"]:
            st.write(", ".join(f"`{k}`" for k in result["tu_khoa"]))
        else:
            st.info("Chưa rút được từ khóa.")

        st.subheader("4. Kết quả tìm kiếm")
        if result["ket_qua"]:
            for i, k in enumerate(result["ket_qua"], 1):
                st.markdown(f"**{i}. [{k.get('title', '')}]({k.get('url', '')})**")
                st.write(k.get("snippet", ""))
        else:
            st.info("Không có kết quả (có thể do mất mạng hoặc từ khóa chưa phù hợp).")

        if result["loi"]:
            st.error(f"Lỗi khi xử lý: {result['loi']}")
else:
    st.info("Hãy tải một ảnh lên để bắt đầu.")
