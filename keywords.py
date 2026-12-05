import csv
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path


DEFAULT_STOPWORDS = {
    "shop", "và", "của", "là", "các", "cho", "với", "tại", "ở", "đến", "để",
    "từ", "những", "một", "có", "được", "hay", "hoặc", "nhưng", "khi", "về",
    "theo", "này", "đó", "kia", "chuyên", "nhận", "làm", "loại", "các loại",
    "quý khách", "kính chào", "hotline", "đt", "dt", "sdt", "sđt", "đc", "dc",
    "address", "add", "web", "website", "www", "http", "https", "com", "comn",
    "vn", "the", "best", "for", "all", "your", "in", "on", "to", "a", "an",
    "and", "or", "of", "by", "call", "ngày", "ngay", "tháng", "năm",
    "chi nhánh", "nhánh", "đại dịch", "quyết thắng", "tặng", "khai",
    "tel", "phone", "mobile", "email", "mail", "fb", "facebook", "zalo",
    "open", "close", "đường", "phường", "quận", "số", "tphcm", "hcm",
}


def load_stopwords(filepath: str = "stopwords.txt") -> set[str]:
    words = set(DEFAULT_STOPWORDS)
    path = Path(__file__).resolve().parent / filepath
    if path.exists():
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                w = line.strip().lower()
                if w:
                    words.add(w)
    return words


STOPWORDS = load_stopwords()
MULTIWORD_STOP = [tuple(w.split()) for w in STOPWORDS if " " in w]

# Âm tiết tiếng Việt hợp lệ (đã bỏ dấu): phụ âm đầu + nguyên âm + phụ âm cuối
SYLLABLE_RE = re.compile(
    r"^(ngh|ng|nh|ch|gh|gi|kh|ph|qu|th|tr|[bcdghklmnpqrstvx])?[aeiouy]+(ng|nh|ch|c|m|n|p|t)?$"
)

# Cụm từ mang nghĩa (chỉ dùng để THƯỞNG ĐIỂM / ghép cụm, không còn là điều kiện bắt buộc)
KNOWN_PHRASES = [
    ("cắt tóc", ["cắt", "tóc"]), ("gội đầu", ["gội"]), ("nha khoa", ["nha", "khoa"]),
    ("trả góp", ["trả", "góp"]), ("quảng cáo", ["quảng", "cáo"]),
    ("màu sắc", ["màu", "sắc"]), ("bánh mì", ["bánh", "mì"]),
    ("bánh kem", ["bánh", "kem"]), ("bún bò", ["bún", "bò"]),
    ("gà rán", ["gà", "rán"]), ("street food", ["street", "food"]),
    ("thời trang nam", ["thời", "trang", "nam"]),
    ("nước trái cây", ["nước", "trái", "cây"]),
    ("nhà thuốc", ["nhà", "thuốc"]), ("phòng khám", ["phòng", "khám"]),
    ("thanh tài", ["thanh", "tài"]), ("khang hưng", ["khang", "hưng"]),
    ("đức vinh", ["đức", "vinh"]), ("cố đô", ["cố", "đô"]),
    ("sài gòn", ["sài", "gòn"]), ("việt nam", ["việt", "nam"]),
    ("lạc quan", ["lạc", "quan"]),
]

# Từ chung chung (ít giá trị khi tìm Wikipedia) -> bị trừ điểm nhẹ
GENERIC_WORDS = {
    "cắt", "tóc", "gội", "nha", "khoa", "răng", "trả", "góp", "quảng", "cáo",
    "màu", "sắc", "bánh", "mì", "kem", "bún", "bò", "gà", "rán", "food",
    "thời", "trang", "nam", "nữ", "nước", "trái", "cây", "delivery", "cafe",
    "café", "coffee", "trà", "thuốc", "khám", "express", "shipments", "laser",
    "smile", "love", "bright", "đẹp", "led", "barber", "color", "new", "hot",
    "sale", "big", "good", "service", "store", "market", "center", "group",
}

VOWELS = set("aeiouy")
MIN_SCORE = 1.0   # dưới ngưỡng này coi là rác OCR, thà ít từ khóa còn hơn từ khóa sai

