import json
import re
import sys
import requests

HEADERS = {
    "User-Agent": "StudentProjectWikiSearch/1.0 (contact: student@example.com)"
}

VIETNAMESE_CHARS = re.compile(
    r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]",
    re.IGNORECASE,
)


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
        # Đúng 3 key quy ước của nhóm: title, snippet, url
        danh_sach.append({
            "title": item.get("title", ""),
            "snippet": doan_trich,
            "url": f"https://{ngon_ngu}.wikipedia.org/?curid={page_id}",
        })
    return danh_sach


def _tim_theo_chuoi(truy_van: str, so_ket_qua: int = 3) -> list:
    thu_tu_ngon_ngu = ["vi", "en"] if VIETNAMESE_CHARS.search(truy_van) else ["en", "vi"]
    ket_qua = []
    for lang in thu_tu_ngon_ngu:
        can_them = so_ket_qua - len(ket_qua)
        if can_them <= 0:
            break
        ket_qua.extend(_goi_api_wiki(truy_van, lang, can_them))
    return ket_qua


def search(keywords, so_ket_qua: int = 3) -> list:
    """
    Hàm chuẩn cho pipeline.py gọi:
    - Nhận `keywords`: list các từ khóa (vd: ["trà sữa", "phúc long"]) hoặc str.
    - Trả về danh sách tối đa 3 dict, mỗi dict gồm: {"title", "snippet", "url"}.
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
        # Ưu tiên tìm theo tổ hợp các từ khóa rút trích được
        truy_van_gop = " ".join(danh_sach_kw)
        ket_qua = _tim_theo_chuoi(truy_van_gop, so_ket_qua=so_ket_qua)

        # Fallback: nếu ghép nhiều từ khóa quá dài không ra bài nào, thử tìm riêng từ khóa đầu tiên
        if not ket_qua and len(danh_sach_kw) > 1:
            ket_qua = _tim_theo_chuoi(danh_sach_kw[0], so_ket_qua=so_ket_qua)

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