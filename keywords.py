import json
import sys
import unicodedata

import requests

HEADERS = {
    "User-Agent": "StudentProjectWikiSearch/1.0 (contact: student@example.com)"
}

_session = requests.Session()
_session.headers.update(HEADERS)


def _bo_dau(s: str) -> str:
    s = s.lower().replace("đ", "d")
    s = unicodedata.normalize("NFD", s)
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _goi_api_wiki(truy_van: str, ngon_ngu: str, limit: int) -> list:
    url = f"https://{ngon_ngu}.wikipedia.org/w/api.php"
    params = {
        "action": "query",
        "list": "search",
        "srsearch": truy_van,
        "srlimit": limit,
        "format": "json",
        "utf8": 1,
    }
    try:
        response = _session.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
    except (requests.RequestException, ValueError):
        return []

    danh_sach = []
    for item in data.get("query", {}).get("search", []):
        page_id = item.get("pageid")
        doan_trich = (
            item.get("snippet", "")
            .replace('<span class="searchmatch">', "")
            .replace("</span>", "")
        )
        danh_sach.append({
            "title": item.get("title", ""),
            "snippet": doan_trich,
            "url": f"https://{ngon_ngu}.wikipedia.org/?curid={page_id}",
        })
    return danh_sach


def _tim_vi_truoc_en_sau(truy_van: str, limit: int) -> list:
    ket_qua = _goi_api_wiki(truy_van, "vi", limit)
    if len(ket_qua) < limit:
        ket_qua += _goi_api_wiki(truy_van, "en", limit - len(ket_qua))
    return ket_qua


def _dang_cum(kw: str) -> str:
    """Từ khóa nhiều từ (vd 'cắt tóc') đặt trong ngoặc kép để Wikipedia khớp nguyên cụm."""
    return f'"{kw}"' if " " in kw else kw


def _tao_cac_truy_van(kws: list[str]) -> list[str]:
    """Từ cụ thể -> tổng quát: đủ từ khóa, rồi bớt dần, rồi từng từ khóa riêng lẻ."""
    ds = []

    def them(q):
        if q and q not in ds:
            ds.append(q)

    them(" ".join(_dang_cum(k) for k in kws))
    for n in (3, 2):
        if len(kws) > n:
            them(" ".join(_dang_cum(k) for k in kws[:n]))
    for k in kws[:3]:
        them(_dang_cum(k))
    return ds


def _do_lien_quan(item: dict, kws: list[str]) -> float:
    """Chấm điểm: từ khóa xuất hiện trong tiêu đề (x3) hoặc đoạn trích (x1), không phân biệt dấu."""
    tieu_de = _bo_dau(item["title"])
    doan = _bo_dau(item["snippet"])
    diem = 0.0
    for k in kws:
        kk = _bo_dau(k)
        parts = kk.split()
        if kk in tieu_de:
            diem += 3
        elif kk in doan:
            diem += 1
        else:
            # khớp một phần với cụm nhiều từ
            diem += 0.5 * sum(1 for p in parts if len(p) > 2 and p in tieu_de)
    return diem


def search(keywords, so_ket_qua: int = 3) -> list:
    """
    Tìm Wikipedia (vi trước, en sau) bằng nhiều biến thể truy vấn,
    gộp kết quả, loại trùng, rồi xếp theo độ liên quan với từ khóa.
    Trả về [] khi rỗng hoặc lỗi.
    """
    if not keywords:
        return []
    if isinstance(keywords, str):
        kws = [keywords.strip()] if keywords.strip() else []
    elif isinstance(keywords, (list, tuple)):
        kws = [str(k).strip() for k in keywords if str(k).strip()]
    else:
        return []
    if not kws:
        return []

    gop: dict[str, dict] = {}   # url -> item
    thu_tu: dict[str, int] = {}  # url -> thứ tự gặp đầu tiên

    for q in _tao_cac_truy_van(kws):
        for item in _tim_vi_truoc_en_sau(q, so_ket_qua):
            if item["url"] not in gop:
                thu_tu[item["url"]] = len(thu_tu)
                gop[item["url"]] = item
        # đủ ứng viên liên quan thì dừng sớm để đỡ tốn request
        lien_quan = [i for i in gop.values() if _do_lien_quan(i, kws) > 0]
        if len(lien_quan) >= so_ket_qua * 2:
            break

    if not gop:
        return []

    xep = sorted(
        gop.values(),
        key=lambda i: (-_do_lien_quan(i, kws), thu_tu[i["url"]]),
    )
    # bỏ kết quả hoàn toàn không liên quan nếu còn đủ kết quả khác
    co_lien_quan = [i for i in xep if _do_lien_quan(i, kws) > 0]
    if len(co_lien_quan) >= so_ket_qua:
        xep = co_lien_quan
    return xep[:so_ket_qua]


if __name__ == "__main__":
    if len(sys.argv) > 1:
        test_kw = sys.argv[1:]
    else:
        raw = input("Nhập từ khóa (cách nhau bởi dấu phẩy nếu nhiều từ): ")
        test_kw = [x.strip() for x in raw.split(",") if x.strip()]

    output = search(test_kw, so_ket_qua=3)
    with open("tim_kiem.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"Đã lưu {len(output)} kết quả vào tim_kiem.json")
