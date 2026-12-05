import json
import sys
import requests

HEADERS = {
    "User-Agent": "StudentProjectWikiSearch/1.0 (contact: student@example.com)"
}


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

    response = requests.get(url, params=params, headers=HEADERS, timeout=10)
    response.raise_for_status()
    data = response.json()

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


def _tim_vi_truoc_en_sau(truy_van: str, so_ket_qua: int = 3) -> list:
    """Thử vi.wikipedia trước; nếu rỗng thì sang en.wikipedia."""
    ket_qua = _goi_api_wiki(truy_van, "vi", so_ket_qua)
    if not ket_qua:
        ket_qua = _goi_api_wiki(truy_van, "en", so_ket_qua)
    return ket_qua


def _gop_khong_trung(danh_sach_goc: list, danh_sach_moi: list, gioi_han: int) -> list:
    """Bổ sung kết quả mới mà không bị trùng URL đã có."""
    da_co = {item["url"] for item in danh_sach_goc}
    for item in danh_sach_moi:
        if len(danh_sach_goc) >= gioi_han:
            break
        if item["url"] not in da_co:
            danh_sach_goc.append(item)
            da_co.add(item["url"])
    return danh_sach_goc


def search(keywords, so_ket_qua: int = 3) -> list:
    """
    Chiến lược truy vấn 2 tầng:
    1. Thử truy vấn đầy đủ (vi.wikipedia trước, rỗng thì sang en.wikipedia).
    2. Nếu chưa đủ 3 kết quả và có nhiều hơn 2 từ khóa -> thử lại với 2 từ đầu tiên để bù cho đủ.
    - Trả về [] khi rỗng hoặc gặp lỗi.
    """
    if not keywords:
        return []

    if isinstance(keywords, str):
        danh_sach_kw = [keywords.strip()] if keywords.strip() else []
    elif isinstance(keywords, (list, tuple)):
        danh_sach_kw = [str(k).strip() for k in keywords if str(k).strip()]
    else:
        return []

    if not danh_sach_kw:
        return []

    try:
        # Bước 1: Thử truy vấn đầy đủ trước
        truy_van_day_du = " ".join(danh_sach_kw)
        ket_qua = _tim_vi_truoc_en_sau(truy_van_day_du, so_ket_qua=so_ket_qua)

        # Bước 2: Nếu ít hơn 3 kết quả -> thử lại bằng truy vấn ngắn hơn (2 từ đầu)
        if len(ket_qua) < so_ket_qua and len(danh_sach_kw) > 2:
            truy_van_ngan = " ".join(danh_sach_kw[:2])
            ket_qua_bo_sung = _tim_vi_truoc_en_sau(truy_van_ngan, so_ket_qua=so_ket_qua)
            ket_qua = _gop_khong_trung(ket_qua, ket_qua_bo_sung, so_ket_qua)

        return ket_qua[:so_ket_qua]

    except (requests.RequestException, ValueError, KeyError):
        return []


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
