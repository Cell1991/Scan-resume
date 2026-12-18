"""Download Tesseract language models used by the OCR fallback.

PyMuPDF ships its own Tesseract engine, so only the *.traineddata files are needed
(no system Tesseract install). Usage, from apps/api:

    python scripts/download_tessdata.py            # -> ./tessdata
    python scripts/download_tessdata.py /some/dir
"""

from pathlib import Path
import sys
import urllib.request

LANGS = ("tha", "eng")
BASE_URL = "https://github.com/tesseract-ocr/tessdata_fast/raw/main/{lang}.traineddata"


def main() -> None:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "tessdata"
    target.mkdir(parents=True, exist_ok=True)
    for lang in LANGS:
        dest = target / f"{lang}.traineddata"
        if dest.exists() and dest.stat().st_size > 0:
            print(f"skip {dest} (exists)")
            continue
        print(f"downloading {lang} -> {dest}")
        tmp = dest.with_suffix(".part")
        urllib.request.urlretrieve(BASE_URL.format(lang=lang), tmp)
        tmp.replace(dest)
    print("done")


if __name__ == "__main__":
    main()
