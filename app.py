"""
app.py - Giao dien cho cong cu: anh -> OCR -> tu khoa -> ket qua tim kiem.

Chay (tu thu muc goc nhom_X):
    python -m streamlit run ma_nguon/app.py

Can pipeline.py (da import san run_ocr, extract_keywords, search) cung thu muc.
"""

import html
import io
import json
import os
import tempfile
import time
from urllib.parse import urlparse

import streamlit as st

import pipeline

st.set_page_config(page_title="Tìm kiếm bằng hình ảnh", layout="wide")

CSS = """
<style>
.block-container {padding-top: 2.2rem; max-width: 1200px;}
.page-title {font-size: 1.75rem; font-weight: 700; margin: 0 0 2px 0;}
.page-sub {font-size: .95rem; opacity: .65; margin: 0 0 22px 0;}
.label {
    font-size: .78rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase;
    opacity: .6; margin: 18px 0 8px 0;
}
.stats {display: grid; grid-template-columns: repeat(5, 1fr); gap: 12px; margin: 6px 0 18px 0;}
.stat {
    border: 1px solid rgba(128,128,128,.3); border-radius: 8px; padding: 12px 14px;
    background: rgba(128,128,128,.05);
}
.stat-l {font-size: .72rem; font-weight: 700; letter-spacing: .07em; text-transform: uppercase; opacity: .6;}
.stat-v {font-size: 1.35rem; font-weight: 700; margin-top: 3px; line-height: 1.25;}
.stat-s {font-size: .8rem; opacity: .6; margin-top: 2px;}
@media (max-width: 900px) {.stats {grid-template-columns: repeat(2, 1fr);}}
.box {
    border: 1px solid rgba(128,128,128,.3); border-radius: 8px;
    padding: 12px 16px; background: rgba(128,128,128,.05);
}
.ocr-text {white-space: pre-wrap; line-height: 1.6; font-size: .98rem;}
.tag {
    display: inline-block; padding: 3px 12px; margin: 2px 6px 2px 0; border-radius: 4px;
    border: 1px solid rgba(128,128,128,.4); background: rgba(128,128,128,.1); font-size: .92rem;
}
.tag small {opacity: .6; margin-left: 4px;}
.res {padding: 12px 0; border-bottom: 1px solid rgba(128,128,128,.25);}
.res:last-child {border-bottom: none;}
.res-head {display: flex; justify-content: space-between; gap: 12px; align-items: baseline;}
.res-title a {font-size: 1.05rem; font-weight: 600; text-decoration: none;}
.res-title a:hover {text-decoration: underline;}
.res-src {font-size: .78rem; opacity: .6; white-space: nowrap;}
.res-snip {margin-top: 3px; font-size: .93rem; line-height: 1.5; opacity: .85;}
.res-url {margin-top: 3px; font-size: .78rem; opacity: .55; word-break: break-all;}
.tbl {width: 100%; border-collapse: collapse; font-size: .92rem;}
.tbl th {
    text-align: left; font-size: .75rem; letter-spacing: .07em; text-transform: uppercase;
    opacity: .6; padding: 8px 10px; border-bottom: 1px solid rgba(128,128,128,.4);
}
.tbl td {padding: 9px 10px; border-bottom: 1px solid rgba(128,128,128,.2);}
.ok {color: #15803d; font-weight: 600;}
.warn {color: #b45309; font-weight: 600;}
.err {color: #b91c1c; font-weight: 600;}
.skip {opacity: .55; font-weight: 600;}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


def clean(text):
    """Giai ma roi escape de hien thi an toan trong HTML."""
    return html.escape(html.unescape(str(text or "")))


def timed(fn, *args):
    """Chay fn, tra ve (ket_qua, thoi_gian, loi)."""
    t0 = time.perf_counter()
    try:
        out = fn(*args)
        return out, time.perf_counter() - t0, ""
    except Exception as e:
        return None, time.perf_counter() - t0, f"{type(e).__name__}: {e}"


def stage(name, seconds, error, count, unit, skipped=False):
    if skipped:
        status, css, output = "Bỏ qua", "skip", "-"
    elif error:
        status, css, output = "Lỗi", "err", error
    elif count == 0:
        status, css, output = "Không có dữ liệu", "warn", f"0 {unit}"
    else:
        status, css, output = "Hoàn thành", "ok", f"{count} {unit}"
    return {"ten": name, "trang_thai": status, "css": css, "thoi_gian": seconds, "dau_ra": output}


@st.cache_data(show_spinner=False, max_entries=20)
def process(file_bytes, suffix):
    """Chay lan luot 3 buoc cua pipeline, do thoi gian tung buoc."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(file_bytes)
        path = tmp.name
    try:
        text, t_ocr, e_ocr = timed(pipeline.run_ocr, path)
    finally:
        os.remove(path)
    text = text or ""

    if e_ocr:
        kws, t_kw, e_kw = [], 0.0, ""
    else:
        kws, t_kw, e_kw = timed(pipeline.extract_keywords, text)
    kws = kws or []

    if e_ocr or e_kw:
        found, t_se, e_se = [], 0.0, ""
    else:
        found, t_se, e_se = timed(pipeline.search, kws)
    found = found or []

    stages = [
        stage("Nhận dạng chữ (OCR)", t_ocr, e_ocr, len(text.strip()), "ký tự"),
        stage("Rút từ khóa", t_kw, e_kw, len(kws), "từ khóa", skipped=bool(e_ocr)),
        stage("Tìm kiếm", t_se, e_se, len(found), "kết quả", skipped=bool(e_ocr or e_kw)),
    ]
    return {
        "ocr": text,
        "tu_khoa": kws,
        "ket_qua": found,
        "loi": e_ocr or e_kw or e_se,
        "cac_buoc": stages,
        "thoi_gian": t_ocr + t_kw + t_se,
    }


