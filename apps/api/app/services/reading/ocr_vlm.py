"""Optional Vision-Language Model (VLM) OCR engine for 100% contextual document transcription.

Supports three providers seamlessly via standard HTTP (httpx):
1. Custom / Local OpenAI-compatible VLM (`OCR_VLM_BASE_URL`), e.g. Ollama running
   `scb10x/typhoon-ocr1.5-3b` or a local vLLM `typhoon-ocr1.5-2b` server.
2. Google Gemini Vision (`GEMINI_API_KEY`, default `gemini-2.5-flash`).
3. OpenAI Vision (`OPENAI_API_KEY`, default `gpt-4o-mini`).

Used when `OCR_ENGINE=vlm` or `OCR_ENGINE=hybrid` (or when `OCR_VLM_BASE_URL` is configured).
Falls back cleanly if no credentials/endpoint are configured or if the call fails.
"""

from __future__ import annotations

import base64
import io
import re
from typing import Any

import fitz  # PyMuPDF
import httpx
from PIL import Image

from app.core.config import Settings, get_settings

TextBlock = tuple[float, float, float, float, str]

_MAX_VLM_LONG_SIDE = 2200

_VLM_VERBATIM_OCR_PROMPT = (
    "You are an ultra-accurate bilingual (Thai and English) document OCR engine.\n"
    "Transcribe ALL visible text from this resume image VERBATIM, character for character.\n"
    "Strict rules:\n"
    "1. Preserve every single Thai character, vowel, and tone mark (่ ้ ๊ ๋ ์ ิ ี ึ ื ุ ู ำ) accurately.\n"
    "2. Preserve every English word, email address, phone number, URL, GPA, date, percentage, and technical skill (e.g. C++, C#, Next.js, CI/CD, PostgreSQL) exactly as printed.\n"
    "3. Preserve natural reading order: if the resume has two columns (sidebar + main body), output one column cleanly before the next so columns do not interleave.\n"
    "4. Prefix bullet list items with '• '.\n"
    "5. Do NOT summarize, translate, correct factual details, add commentary, or wrap output in Markdown code fences.\n"
    "6. Output ONLY the extracted plain text lines."
)

_TYPHOON_OCR_PROMPT = (
    "Extract all text from the image.\n"
    "Instructions:\n"
    "- Only return the clean text/Markdown.\n"
    "- Do not include any explanation or extra text.\n"
    "- You must include all information on the page."
)


def is_vlm_ocr_configured(settings: Settings | None = None) -> bool:
    cfg = settings or get_settings()
    return bool(
        cfg.ocr_vlm_base_url.strip()
        or cfg.gemini_api_key.strip()
        or cfg.openai_api_key.strip()
    )


def _encode_image_jpeg_b64(pil_img: Image.Image) -> tuple[str, str]:
    img = pil_img.convert("RGB")
    long_side = max(img.size)
    if long_side > _MAX_VLM_LONG_SIDE:
        scale = _MAX_VLM_LONG_SIDE / long_side
        img = img.resize(
            (max(1, round(img.width * scale)), max(1, round(img.height * scale))),
            Image.Resampling.LANCZOS,
        )
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return base64.b64encode(buf.getvalue()).decode("ascii"), "image/jpeg"


def _strip_vlm_wrappers(text: str) -> str:
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:markdown|md|text)?\s*\n?", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    # Strip Typhoon HTML tags like <figure>...</figure> or <page_number>
    cleaned = re.sub(r"<figure>.*?</figure>", "", cleaned, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r"</?(?:page_number|table|thead|tbody|tr|td|th)[^>]*>", " ", cleaned, flags=re.IGNORECASE)
    # Strip markdown heading hashes so section headings match cleanly
    lines = []
    for raw in cleaned.splitlines():
        line = re.sub(r"^\s*#{1,6}\s+", "", raw).strip()
        line = re.sub(r"\*\*(.+?)\*\*", r"\1", line)
        if line:
            lines.append(line)
    return "\n".join(lines).strip()


def _call_gemini_vision(
    api_key: str,
    model: str,
    image_b64: str,
    mime_type: str,
    timeout: float,
) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": _VLM_VERBATIM_OCR_PROMPT},
                    {"inlineData": {"mimeType": mime_type, "data": image_b64}},
                ]
            }
        ],
        "generationConfig": {"temperature": 0.0, "maxOutputTokens": 4096},
    }
    with httpx.Client(timeout=timeout) as client:
        resp = client.post(url, params={"key": api_key}, json=payload)
        resp.raise_for_status()
        data = resp.json()
    parts = data["candidates"][0]["content"]["parts"]
    return "".join(str(p.get("text", "")) for p in parts)


