import csv
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path


DEFAULT_STOPWORDS = {
    "và", "của", "là", "các", "cho", "với", "tại", "ở", "đến", "để", "từ",
    "những", "một", "có", "được", "hay", "hoặc", "nhưng", "khi", "về", "theo",
    "này", "đó", "kia", "chuyên", "nhận", "làm", "loại", "các loại",
    "quý khách", "kính chào", "hotline", "đt", "dt", "sdt", "sđt",
    "đc", "dc", "address", "add", "web", "website", "www", "http", "https",
    "com", "vn", "the", "best", "for", "all", "your", "in", "on", "to",
    "a", "an", "and", "or", "of", "by", "call",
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


def is_clean_word(word: str) -> bool:
    w = word.strip().lower()
    if not w or w in STOPWORDS or len(w) < 2:
        return False
    if w.isdigit() or re.search(r"\d", w):
        return False

    ascii_w = unicodedata.normalize("NFKD", w).encode("ascii", "ignore").decode("ascii")
    if len(ascii_w) > 12:
        return False

    if ascii_w.isalpha() and len(ascii_w) >= 3:
        if not any(c in "aeiouy" for c in ascii_w):
            return False
        if re.search(r"[^aeiouy]{4,}", ascii_w):
            return False
        if re.search(r"[aeiouy]{3,}", ascii_w):
            return False

    return True


def extract_keywords_general(text: str, max_k: int = 5) -> list[str]:
    if not text or not isinstance(text, str):
        return []

    s = text.lower().strip()
    if not s:
        return []

    s = re.sub(r"https?://\S+|www\.\S+|\S+@\S+", " ", s)
    s = re.sub(r"\b\d[\d\.\-\s]{4,}\d\b", " ", s)
    tokens = re.findall(
        r"[a-zàáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốệổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]+",
        s,
    )

    valid_tokens = [t for t in tokens if is_clean_word(t)]
    if not valid_tokens:
        return []

    # Tạo cụm 2 từ liền kề nếu cả 2 từ đều sạch và cụm không nằm trong stopwords
    bigrams = []
    for i in range(len(valid_tokens) - 1):
        bg = f"{valid_tokens[i]} {valid_tokens[i + 1]}"
        if bg not in STOPWORDS:
            bigrams.append(bg)

    bg_counts = Counter(bigrams)
    word_counts = Counter(valid_tokens)

    # Ưu tiên cụm 2 từ xuất hiện >= 2 lần, sau đó tới từ đơn tần suất cao / độ dài vừa phải
    ranked_bigrams = [bg for bg, cnt in bg_counts.most_common() if cnt >= 2]
    ranked_words = [
        w for w, _ in sorted(
            word_counts.items(),
            key=lambda x: (-x[1], -len(x[0])),
        )
    ]

    result: list[str] = []
    for item in ranked_bigrams + ranked_words:
        if item not in result:
            result.append(item)
        if len(result) >= max_k:
            break

    return result[:max_k]


def run_on_txt(
    input_path: str = "raw.txt",
    csv_out: str = "ket_qua_30_dong.csv",
    json_out: str = "ket_qua_30_dong.json",
    target_rows: int = 30,
    max_k: int = 5,
) -> list[dict]:
    p = Path(input_path)
    if not p.exists():
        raise FileNotFoundError(f"Không tìm thấy file: {p.resolve()}")

    lines = p.read_text(encoding="utf-8").splitlines()
    if lines and lines[0].strip().lower() in {"kết quả", "ket qua", "result"}:
        lines = lines[1:]

    rows = [line.rstrip("\r\n") for line in lines[:target_rows]]
    while len(rows) < target_rows:
        rows.append("")

    records = []
    for idx, raw_text in enumerate(rows, start=1):
        kws = extract_keywords_general(raw_text, max_k=max_k)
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
    results = run_on_txt("raw.txt", target_rows=30, max_k=5)
    for r in results:
        print(f"Hàng {r['stt']:02d}: {r['tu_khoa_co_nghia']}")