def image_info(data, name):
    info = {
        "Tên tệp": name,
        "Định dạng": os.path.splitext(name)[1].lstrip(".").upper() or "-",
        "Kích thước ảnh": "-",
        "Dung lượng": f"{len(data) / 1024:.0f} KB",
    }
    try:
        from PIL import Image

        im = Image.open(io.BytesIO(data))
        info["Kích thước ảnh"] = f"{im.width} × {im.height} px"
    except Exception:
        pass
    return info


def stat_card(label, value, sub=""):
    return (
        '<div class="stat">'
        f'<div class="stat-l">{label}</div>'
        f'<div class="stat-v">{value}</div>'
        f'<div class="stat-s">{sub}</div>'
        "</div>"
    )


# ---------------- Giao dien ----------------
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

data = uploaded.getvalue()
suffix = os.path.splitext(uploaded.name)[1] or ".jpg"
with st.spinner("Đang xử lý..."):
    result = process(data, suffix)

ocr_text = result["ocr"].strip()
keywords = result["tu_khoa"]
found = result["ket_qua"]
stages = result["cac_buoc"]
info = image_info(data, uploaded.name)
sources = sorted({urlparse(k.get("url", "") or "").netloc for k in found} - {""})

# ---- Thanh so lieu ----
cards = "".join(
    [
        stat_card("Ảnh đầu vào", clean(info["Kích thước ảnh"]), f'{clean(info["Định dạng"])} · {clean(info["Dung lượng"])}'),
        stat_card("Văn bản nhận dạng", f"{len(ocr_text)} ký tự", f"{len(ocr_text.split())} từ"),
        stat_card("Từ khóa", str(len(keywords)), "được chọn để tìm kiếm"),
        stat_card("Kết quả tìm kiếm", str(len(found)), clean(", ".join(sources)) or "-"),
        stat_card("Thời gian xử lý", f'{result["thoi_gian"]:.1f} giây', f'OCR {stages[0]["thoi_gian"]:.1f} giây'),
    ]
)
st.markdown(f'<div class="stats">{cards}</div>', unsafe_allow_html=True)

tab_result, tab_detail = st.tabs(["Kết quả", "Chi tiết xử lý"])