OCR_FIXES = [
    ("goi", "gội"), ("niênh", "nên"), ("bảnh", "bánh"), ("nuoc", "nước"),
    ("sai gon", "sài gòn"), ("sàl", "sài"), ("hue", "huế"), ("cố dô", "cố đô"),
    ("thờz", "thời"), ("aquinovn", "aquino"), ("delyvery", "delivery"),
    ("chapayon", "chapayom"), ("chppanon", "chapayom"), ("mauegsac", "màu sắc"),
    ("duc vinh", "đức vinh"), ("hoang hai", "hoàng hải"),
    ("khang hung", "khang hưng"), ("bích van", "bích vân"),
    ("binh dương", "bình dương"), ("thanhtai", "thanh tài"), ("thanhtài", "thanh tài"),
]


def strip_accents(s: str) -> str:
    s = s.replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFD", s)
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def normalize_ocr_text(text: str) -> str:
    s = unicodedata.normalize("NFC", text).lower()
    # OCR hay nhầm chữ O thành số 0 giữa các chữ cái ("G0I" -> "goi")
    s = re.sub(r"(?<=[^\W\d_])0(?=[^\W\d_])", "o", s)
    # Sửa lỗi OCR theo TỪ NGUYÊN VẸN, tránh thay nhầm giữa chữ (vd "goi" trong "goiy")
    for old, new in OCR_FIXES:
        s = re.sub(rf"(?<!\w){re.escape(old)}(?!\w)", new, s)
    return s


def _is_noise(tok: str) -> bool:
    plain = strip_accents(tok)
    if len(tok) < 2:
        return True
    if not (set(plain) & VOWELS):          # không có nguyên âm -> rác OCR
        return True
    if len(set(plain)) == 1:               # "aaaa", "llll"
        return True
    if len(tok) > 18:                      # dính chữ quá dài
        return True
    return False


def tokenize(text: str) -> list[str]:
    low = normalize_ocr_text(text)
    raw = re.findall(r"[^\W\d_]+", low, flags=re.UNICODE)

    # bỏ các cụm stopword nhiều từ (vd "quyết thắng", "đại dịch")
    out, i = [], 0
    while i < len(raw):
        for ph in MULTIWORD_STOP:
            if tuple(raw[i:i + len(ph)]) == ph:
                i += len(ph)
                break
        else:
            out.append(raw[i])
            i += 1
    return [t for t in out if t not in STOPWORDS and not _is_noise(t)]


def _shape(w: str) -> str:
    if w.isupper():
        return "upper"
    if w.istitle():
        return "title"
    if w.islower():
        return "lower"
    return "mixed"


def _case_shapes(text: str) -> tuple[dict[str, str], str | None]:
    """Kiểu chữ (HOA/Hoa/thường) của từng từ và kiểu chiếm đa số trong văn bản."""
    words = re.findall(r"[^\W\d_]+", unicodedata.normalize("NFC", text))
    shapes: dict[str, str] = {}
    for w in words:
        shapes.setdefault(w.lower(), _shape(w))
    if not words:
        return shapes, None
    top, cnt = Counter(_shape(w) for w in words).most_common(1)[0]
    return shapes, (top if cnt / len(words) >= 0.5 else None)


def _score_tokens(tokens, shapes=None, dominant=None) -> dict[str, float]:
    freq = Counter(tokens)
    first_pos = {}
    for i, t in enumerate(tokens):
        first_pos.setdefault(t, i)

    n = max(len(tokens), 1)
    scores = {}
    for t, c in freq.items():
        s = min(len(t), 8) * 0.5          # từ dài thường mang nghĩa hơn
        s += (c - 1) * 1.0                 # lặp lại nhiều lần -> quan trọng
        s += (1 - first_pos[t] / n) * 1.0  # xuất hiện sớm (thường là tên/biển hiệu)
        if len(t) == 2:
            s -= 1.5
        if t in GENERIC_WORDS:
            s -= 1.0                       # từ chung chung ít phân biệt được thực thể
        if any(ord(ch) > 127 for ch in t):
            s += 0.3                       # có dấu -> nhiều khả năng OCR đúng
        if SYLLABLE_RE.match(strip_accents(t)):
            s += 1.5                       # giống âm tiết tiếng Việt hợp lệ
        elif len(t) >= 6 and not any(ord(ch) > 127 for ch in t):
            s -= 1.0                       # dài, không dấu, không giống từ -> nghi rác OCR
        # OCR rác thường lệch kiểu chữ so với phần còn lại (vd "Uolovc" giữa chữ IN HOA)
        if shapes and dominant and shapes.get(t) not in (None, dominant):
            s -= 3.0
        scores[t] = s
    return scores


