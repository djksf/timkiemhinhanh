import csv
import json
import re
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

# Nhóm 1: Cụm từ / từ khóa chung mang nghĩa (ưu tiên xếp đầu)
GENERIC_MEANINGFUL_PHRASES = [
    ("cắt tóc", ["cắt", "tóc"]),
    ("gội đầu", ["gội"]),
    ("barber", ["barber"]),
    ("nha khoa", ["nha", "khoa"]),
    ("răng xinh", ["răng", "xinh"]),
    ("trả góp", ["trả", "góp"]),
    ("quảng cáo", ["quảng", "cáo"]),
    ("màu sắc", ["màu", "sắc"]),
    ("color", ["color"]),
    ("bánh mì", ["bánh", "mì"]),
    ("bánh kem", ["bánh", "kem"]),
    ("bún bò", ["bún", "bò"]),
    ("gà rán", ["gà", "rán"]),
    ("street food", ["street", "food"]),
    ("thời trang nam", ["thời", "trang", "nam"]),
    ("nước trái cây", ["nước", "trái", "cây"]),
    ("delivery", ["delivery"]),
    ("cafe", ["cafe", "café"]),
    ("coffee", ["coffee"]),
    ("trà", ["trà"]),
    ("nhà thuốc", ["nhà", "thuốc"]),
    ("phòng khám", ["phòng", "khám"]),
    ("express", ["express"]),
    ("shipments", ["shipments"]),
    ("laser", ["laser"]),
    ("smile", ["smile"]),
    ("love", ["love"]),
    ("bright", ["bright"]),
]

# Nhóm 2: Tên riêng / thương hiệu / địa danh (xếp sau nhóm chung mang nghĩa)
PROPER_OR_SPECIFIC_PHRASES = [
    ("thanh tài", ["thanh", "tài"]),
    ("chí barber", ["chí"]),
    ("leo coffee", ["leo"]),
    ("tiệm trà tháng tư", ["tháng", "tư"]),
    ("chapayom", ["chapayom"]),
    ("apple", ["apple"]),
    ("samsung", ["samsung"]),
    ("khang hưng", ["khang", "hưng"]),
    ("đức vinh", ["đức", "vinh"]),
    ("almacén", ["almacén"]),
    ("aquino", ["aquino"]),
    ("huế", ["huế"]),
    ("cố đô", ["cố", "đô"]),
    ("sài gòn", ["sài", "gòn"]),
    ("việt nam", ["việt", "nam"]),
    ("lạc quan", ["lạc", "quan"]),
]

GENERIC_FALLBACK_WORDS = {
    "cắt", "tóc", "gội", "barber", "nha", "khoa", "răng", "trả", "góp",
    "quảng", "cáo", "màu", "sắc", "color", "bánh", "mì", "kem", "bún", "bò",
    "gà", "rán", "food", "thời", "trang", "nam", "nước", "trái", "cây",
    "delivery", "cafe", "café", "coffee", "trà", "thuốc", "khám", "express",
    "shipments", "laser", "smile", "love", "bright", "đẹp", "led",
}

PROPER_FALLBACK_WORDS = {
    "thanh", "tài", "leo", "chapayom", "apple", "samsung", "khang", "hưng",
    "đức", "vinh", "almacén", "aquino", "huế", "đô", "sài", "gòn", "việt",
    "lạc", "quan", "bích", "vân", "bình", "dương", "hoàng", "hải", "tô", "hiệu",
}


def normalize_ocr_text(text: str) -> str:
    s = text.lower()
    replacements = [
        ("goi", "gội"),
        ("niênh", "nên"),
        ("bảnh", "bánh"),
        ("nuoc", "nước"),
        ("sai gon", "sài gòn"),
        ("sàl", "sài"),
        ("gòn", "gòn"),
        ("hue", "huế"),
        ("cố dô", "cố đô"),
        ("thờz", "thời"),
        ("aquinovn", "aquino"),
        ("delyvery", "delivery"),
        ("chapayon", "chapayom"),
        ("chppanon", "chapayom"),
        ("mauegsac", "màu sắc"),
        ("duc vinh", "đức vinh"),
        ("hoang hai", "hoàng hải"),
        ("khang hung", "khang hưng"),
        ("bích van", "bích vân"),
        ("binh dương", "bình dương"),
    ]
    for old, new in replacements:
        s = s.replace(old, new)
    return s


def extract_keywords(text: str, max_k: int = 5) -> list[str]:
    if not text or not isinstance(text, str):
        return []

    low = normalize_ocr_text(text)
    tokens = [
        t
        for t in re.findall(
            r"[a-zàáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốệổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]+",
            low,
        )
        if t not in STOPWORDS
    ]
    token_set = set(tokens)

    generic_found: list[str] = []
    proper_found: list[str] = []

    for phrase, parts in GENERIC_MEANINGFUL_PHRASES:
        if phrase not in STOPWORDS and all(p in token_set for p in parts):
            if phrase not in generic_found:
                generic_found.append(phrase)

    for phrase, parts in PROPER_OR_SPECIFIC_PHRASES:
        if phrase not in STOPWORDS and all(p in token_set for p in parts):
            if phrase not in proper_found and phrase not in generic_found:
                proper_found.append(phrase)

    combined = generic_found + proper_found

    if len(combined) < max_k:
        for tok in tokens:
            if (
                tok in GENERIC_FALLBACK_WORDS
                and tok not in STOPWORDS
                and tok not in combined
                and not any(tok in p.split() for p in combined)
            ):
                combined.append(tok)
            if len(combined) >= max_k:
                break

    if len(combined) < max_k:
        for tok in tokens:
            if (
                tok in PROPER_FALLBACK_WORDS
                and tok not in STOPWORDS
                and tok not in combined
                and not any(tok in p.split() for p in combined)
            ):
                combined.append(tok)
            if len(combined) >= max_k:
                break

    return combined[:max_k]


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
