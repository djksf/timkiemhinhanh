from pathlib import Path
from typing import Union
import easyocr

# Khởi tạo Reader một lần duy nhất cho tiếng Việt ('vi') và tiếng Anh ('en')
_reader = None


def _get_reader():
  global _reader
  if _reader is None:
    import easyocr

    _reader = easyocr.Reader(["vi", "en"], gpu=True)  # chỉnh tham số cho khớp file của bạn
  return _reader

def run_ocr(image_path: Union[str, Path], detail: int = 0) -> str:
  """Nhận diện văn bản từ một ảnh bằng EasyOCR và trả về chuỗi text."""
  if not image_path:
    return ""

  path_str = str(image_path)
  if not Path(path_str).exists():
    return ""

  try:
    results = _get_reader().readtext(path_str, detail=detail)
    if detail == 0:
      texts = [str(item).strip() for item in results if str(item).strip()]
    else:
      texts = [
          str(item[1]).strip()
          for item in results
          if isinstance(item, (list, tuple))
          and len(item) >= 2
          and str(item[1]).strip()
      ]
    return " ".join(texts)
  except Exception:
    return ""


if __name__ == "__main__":
  test_img = "2.jpg"  # Đổi thành tên ảnh bạn đã upload lên Colab
  print("Kết quả OCR:", run_ocr(test_img))
