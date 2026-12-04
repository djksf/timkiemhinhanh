"""
pipeline.py - Noi 3 buoc: anh -> OCR -> rut tu khoa -> tim kiem.

Cach chay (dat file nay cung thu muc voi ocr.py, keywords.py, search.py):
    python pipeline.py anh_test/anh01.jpg     # chay 1 anh, in ket qua ra man hinh
    python pipeline.py anh_test               # chay ca thu muc, luu vao ket_qua/
    python pipeline.py                        # mac dinh: chay thu muc anh_test

Yeu cau 3 ham (moi nguoi viet 1 ham):
    ocr.py       : run_ocr(image_path)        -> str
    keywords.py  : extract_keywords(text)     -> list[str]  (3-5 tu)
    search.py    : search(keywords)           -> list[dict] (moi dict co title, snippet, url)
"""

import csv
import json
import os
import sys

from ocr import run_ocr
from keywords import extract_keywords_general as extract_keywords
from search import search

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".webp")


def run_pipeline(image_path):
    """Chay tu anh den ket qua cho 1 anh. Loi o buoc nao thi ghi vao 'loi', khong lam dung chuong trinh."""
    out = {
        "anh": os.path.basename(image_path),
        "ocr": "",
        "tu_khoa": [],
        "ket_qua": [],
        "loi": "",
    }
    try:
        out["ocr"] = run_ocr(image_path) or ""
        out["tu_khoa"] = extract_keywords(out["ocr"]) or []
        out["ket_qua"] = search(out["tu_khoa"]) or []
    except Exception as e:  # giu lai loi de TV nao do kiem tra sau
        out["loi"] = f"{type(e).__name__}: {e}"
    return out


def print_result(r):
    print("Anh:     ", r["anh"])
    print("OCR:     ", r["ocr"].replace("\n", " ")[:300])
    print("Tu khoa: ", r["tu_khoa"])
    print("Ket qua:")
    if not r["ket_qua"]:
        print("   (khong co ket qua)")
    for i, k in enumerate(r["ket_qua"], 1):
        print(f"   {i}. {k.get('title', '')}")
        print(f"      {k.get('snippet', '')}")
        print(f"      {k.get('url', '')}")
    if r["loi"]:
        print("LOI:     ", r["loi"])
    print("-" * 60)


def run_folder(folder="anh_test", out_dir="ket_qua"):
    """Chay ca thu muc anh va luu cac file ket qua."""
    os.makedirs(out_dir, exist_ok=True)
    files = sorted(f for f in os.listdir(folder) if f.lower().endswith(IMAGE_EXTS))
    if not files:
        print(f"Khong tim thay anh trong thu muc '{folder}'")
        return []

    results = []
    for i, name in enumerate(files, 1):
        print(f"[{i}/{len(files)}] {name}")
        r = run_pipeline(os.path.join(folder, name))
        results.append(r)
        if r["loi"]:
            print("   LOI:", r["loi"])

    # utf-8-sig de mo bang Excel khong bi loi dau tieng Viet
    with open(os.path.join(out_dir, "ocr.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["ten_anh", "van_ban_ocr"])
        for r in results:
            w.writerow([r["anh"], r["ocr"]])

    with open(os.path.join(out_dir, "tu_khoa.csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["ten_anh", "tu_khoa"])
        for r in results:
            w.writerow([r["anh"], ", ".join(r["tu_khoa"])])

    with open(os.path.join(out_dir, "tim_kiem.json"), "w", encoding="utf-8") as f:
        json.dump(
            {r["anh"]: r["ket_qua"] for r in results}, f, ensure_ascii=False, indent=2
        )

    # file day du de TV5 dung cho bang HTML
    with open(os.path.join(out_dir, "ket_qua_day_du.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    n_loi = sum(1 for r in results if r["loi"])
    print(f"\nXong {len(results)} anh, {n_loi} anh bi loi. Ket qua nam trong '{out_dir}/'.")
    return results


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "anh_test"
    if os.path.isdir(target):
        run_folder(target)
    else:
        print_result(run_pipeline(target))