def _call_openai_compat_vision(
    base_url: str,
    api_key: str,
    model: str,
    image_b64: str,
    mime_type: str,
    timeout: float,
    prompt: str,
) -> str:
    endpoint = base_url.rstrip("/") + "/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": model,
        "temperature": 0.0,
        "max_tokens": 4096,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime_type};base64,{image_b64}"},
                    },
                ],
            }
        ],
    }
    with httpx.Client(timeout=timeout) as client:
        resp = client.post(endpoint, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    return str(data["choices"][0]["message"]["content"])


def ocr_image_with_vlm(
    pil_img: Image.Image,
    page_rect: fitz.Rect,
    settings: Settings | None = None,
) -> tuple[list[TextBlock], dict[str, Any], str]:
    """Transcribe a page image using the configured Vision LLM.

    Returns (text_blocks, page_dict, engine_name). Raises RuntimeError on failure.
    """
    cfg = settings or get_settings()
    image_b64, mime_type = _encode_image_jpeg_b64(pil_img)
    timeout = cfg.ocr_vlm_timeout_seconds

    raw_text: str | None = None
    engine_name = "vlm"

    # 1. Explicit custom / local VLM server (e.g. Ollama Typhoon-OCR or vLLM)
    if cfg.ocr_vlm_base_url.strip():
        model = cfg.ocr_vlm_model.strip() or "scb10x/typhoon-ocr1.5-3b"
        prompt = _TYPHOON_OCR_PROMPT if "typhoon" in model.lower() else _VLM_VERBATIM_OCR_PROMPT
        raw_text = _call_openai_compat_vision(
            base_url=cfg.ocr_vlm_base_url.strip(),
            api_key=cfg.ocr_vlm_api_key.strip() or "ollama",
            model=model,
            image_b64=image_b64,
            mime_type=mime_type,
            timeout=timeout,
            prompt=prompt,
        )
        engine_name = f"vlm_local ({model})"
    elif cfg.llm_provider.lower() == "openai" and cfg.openai_api_key.strip():
        model = cfg.ocr_vlm_model.strip() or cfg.openai_model
        raw_text = _call_openai_compat_vision(
            base_url="https://api.openai.com/v1",
            api_key=cfg.openai_api_key.strip(),
            model=model,
            image_b64=image_b64,
            mime_type=mime_type,
            timeout=timeout,
            prompt=_VLM_VERBATIM_OCR_PROMPT,
        )
        engine_name = f"vlm_openai ({model})"
    elif cfg.gemini_api_key.strip():
        model = cfg.ocr_vlm_model.strip() or cfg.gemini_model
        raw_text = _call_gemini_vision(
            api_key=cfg.gemini_api_key.strip(),
            model=model,
            image_b64=image_b64,
            mime_type=mime_type,
            timeout=timeout,
        )
        engine_name = f"vlm_gemini ({model})"
    elif cfg.openai_api_key.strip():
        model = cfg.ocr_vlm_model.strip() or cfg.openai_model
        raw_text = _call_openai_compat_vision(
            base_url="https://api.openai.com/v1",
            api_key=cfg.openai_api_key.strip(),
            model=model,
            image_b64=image_b64,
            mime_type=mime_type,
            timeout=timeout,
            prompt=_VLM_VERBATIM_OCR_PROMPT,
        )
        engine_name = f"vlm_openai ({model})"
    else:
        raise RuntimeError("No VLM OCR provider configured")

    cleaned = _strip_vlm_wrappers(raw_text or "")
    lines = [ln for ln in cleaned.splitlines() if ln.strip()]
    if not lines:
        return [], {"blocks": []}, engine_name

    # Distribute lines cleanly in page coordinates (inside body margin so header/footer check isn't falsely triggered)
    x0 = float(page_rect.x0) + float(page_rect.width) * 0.05
    x1 = float(page_rect.x1) - float(page_rect.width) * 0.05
    y_start = float(page_rect.y0) + float(page_rect.height) * 0.10
    y_span = float(page_rect.height) * 0.80
    step = y_span / max(len(lines), 1)

    text_blocks: list[TextBlock] = []
    dict_lines: list[dict[str, Any]] = []
    for i, text in enumerate(lines):
        ly0 = y_start + i * step
        ly1 = ly0 + min(step * 0.85, 18.0)
        # First line gets larger synthetic font size so name-hint logic sees the header
        font_size = 18.0 if i == 0 else 10.5
        text_blocks.append((x0, ly0, x1, ly1, text + "\n"))
        dict_lines.append(
            {
                "bbox": (x0, ly0, x1, ly1),
                "spans": [{"text": text, "size": font_size}],
            }
        )

    page_dict = {
        "blocks": [
            {
                "type": 0,
                "bbox": (x0, y_start, x1, y_start + y_span),
                "lines": dict_lines,
            }
        ]
    }
    return text_blocks, page_dict, engine_name