def extract_keywords(text: str, max_k: int = 5) -> list[str]:
    if not text or not isinstance(text, str):
        return []

    tokens = tokenize(text)
    if not tokens:
        return []
    token_set = set(tokens)

    # 1) Cụm từ đã biết (cụm xuất hiện đủ các phần trong văn bản)
    phrases = []
    for phrase, parts in KNOWN_PHRASES:
        if phrase not in STOPWORDS and all(p in token_set for p in parts):
            phrases.append(phrase)

    used = {w for p in phrases for w in p.split()}

    # 2) Các từ đơn còn lại, xếp theo điểm
    shapes, dominant = _case_shapes(text)
    scores = _score_tokens(tokens, shapes, dominant)
    singles = sorted(
        (t for t in scores if t not in used and scores[t] >= MIN_SCORE),
        key=lambda t: (-scores[t], tokens.index(t)),
    )

    result: list[str] = []
    seen_plain: set[str] = set()
    for kw in phrases + singles:
        plain = strip_accents(kw)
        if plain in seen_plain:            # "cafe" vs "café"
            continue
        seen_plain.add(plain)
        result.append(kw)
        if len(result) >= max_k:
            break
    return result


# pipeline.py import tên này
def extract_keywords_general(text: str, max_k: int = 5) -> list[str]:
    return extract_keywords(text, max_k=max_k)


def read_raw_txt(raw_path: str = "raw.txt", target_rows: int = 30) -> list[str]:
    p = Path(raw_path)
    if not p.exists():
        raise FileNotFoundError(f"Không tìm thấy file: {p.resolve()}")

    lines = p.read_text(encoding="utf-8").splitlines()
    if lines and lines[0].strip().lower() in {"kết quả", "ket qua", "result"}:
        lines = lines[1:]

    rows = [line.rstrip("\r\n") for line in lines[:target_rows]]
    while len(rows) < target_rows:
        rows.append("")
    return rows


def run_from_raw_txt(
    raw_path: str = "raw.txt",
    csv_out: str = "ket_qua_30_dong.csv",
    json_out: str = "ket_qua_30_dong.json",
    max_k: int = 5,
) -> list[dict]:
    rows_30 = read_raw_txt(raw_path=raw_path, target_rows=30)

    records: list[dict] = []
    for idx, raw_text in enumerate(rows_30, start=1):
        kws = extract_keywords(raw_text, max_k=max_k)
        records.append({
            "stt": idx,
            "noi_dung_raw": raw_text,
            "tu_khoa_co_nghia": ", ".join(kws),
            "danh_sach_tu_khoa": kws,
        })

    with Path(csv_out).open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f, fieldnames=["stt", "noi_dung_raw", "tu_khoa_co_nghia"]
        )
        writer.writeheader()
        for r in records:
            writer.writerow({
                "stt": r["stt"],
                "noi_dung_raw": r["noi_dung_raw"],
                "tu_khoa_co_nghia": r["tu_khoa_co_nghia"],
            })

    with Path(json_out).open("w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    return records


if __name__ == "__main__":
    base_dir = Path(__file__).resolve().parent
    raw_file = base_dir / "raw.txt"
    if raw_file.exists():
        results = run_from_raw_txt(
            raw_path=str(raw_file),
            csv_out=str(base_dir / "ket_qua_30_dong.csv"),
            json_out=str(base_dir / "ket_qua_30_dong.json"),
            max_k=5,
        )
        for r in results:
            print(f"Hàng {r['stt']:02d}: {r['tu_khoa_co_nghia']}")
    else:
        print(extract_keywords("IV SP CẮT Goi TÓC Ga NAM THANHTAI BARBER SHOP"))
        print(extract_keywords("Chùa Thiên Mụ Huế cố đô Việt Nam xzq 0909123456"))
