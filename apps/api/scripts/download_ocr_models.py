"""Download PP-OCRv5 ONNX models used by the high-accuracy neural OCR engine.

Models (from PaddleOCR PP-OCRv5 converted to ONNX on Hugging Face `monkt/paddleocr-onnx`):
- det.onnx      : PP-OCRv5_server_det (high-recall text detection for dark sidebars, small text, badges)
- th_rec.onnx   : th_PP-OCRv5_mobile_rec + th_dict.txt (Thai + English + numbers)
- en_rec.onnx   : en_PP-OCRv5_mobile_rec + en_dict.txt (English verifier for emails/URLs/tech terms)
- doc_ori.onnx  : PP-LCNet_x1_0_doc_ori (0/90/180/270 document orientation)
- line_ori.onnx : PP-LCNet_x1_0_textline_ori (0/180 text-line orientation)

Usage, from apps/api:
    python scripts/download_ocr_models.py            # -> ./models/ocr
    python scripts/download_ocr_models.py /some/dir
"""

from pathlib import Path
import shutil
import sys
import urllib.request

HF_REPO = "monkt/paddleocr-onnx"
HF_RAW_BASE = f"https://huggingface.co/{HF_REPO}/resolve/main/"

MODEL_FILES: dict[str, str] = {
    "det.onnx": "detection/v5/det.onnx",
    "th_rec.onnx": "languages/thai/rec.onnx",
    "th_dict.txt": "languages/thai/dict.txt",
    "en_rec.onnx": "languages/english/rec.onnx",
    "en_dict.txt": "languages/english/dict.txt",
    "doc_ori.onnx": "preprocessing/doc-orientation/PP-LCNet_x1_0_doc_ori.onnx",
    "line_ori.onnx": "preprocessing/textline-orientation/PP-LCNet_x1_0_textline_ori.onnx",
}


def download_models(target: Path, quiet: bool = False) -> Path:
    target.mkdir(parents=True, exist_ok=True)

    hf_download = None
    try:
        from huggingface_hub import hf_hub_download  # type: ignore[import-untyped]

        hf_download = hf_hub_download
    except Exception:
        pass

    for local_name, remote_path in MODEL_FILES.items():
        dest = target / local_name
        if dest.exists() and dest.stat().st_size > 0:
            if not quiet:
                print(f"skip {dest} (exists)")
            continue

        if not quiet:
            print(f"downloading {remote_path} -> {dest}")

        tmp = dest.with_suffix(dest.suffix + ".part")
        if hf_download is not None:
            cached = Path(hf_download(HF_REPO, remote_path))
            shutil.copy2(cached, tmp)
        else:
            url = HF_RAW_BASE + remote_path
            req = urllib.request.Request(url, headers={"User-Agent": "scan-resume-ocr/1.0"})
            with urllib.request.urlopen(req, timeout=180) as resp, open(tmp, "wb") as out:
                shutil.copyfileobj(resp, out)
        tmp.replace(dest)

    if not quiet:
        print("done")
    return target


def main() -> None:
    target = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(__file__).resolve().parents[1] / "models" / "ocr"
    )
    download_models(target)


if __name__ == "__main__":
    main()
