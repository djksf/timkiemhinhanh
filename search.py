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


_loi_mang: list[str] = []   # lỗi của lần search hiện tại
_so_lan_ok = 0              # số request thành công


def _goi_api_wiki(truy_van: str, ngon_ngu: str, limit: int) -> list:
    global _so_lan_ok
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
        _so_lan_ok += 1
    except (requests.RequestException, ValueError) as e:
        _loi_mang.append(f"{ngon_ngu}.wikipedia [{truy_van}]: {type(e).__name__}: {e}")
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
    # dự phòng: bỏ ngoặc kép (ngoặc kép làm Wikipedia khớp quá chặt)
    them(" ".join(kws))
    for k in kws[:3]:
        them(k)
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


def search_wiki(keywords, so_ket_qua: int = 3) -> list:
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

    global _so_lan_ok
    _loi_mang.clear()
    _so_lan_ok = 0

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
        if _loi_mang and _so_lan_ok == 0:
            # mọi request đều lỗi -> báo lỗi thật, đừng giả vờ "không có kết quả"
            raise RuntimeError("Không gọi được Wikipedia. " + _loi_mang[0])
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


# ---------------------------------------------------------------
# Tìm kiếm web chung (DuckDuckGo) - không cần API key
#   pip install ddgs
# ---------------------------------------------------------------
NGUON = "web"  # "web" = DuckDuckGo (dự phòng Wikipedia) | "wiki" = chỉ Wikipedia


def _ddg_text(truy_van: str, limit: int) -> list:
    try:
        from ddgs import DDGS
    except ImportError:
        from duckduckgo_search import DDGS  # tên thư viện cũ
    with DDGS() as d:
        try:  # engine DuckDuckGo thuần, tránh "auto" trộn nhiều nguồn dễ ra kết quả rác
            return list(d.text(truy_van, region="vn-vi", max_results=limit,
                               backend="duckduckgo"))
        except Exception:
            return list(d.text(truy_van, region="vn-vi", max_results=limit))


def search_web(keywords, so_ket_qua: int = 3) -> list:
    if isinstance(keywords, str):
        kws = [keywords.strip()] if keywords.strip() else []
    else:
        kws = [str(k).strip() for k in (keywords or []) if str(k).strip()]
    if not kws:
        return []

    truy_van = [" ".join(kws)]
    if len(kws) > 2:
        truy_van.append(" ".join(kws[:2]))

    gop, loi, ok = {}, [], 0
    for q in truy_van:
        try:
            for r in _ddg_text(q, so_ket_qua * 3):
                url = r.get("href", "")
                item = {
                    "title": r.get("title", ""),
                    "snippet": r.get("body", ""),
                    "url": url,
                }
                # bỏ kết quả không chứa bất kỳ từ khóa nào (vd "Time in United Kingdom")
                if url and url not in gop and _do_lien_quan(item, kws) >= 1:
                    gop[url] = item
            ok += 1
        except Exception as e:
            loi.append(f"{type(e).__name__}: {e}")
        if len(gop) >= so_ket_qua:
            break

    if not gop and loi and ok == 0:
        raise RuntimeError("Không gọi được DuckDuckGo. " + loi[0])
    return list(gop.values())[:so_ket_qua]


def search(keywords, so_ket_qua: int = 3) -> list:
    """Web chung trước; nếu lỗi hoặc rỗng thì dự phòng Wikipedia."""
    if NGUON == "wiki":
        return search_wiki(keywords, so_ket_qua)
    try:
        kq = search_web(keywords, so_ket_qua)
        if kq:
            return kq
    except Exception:
        pass
    return search_wiki(keywords, so_ket_qua)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        test_kw = sys.argv[1:]
    else:
        raw = input("Nhập từ khóa (cách nhau bởi dấu phẩy nếu nhiều từ): ")
        test_kw = [x.strip() for x in raw.split(",") if x.strip()]

    print("Các truy vấn sẽ thử:", _tao_cac_truy_van(test_kw))
    output = search(test_kw, so_ket_qua=3)
    for e in _loi_mang[:5]:
        print("LỖI:", e)
    with open("tim_kiem.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    print(f"Đã lưu {len(output)} kết quả vào tim_kiem.json")