# ---- Tab ket qua ----
with tab_result:
    col_img, col_out = st.columns([1, 2], gap="large")

    with col_img:
        st.markdown('<div class="label">Ảnh đầu vào</div>', unsafe_allow_html=True)
        st.image(uploaded, use_container_width=True)

    with col_out:
        st.markdown('<div class="label">Văn bản nhận dạng</div>', unsafe_allow_html=True)
        if ocr_text:
            st.markdown(f'<div class="box ocr-text">{clean(ocr_text)}</div>', unsafe_allow_html=True)
        else:
            st.warning("Không nhận dạng được chữ trong ảnh.")

        st.markdown('<div class="label">Từ khóa</div>', unsafe_allow_html=True)
        if keywords:
            low = ocr_text.lower()
            tags = "".join(
                f'<span class="tag">{clean(k)}<small>×{low.count(str(k).lower())}</small></span>'
                for k in keywords
            )
            st.markdown(f'<div class="box">{tags}</div>', unsafe_allow_html=True)
            st.caption("Số bên cạnh mỗi từ khóa là số lần từ đó xuất hiện trong văn bản nhận dạng.")
        else:
            st.info("Không rút được từ khóa.")

        st.markdown('<div class="label">Kết quả tìm kiếm</div>', unsafe_allow_html=True)
        if found:
            items = ""
            for i, k in enumerate(found, 1):
                title = clean(k.get("title", "")) or "(không có tiêu đề)"
                url = k.get("url", "") or ""
                link = (
                    f'<a href="{html.escape(url, quote=True)}" target="_blank">{i}. {title}</a>'
                    if url
                    else f"{i}. {title}"
                )
                items += (
                    '<div class="res">'
                    f'<div class="res-head"><div class="res-title">{link}</div>'
                    f'<div class="res-src">{clean(urlparse(url).netloc)}</div></div>'
                    f'<div class="res-snip">{clean(k.get("snippet", ""))}</div>'
                    f'<div class="res-url">{clean(url)}</div>'
                    "</div>"
                )
            st.markdown(f'<div class="box">{items}</div>', unsafe_allow_html=True)
        else:
            st.info("Không có kết quả phù hợp.")

        if result["loi"]:
            st.error(f'Lỗi xử lý: {result["loi"]}')

        export = {
            "anh": uploaded.name,
            "van_ban_ocr": ocr_text,
            "tu_khoa": keywords,
            "ket_qua": found,
        }
        st.download_button(
            "Tải kết quả (JSON)",
            data=json.dumps(export, ensure_ascii=False, indent=2),
            file_name="ket_qua.json",
            mime="application/json",
        )

# ---- Tab chi tiet ----
with tab_detail:
    st.markdown('<div class="label">Các bước xử lý</div>', unsafe_allow_html=True)
    rows = "".join(
        "<tr>"
        f'<td>{i}</td><td>{clean(s["ten"])}</td>'
        f'<td class="{s["css"]}">{s["trang_thai"]}</td>'
        f'<td>{s["thoi_gian"]:.2f} giây</td><td>{clean(s["dau_ra"])}</td>'
        "</tr>"
        for i, s in enumerate(stages, 1)
    )
    st.markdown(
        '<table class="tbl"><thead><tr><th>#</th><th>Bước</th><th>Trạng thái</th>'
        f"<th>Thời gian</th><th>Đầu ra</th></tr></thead><tbody>{rows}</tbody></table>",
        unsafe_allow_html=True,
    )

    st.markdown('<div class="label">Thông tin ảnh</div>', unsafe_allow_html=True)
    rows = "".join(f"<tr><td>{clean(k)}</td><td>{clean(v)}</td></tr>" for k, v in info.items())
    st.markdown(
        f'<table class="tbl"><tbody>{rows}</tbody></table>',
        unsafe_allow_html=True,
    )

    st.markdown('<div class="label">Dữ liệu thô</div>', unsafe_allow_html=True)
    with st.expander("Xem dữ liệu JSON"):
        st.json(export)
