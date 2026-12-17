"""High-accuracy local neural OCR engine powered by PaddleOCR PP-OCRv5 (ONNX Runtime).

Pipeline per page image:
1. Document orientation classification (PP-LCNet_x1_0_doc_ori: 0/90/180/270 deg).
2. High-recall neural text detection (PP-OCRv5_server_det, ImageNet BGR normalization)
   with automatic CLAHE contrast rescue for faint/low-contrast scans.
3. Fine skew angle estimation from wide text boxes + full-page cubic deskewing.
4. Thai-safe perspective cropping + upside-down text-line check (PP-LCNet_x1_0_textline_ori).
5. Dual-model recognition:
   - Primary: th_PP-OCRv5_mobile_rec (Thai + English + numbers, dynamic width up to 2048 px)
   - Verifier: en_PP-OCRv5_mobile_rec for pure-Latin / email / URL / tech-stack crops AND
     CTC-frame-aligned word-level repair inside mixed Thai+English lines (fixes e.g.
     "Reลct" -> "React", "PoรtgreรQL" -> "PostgreSQL", "Tailwind CSs" -> "Tailwind CSS").
   - Low-confidence rescue pass with CLAHE / expanded Thai vertical padding.
6. Visual bullet detection (recovers round/square bullet glyphs omitted by DBNet).
7. Column-aware same-row line stitching & PyMuPDF-compatible block / font-size reconstruction.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import os
from pathlib import Path
import re
import threading
from typing import Any

import cv2
import fitz  # PyMuPDF
import numpy as np
import onnxruntime as ort
from PIL import Image
import pyclipper
from shapely.geometry import Polygon

try:
    from pythainlp.util import normalize as _thai_normalize
except Exception:  # pragma: no cover
    _thai_normalize = None

TextBlock = tuple[float, float, float, float, str]

_API_ROOT = Path(__file__).resolve().parents[3]
_REQUIRED_MODEL_FILES = (
    "det.onnx",
    "th_rec.onnx",
    "th_dict.txt",
    "en_rec.onnx",
    "en_dict.txt",
)

_DET_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
_DET_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

_THAI_CHAR_RE = re.compile(r"[\u0e00-\u0e7f]")
_LATIN_CHAR_RE = re.compile(r"[A-Za-z]")
_ASCII_TOKEN_RE = re.compile(r"\S+")
_EMAIL_URL_HINT_RE = re.compile(
    r"@|www\.|https?://|github\.com|linkedin\.com|\.(?:com|net|org|io|dev|ai|ac\.th|co\.th|go\.th)\b",
    re.IGNORECASE,
)
# E-mail / URL tokens (Latin only, so a Thai label glued in front is not part of the match)
_CONTACT_TOKEN_RE = re.compile(
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"
    r"|(?:https?://|www\.)[A-Za-z0-9./_%#?=&-]+"
    r"|[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:com|net|org|io|dev|ai|ac\.th|co\.th|go\.th)(?:/[A-Za-z0-9./_%#?=&-]*)?",
    re.IGNORECASE,
)


def graft_contact_tokens(thai_read: str, english_read: str) -> str | None:
    """Put the English recognizer's e-mails/URLs into the Thai recognizer's line.

    A line like "อีเมล: name@example.com" needs both: the Thai model keeps "อีเมล" but
    garbles the address ("rn" -> "m"); the English model reads the address but turns the
    Thai label into junk ("Swa:"). Returns None when the counts don't line up.
    """
    th_tokens = list(_CONTACT_TOKEN_RE.finditer(thai_read))
    en_tokens = [m.group(0) for m in _CONTACT_TOKEN_RE.finditer(english_read)]
    if not th_tokens or len(th_tokens) != len(en_tokens):
        return None
    out = []
    last = 0
    for m, en in zip(th_tokens, en_tokens):
        before = thai_read[last : m.start()]
        if before and _THAI_CHAR_RE.match(before[-1]):
            before += " "  # keep a Thai label from gluing onto the address
        out.append(before + en)
        last = m.end()
    out.append(thai_read[last:])
    return "".join(out)


# Match Latin/ASCII spans polluted with 1-2 stray Thai characters even when glued directly
# after a Thai word (e.g. "ออกแบบREรTAPI", "ฐานข้อมูลPoรtgreรQL", "/Scrนm", "Reลct", "Poพer").
_LATIN_CONTAMINATED_SPAN_RE = re.compile(
    r"[A-Za-z][A-Za-z0-9._+#-]*(?:[\u0e00-\u0e7f]{1,2}[A-Za-z0-9._+#-]*[A-Za-z0-9])+"
)
_LATIN_WITH_TRAILING_THAI_RE = re.compile(r"^[A-Za-z0-9._+-]{3,}[\u0e00-\u0e7f]{1,2}[.,:;)]*$")
_LATIN_WITH_LEADING_THAI_RE = re.compile(r"^[\u0e00-\u0e7f]{1,2}[A-Za-z0-9._+-]{3,}$")
_SARA_AM_RE = re.compile("ํ\\s*า")
_EMAIL_SPACE_RE = re.compile(r"([A-Za-z0-9._%+-]+)\s*@\s*([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
# The English recognizer often reads the acronym "AI" as "Al" (lowercase L): same glyphs in
# most sans-serif fonts. Fix it unless it looks like a person's name ("Al Pacino").
_AL_NAME_GUARD_RE = re.compile(r"(?<![A-Za-z])Al\s+([A-Z][a-z]+)")
_AI_FOLLOWER_WORDS = frozenset({
    "Engineer", "Engineering", "Developer", "Development", "Model", "Models", "Tool", "Tools",
    "Chatbot", "Agent", "Agents", "Research", "Researcher", "Ethics", "Application", "Applications",
    "Solutions", "Platform", "Powered", "Based", "Detection", "Assistant", "Specialist",
})


def fix_ai_acronym(text: str) -> str:
    """Turn the common OCR misread "Al" back into "AI" (e.g. "Al-Smishing", "uses Al to")."""
    if "Al" not in text:
        return text

    def repl(m: re.Match[str]) -> str:
        nxt = _AL_NAME_GUARD_RE.match(text, m.start())
        if nxt and nxt.group(1) not in _AI_FOLLOWER_WORDS:
            return m.group(0)  # probably a first name
        return "AI"

    return re.sub(r"(?<![A-Za-z])Al(?![A-Za-z])", repl, text)


# Tech acronyms whose capital I the English recognizer reads as a lowercase l ("RESTful APls").
# Only exact known terms are fixed, so ordinary words with an "l" are never touched.
_I_ACRONYMS = ("API", "APIs", "UI", "UIs", "GUI", "CLI", "KPI", "KPIs", "BI", "CI", "ROI", "URI", "SDKs")
_I_ACRONYM_BY_MISREAD = {a.replace("I", "l"): a for a in _I_ACRONYMS if "I" in a}
_I_ACRONYM_RE = re.compile(
    r"(?<![A-Za-z])(" + "|".join(sorted(map(re.escape, _I_ACRONYM_BY_MISREAD), key=len, reverse=True)) + r")(?![A-Za-z])"
)


def fix_i_acronyms(text: str) -> str:
    """Turn "APls" / "Ul" / "Gul"-style misreads of I-containing acronyms back into the acronym."""
    if "l" not in text:
        return text
    return _I_ACRONYM_RE.sub(lambda m: _I_ACRONYM_BY_MISREAD[m.group(1)], text)
_LEADING_BULLET_RE = re.compile(r"^\s*(?:[-*•●▪◦‣⁃➢➤▸►✓–—]|\d+[.)])\s*")

_ENGINE_LOCK = threading.Lock()
_ENGINE_CACHE: dict[str, "PPOCRv5Engine"] = {}


@dataclass
class PPOCRPageOutput:
    text_blocks: list[TextBlock]
    page_dict: dict[str, Any]
    mean_confidence: float
    line_count: int
    orientation_deg: int = 0
    skew_deg: float = 0.0
    effective_page_size: tuple[float, float] = (0.0, 0.0)
    has_embedded_photo: bool = False
    has_visual_tables: bool = False


@dataclass
class _DetectedItem:
    box: np.ndarray  # shape (4, 2) float32 in image pixels
    text: str
    confidence: float
    x0: float = 0.0
    y0: float = 0.0
    x1: float = 0.0
    y1: float = 0.0

    def __post_init__(self) -> None:
        self.x0 = float(self.box[:, 0].min())
        self.y0 = float(self.box[:, 1].min())
        self.x1 = float(self.box[:, 0].max())
        self.y1 = float(self.box[:, 1].max())

    @property
    def height(self) -> float:
        return max(1.0, self.y1 - self.y0)

    @property
    def width(self) -> float:
        return max(1.0, self.x1 - self.x0)


def resolve_ppocr_models_dir(
    configured_dir: str = "",
    auto_download: bool = False,
) -> Path | None:
    """Locate a directory containing all required PP-OCRv5 ONNX files."""
    candidates: list[Path] = []
    if configured_dir:
        candidates.append(Path(configured_dir))
    env_dir = os.environ.get("OCR_MODELS_DIR", "").strip()
    if env_dir:
        candidates.append(Path(env_dir))
    candidates.append(_API_ROOT / "models" / "ocr")

    for directory in candidates:
        if directory.is_dir() and all((directory / name).is_file() for name in _REQUIRED_MODEL_FILES):
            return directory

    if auto_download:
        target = candidates[0] if configured_dir else (_API_ROOT / "models" / "ocr")
        try:
            from scripts.download_ocr_models import download_models  # type: ignore[import-not-found]

            download_models(target, quiet=True)
            if all((target / name).is_file() for name in _REQUIRED_MODEL_FILES):
                return target
        except Exception:
            # Also try direct relative path if scripts isn't on sys.path
            try:
                import importlib.util

                script_path = _API_ROOT / "scripts" / "download_ocr_models.py"
                if script_path.is_file():
                    spec = importlib.util.spec_from_file_location("_dl_ocr", script_path)
                    if spec and spec.loader:
                        mod = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(mod)
                        mod.download_models(target, quiet=True)
                        if all((target / name).is_file() for name in _REQUIRED_MODEL_FILES):
                            return target
            except Exception:
                pass
    return None


def get_ppocr_engine(models_dir: Path) -> "PPOCRv5Engine":
    key = str(models_dir.resolve())
    with _ENGINE_LOCK:
        engine = _ENGINE_CACHE.get(key)
        if engine is None:
            engine = PPOCRv5Engine(models_dir)
            _ENGINE_CACHE[key] = engine
        return engine


def normalize_ocr_line(text: str) -> str:
    """Safely normalize Thai combining characters and email spacing without mutating names."""
    if not text:
        return ""
    cleaned = _SARA_AM_RE.sub("ำ", text)
    if _thai_normalize is not None and _THAI_CHAR_RE.search(cleaned):
        # Apply pythainlp normalize only across Thai/combining runs so symbols/bullets stay intact
        cleaned = re.sub(
            r"[\u0e00-\u0e7f]+",
            lambda m: _thai_normalize(m.group(0)),
            cleaned,
        )
    cleaned = _EMAIL_SPACE_RE.sub(r"\1@\2", cleaned)
    cleaned = fix_ai_acronym(cleaned)
    cleaned = fix_i_acronyms(cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned).strip()
    return cleaned


class PPOCRv5Engine:
    """Thread-safe ONNX Runtime implementation of PP-OCRv5 Server Det + Dual Thai/English Rec."""

    def __init__(self, models_dir: Path) -> None:
        self.models_dir = models_dir
        providers = self._select_providers()
        opts = ort.SessionOptions()
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        cpu_threads = max(2, min(8, os.cpu_count() or 4))
        opts.intra_op_num_threads = cpu_threads
        opts.inter_op_num_threads = 1

        self._det_sess = ort.InferenceSession(
            str(models_dir / "det.onnx"), sess_options=opts, providers=providers
        )
        self._th_sess = ort.InferenceSession(
            str(models_dir / "th_rec.onnx"), sess_options=opts, providers=providers
        )
        self._en_sess = ort.InferenceSession(
            str(models_dir / "en_rec.onnx"), sess_options=opts, providers=providers
        )
        self._doc_ori_sess = (
            ort.InferenceSession(str(models_dir / "doc_ori.onnx"), sess_options=opts, providers=providers)
            if (models_dir / "doc_ori.onnx").is_file()
            else None
        )
        self._line_ori_sess = (
            ort.InferenceSession(str(models_dir / "line_ori.onnx"), sess_options=opts, providers=providers)
            if (models_dir / "line_ori.onnx").is_file()
            else None
        )

        self._det_in = self._det_sess.get_inputs()[0].name
        self._th_in = self._th_sess.get_inputs()[0].name
        self._en_in = self._en_sess.get_inputs()[0].name
        self._doc_ori_in = self._doc_ori_sess.get_inputs()[0].name if self._doc_ori_sess else ""
        self._line_ori_in = self._line_ori_sess.get_inputs()[0].name if self._line_ori_sess else ""

        self._th_chars = self._load_dict(models_dir / "th_dict.txt")
        self._en_chars = self._load_dict(models_dir / "en_dict.txt")

    @staticmethod
    def _select_providers() -> list[str]:
        available = ort.get_available_providers()
        if "CUDAExecutionProvider" in available:
            return ["CUDAExecutionProvider", "CPUExecutionProvider"]
        return ["CPUExecutionProvider"]

    @staticmethod
    def _load_dict(path: Path) -> list[str]:
        chars = ["blank"]
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                chars.append(line.rstrip("\r\n"))
        chars.append(" ")
        return chars

    # ------------------------------------------------------------------ orientation & preprocessing

    def classify_doc_orientation(self, bgr: np.ndarray) -> tuple[int, float]:
        if self._doc_ori_sess is None:
            return 0, 1.0
        img = cv2.resize(bgr, (224, 224), interpolation=cv2.INTER_LINEAR)
        x = ((img.astype(np.float32) / 255.0 - _DET_MEAN) / _DET_STD).transpose(2, 0, 1)[None]
        logits = self._doc_ori_sess.run(None, {self._doc_ori_in: x})[0][0]
        probs = self._softmax(logits)
        idx = int(np.argmax(probs))
        return (0, 90, 180, 270)[idx], float(probs[idx])

    def classify_line_orientation(self, crop_bgr: np.ndarray) -> tuple[int, float]:
        if self._line_ori_sess is None:
            return 0, 1.0
        h, w = crop_bgr.shape[:2]
        img_h, img_w = 80, 160
        ratio = w / max(float(h), 1.0)
        rw = min(img_w, max(1, int(math.ceil(img_h * ratio))))
        res = cv2.resize(crop_bgr, (rw, img_h), interpolation=cv2.INTER_LINEAR)
        norm = (res.astype(np.float32) / 255.0 - 0.5) / 0.5
        padded = np.zeros((1, 3, img_h, img_w), dtype=np.float32)
        padded[0, :, :, :rw] = norm.transpose(2, 0, 1)
        logits = self._line_ori_sess.run(None, {self._line_ori_in: padded})[0][0]
        probs = self._softmax(logits)
        idx = int(np.argmax(probs))
        return (0, 180)[idx], float(probs[idx])

    @staticmethod
    def _softmax(logits: np.ndarray) -> np.ndarray:
        arr = np.asarray(logits, dtype=np.float32)
        if arr.min() >= 0.0 and abs(float(arr.sum()) - 1.0) <= 0.05:
            return arr
        e = np.exp(arr - float(arr.max()))
        return e / max(float(e.sum()), 1e-8)

    @staticmethod
    def _apply_clahe_lab(bgr: np.ndarray, clip_limit: float = 2.2) -> np.ndarray:
        lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
        l_ch, a_ch, b_ch = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=clip_limit, tileGridSize=(8, 8))
        merged = cv2.merge([clahe.apply(l_ch), a_ch, b_ch])
        return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)

    @staticmethod
    def _sharpen_crop(bgr: np.ndarray, amount: float = 0.35) -> np.ndarray:
        blur = cv2.GaussianBlur(bgr, (0, 0), 1.0)
        return cv2.addWeighted(bgr, 1.0 + amount, blur, -amount, 0)

    # ------------------------------------------------------------------ detection

    def detect_boxes(
        self,
        bgr: np.ndarray,
        limit_side_len: int = 1600,
        thresh: float = 0.28,
        box_thresh: float = 0.45,
        unclip_ratio: float = 1.50,
    ) -> list[np.ndarray]:
        src_h, src_w = bgr.shape[:2]
        if src_h < 8 or src_w < 8:
            return []

        max_side = max(src_h, src_w)
        ratio = float(limit_side_len) / max_side if max_side > limit_side_len else 1.0
        nh = max(32, int(round(src_h * ratio / 32) * 32))
        nw = max(32, int(round(src_w * ratio / 32) * 32))
        resized = cv2.resize(bgr, (nw, nh), interpolation=cv2.INTER_LINEAR)

        x = ((resized.astype(np.float32) / 255.0 - _DET_MEAN) / _DET_STD).transpose(2, 0, 1)[None]
        pred = self._det_sess.run(None, {self._det_in: x})[0][0, 0]

        bitmap = (pred > thresh).astype(np.uint8)
        bitmap = cv2.dilate(bitmap, np.ones((2, 2), np.uint8))

        contours, _ = cv2.findContours(bitmap * 255, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        boxes: list[np.ndarray] = []
        for cnt in contours[:1500]:
            rect = cv2.minAreaRect(cnt)
            if min(rect[1]) < 3:
                continue
            pts = self._order_points(cv2.boxPoints(rect))
            if self._box_score(pred, pts) < box_thresh:
                continue

            poly = Polygon(pts)
            if poly.area <= 0 or poly.length <= 0:
                continue
            dist = poly.area * unclip_ratio / poly.length
            pco = pyclipper.PyclipperOffset()
            pco.AddPath(pts.tolist(), pyclipper.JT_ROUND, pyclipper.ET_CLOSEDPOLYGON)
            expanded = pco.Execute(dist)
            if not expanded:
                continue
            exp_pts = np.array(expanded[0], dtype=np.float32)
            rect2 = cv2.minAreaRect(exp_pts)
            if min(rect2[1]) < 5:
                continue
            box = self._order_points(cv2.boxPoints(rect2))
            box[:, 0] = np.clip(box[:, 0] / nw * src_w, 0, src_w - 1)
            box[:, 1] = np.clip(box[:, 1] / nh * src_h, 0, src_h - 1)
            boxes.append(box)
        return boxes

    @staticmethod
    def _order_points(pts: np.ndarray) -> np.ndarray:
        x_sorted = pts[np.argsort(pts[:, 0]), :]
        left = x_sorted[:2, :]
        right = x_sorted[2:, :]
        left = left[np.argsort(left[:, 1]), :]
        right = right[np.argsort(right[:, 1]), :]
        return np.array([left[0], right[0], right[1], left[1]], dtype=np.float32)

    @staticmethod
    def _box_score(pred: np.ndarray, box: np.ndarray) -> float:
        h, w = pred.shape[:2]
        b = box.copy()
        xmin = int(np.clip(np.floor(b[:, 0].min()), 0, w - 1))
        xmax = int(np.clip(np.ceil(b[:, 0].max()), 0, w - 1))
        ymin = int(np.clip(np.floor(b[:, 1].min()), 0, h - 1))
        ymax = int(np.clip(np.ceil(b[:, 1].max()), 0, h - 1))
        mask = np.zeros((ymax - ymin + 1, xmax - xmin + 1), dtype=np.uint8)
        b[:, 0] -= xmin
        b[:, 1] -= ymin
        cv2.fillPoly(mask, [b.astype(np.int32)], 1)
        return float(cv2.mean(pred[ymin : ymax + 1, xmin : xmax + 1], mask)[0])

    @staticmethod
    def estimate_skew(boxes: list[np.ndarray]) -> float:
        angles: list[float] = []
        for box in boxes:
            dx = float(box[1, 0] - box[0, 0])
            dy = float(box[1, 1] - box[0, 1])
            w = math.hypot(dx, dy)
            h = math.hypot(float(box[3, 0] - box[0, 0]), float(box[3, 1] - box[0, 1]))
            if w > max(60.0, 2.5 * h):
                angle = math.degrees(math.atan2(dy, dx))
                if -20.0 <= angle <= 20.0:
                    angles.append(angle)
        if len(angles) < 3:
            return 0.0
        return float(np.median(angles))

    # ------------------------------------------------------------------ cropping & bullet detection

    @staticmethod
    def crop_polygon(
        bgr: np.ndarray,
        box: np.ndarray,
        pad_top: float = 0.06,
        pad_bottom: float = 0.05,
        pad_x: float = 0.05,
    ) -> np.ndarray:
        tl, tr, br, bl = box.astype(np.float32)
        w_vec = ((tr - tl) + (br - bl)) * 0.5
        h_vec = ((bl - tl) + (br - tr)) * 0.5
        w_len = max(1.0, float(np.linalg.norm(w_vec)))
        h_len = max(1.0, float(np.linalg.norm(h_vec)))
        u_w = w_vec / w_len
        u_h = h_vec / h_len

        dx = min(h_len * 0.30, w_len * pad_x + 2.0)
        dy_top = h_len * pad_top
        dy_bot = h_len * pad_bottom

        pts = np.array(
            [
                tl - u_w * dx - u_h * dy_top,
                tr + u_w * dx - u_h * dy_top,
                br + u_w * dx + u_h * dy_bot,
                bl - u_w * dx + u_h * dy_bot,
            ],
            dtype=np.float32,
        )
        ih, iw = bgr.shape[:2]
        pts[:, 0] = np.clip(pts[:, 0], 0, iw - 1)
        pts[:, 1] = np.clip(pts[:, 1], 0, ih - 1)

        out_w = max(8, int(round(max(np.linalg.norm(pts[1] - pts[0]), np.linalg.norm(pts[2] - pts[3])))))
        out_h = max(8, int(round(max(np.linalg.norm(pts[3] - pts[0]), np.linalg.norm(pts[2] - pts[1])))))
        dst = np.array([[0, 0], [out_w, 0], [out_w, out_h], [0, out_h]], dtype=np.float32)
        M = cv2.getPerspectiveTransform(pts, dst)
        crop = cv2.warpPerspective(
            bgr, M, (out_w, out_h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
        )
        if crop.shape[0] / max(crop.shape[1], 1) >= 1.8:
            crop = np.rot90(crop)
        return crop

    @staticmethod
    def _has_leading_bullet(gray: np.ndarray, x0: float, y0: float, y1: float) -> bool:
        """Detect a round/square bullet glyph at or just left of a text line's leading edge.

        Inspects `[x0 - 0.75*h, x0 + 1.15*h]` because DBNet often includes the bullet dot
        inside the left edge of the box while the CTC recognizer suppresses it. Works on
        both dark-on-light pages and light-on-dark sidebars via local median luminance.
        """
        h = y1 - y0
        if h < 12 or h > 68:
            return False
        ih, iw = gray.shape[:2]
        sx0 = max(0, int(round(x0 - h * 0.75)))
        sx1 = min(iw, int(round(x0 + h * 1.15)))
        sy0 = max(0, int(round(y0 - h * 0.05)))
        sy1 = min(ih, int(round(y1 + h * 0.05)))
        if sx1 - sx0 < 10 or sy1 - sy0 < 10:
            return False

        patch = gray[sy0:sy1, sx0:sx1]
        bg = float(np.median(patch))
        diff = np.abs(patch.astype(np.float32) - bg)
        mask = (diff > 35.0).astype(np.uint8)
        if int(mask.sum()) < 4:
            return False

        num_labels, _, stats, centroids = cv2.connectedComponentsWithStats(mask, connectivity=8)
        patch_h, patch_w = patch.shape
        # Collect real foreground components not clipped by the left border of the strip
        comps: list[tuple[int, int, int, int, int, float, float]] = []
        for lbl in range(1, num_labels):
            bx = int(stats[lbl, cv2.CC_STAT_LEFT])
            by = int(stats[lbl, cv2.CC_STAT_TOP])
            bw = int(stats[lbl, cv2.CC_STAT_WIDTH])
            bh = int(stats[lbl, cv2.CC_STAT_HEIGHT])
            area = int(stats[lbl, cv2.CC_STAT_AREA])
            if bx == 0 or area < 4:
                continue
            comps.append((bx, by, bw, bh, area, float(centroids[lbl][0]), float(centroids[lbl][1])))

        if not comps:
            return False
        # Inspect the leftmost component(s) before the main text begins
        comps.sort(key=lambda c: c[0])
        bx, by, bw, bh, area, _, cy = comps[0]
        # Must be compact (much shorter than full letter height) and roughly dot/square/dash shaped
        if bh > h * 0.42 or bw > h * 0.48 or bw < 2 or bh < 2:
            return False
        if not (0.006 * h * h <= area <= 0.22 * h * h):
            return False
        aspect = bw / max(float(bh), 1.0)
        if not (0.45 <= aspect <= 3.0):
            return False
        # Vertically centered in the line body (excludes punctuation like comma/period at bottom or accent at top)
        if not (0.24 * patch_h <= cy <= 0.78 * patch_h):
            return False
        # Must NOT have another ink component directly above or below the same x-range
        # (protects Thai floating vowels/tone marks or English 'i'/'j' dots!)
        bullet_x1 = bx + bw
        for obx, oby, obw, obh, _, _, _ in comps[1:]:
            if min(bullet_x1, obx + obw) - max(bx, obx) > -1:
                return False
        # Confirm there is a clean whitespace gap to the right of the bullet before the first letter
        next_x = min((c[0] for c in comps[1:]), default=patch_w)
        gap_right = next_x - bullet_x1
        return gap_right >= max(2.0, h * 0.14)

    # ------------------------------------------------------------------ recognition

    def recognize_batch(
        self,
        crops: list[np.ndarray],
        lang: str = "th",
        batch_size: int = 8,
    ) -> list[tuple[str, float, list[tuple[str, float, int, int]], int]]:
        """Recognize crops and return (text, mean_conf, char_spans, eff_T) per crop."""
        if not crops:
            return []
        sess = self._th_sess if lang == "th" else self._en_sess
        in_name = self._th_in if lang == "th" else self._en_in
        chars = self._th_chars if lang == "th" else self._en_chars
        img_h = 48

        ratios = [c.shape[1] / max(float(c.shape[0]), 1.0) for c in crops]
        order = np.argsort(ratios)
        results: list[tuple[str, float, list[tuple[str, float, int, int]], int]] = [
            ("", 0.0, [], 1)
        ] * len(crops)

        for start in range(0, len(crops), batch_size):
            idxs = order[start : start + batch_size]
            max_ratio = max(320.0 / img_h, max(ratios[i] for i in idxs))
            batch_w = min(2048, int(math.ceil(img_h * max_ratio)))
            batch = np.zeros((len(idxs), 3, img_h, batch_w), dtype=np.float32)
            used_ws: list[int] = []

            for bi, idx in enumerate(idxs):
                crop = crops[idx]
                rw = min(batch_w, max(1, int(math.ceil(img_h * ratios[idx]))))
                used_ws.append(rw)
                interp = cv2.INTER_CUBIC if crop.shape[0] < img_h else cv2.INTER_AREA
                res = cv2.resize(crop, (rw, img_h), interpolation=interp)
                norm = (res.astype(np.float32) / 255.0 - 0.5) / 0.5
                batch[bi, :, :, :rw] = norm.transpose(2, 0, 1)

            preds = sess.run(None, {in_name: batch})[0]
            total_t = preds.shape[1]
            pred_ids = preds.argmax(axis=2)
            pred_probs = preds.max(axis=2)

            for bi, idx in enumerate(idxs):
                ids = pred_ids[bi]
                probs = pred_probs[bi]
                eff_t = max(1, int(round(total_t * (used_ws[bi] / float(batch_w)))))
                char_spans: list[tuple[str, float, int, int]] = []
                prev = -1
                for t in range(total_t):
                    cid = int(ids[t])
                    if cid == 0:
                        prev = 0
                        continue
                    if cid == prev:
                        if char_spans:
                            ch, p, ts, _ = char_spans[-1]
                            char_spans[-1] = (ch, max(p, float(probs[t])), ts, t + 1)
                        continue
                    prev = cid
                    if cid < len(chars):
                        char_spans.append((chars[cid], float(probs[t]), t, t + 1))

                text = "".join(c[0] for c in char_spans)
                conf = float(np.mean([c[1] for c in char_spans])) if char_spans else 0.0
                results[idx] = (text, conf, char_spans, eff_t)

        return results

    def _repair_mixed_line_english_tokens(
        self,
        crop: np.ndarray,
        text: str,
        spans: list[tuple[str, float, int, int]],
        eff_t: int,
    ) -> str:
        """Use CTC frame alignment to slice and re-read suspicious Latin spans with en_PP-OCRv5.

        Fixes mixed-script confusions even when glued onto Thai words without a space:
        e.g. 'ออกแบบREรTAPI' -> 'ออกแบบ REST API', 'ฐานข้อมูลPoรtgreรQL' -> 'ฐานข้อมูล PostgreSQL',
        '/Scrนm' -> '/Scrum', 'Reลct' -> 'React', 'Poพer' -> 'Power', 'Tailwind CSs' -> 'Tailwind CSS'.
        """
        if not spans or len(spans) != len(text):
            return text
        cw = crop.shape[1]
        if cw < 24 or eff_t <= 1:
            return text

        candidate_ranges: list[tuple[int, int, bool]] = []  # (start, end, has_thai_pollution)
        covered: list[tuple[int, int]] = []

        def _overlaps(s: int, e: int) -> bool:
            return any(min(e, ce) > max(s, cs) for cs, ce in covered)

        # Pass 1: Directly match Latin-anchored spans containing embedded Thai characters
        # (works even when glued directly after a Thai word like "ฐานข้อมูลPoรtgreรQL" or "/Scrนm")
        for m in _LATIN_CONTAMINATED_SPAN_RE.finditer(text):
            s_idx, e_idx = m.start(), m.end()
            tok = m.group(0)
            if len(_LATIN_CHAR_RE.findall(tok)) >= 2 and not _overlaps(s_idx, e_idx):
                candidate_ranges.append((s_idx, e_idx, True))
                covered.append((s_idx, e_idx))

        # Pass 2: Whitespace tokens with edge Thai pollution ("Skillร", "ลmobile", email) or low-conf ASCII ("CSs")
        for m in _ASCII_TOKEN_RE.finditer(text):
            s_idx, e_idx = m.start(), m.end()
            if _overlaps(s_idx, e_idx):
                continue
            tok = m.group(0)
            n_lat = len(_LATIN_CHAR_RE.findall(tok))
            n_th = len(_THAI_CHAR_RE.findall(tok))
            if n_lat < 2:
                continue

            if 1 <= n_th <= 3 and (
                _LATIN_WITH_TRAILING_THAI_RE.match(tok)
                or _LATIN_WITH_LEADING_THAI_RE.match(tok)
                or _EMAIL_URL_HINT_RE.search(tok)
            ):
                candidate_ranges.append((s_idx, e_idx, True))
                covered.append((s_idx, e_idx))
            elif n_th == 0 and len(tok) >= 2:
                min_tok_prob = min(spans[k][1] for k in range(s_idx, e_idx))
                if min_tok_prob < 0.88:
                    candidate_ranges.append((s_idx, e_idx, False))
                    covered.append((s_idx, e_idx))

        if not candidate_ranges:
            return text

        candidate_ranges.sort(key=lambda r: r[0])
        targets: list[tuple[int, int, np.ndarray, float, bool]] = []
        pad_px = max(6, int(round(crop.shape[0] * 0.24)))
        for s_idx, e_idx, has_pollution in candidate_ranges:
            t0 = spans[s_idx][2]
            t1 = spans[e_idx - 1][3]
            x0 = max(0, int(round((t0 / float(eff_t)) * cw)) - pad_px)
            x1 = min(cw, int(round((t1 / float(eff_t)) * cw)) + pad_px)
            if x1 - x0 < 10:
                continue
            old_mean = float(np.mean([spans[k][1] for k in range(s_idx, e_idx)]))
            targets.append((s_idx, e_idx, crop[:, x0:x1], old_mean, has_pollution))

        if not targets:
            return text

        sub_results = self.recognize_batch([t[2] for t in targets], lang="en")
        repaired = text
        for (s_idx, e_idx, _, old_mean_prob, has_pollution), (new_tok, new_conf, _, _) in reversed(
            list(zip(targets, sub_results))
        ):
            cand = new_tok.strip()
            old_tok = text[s_idx:e_idx]
            if not cand:
                continue
            # Allow at most 1 internal space (e.g. "REรTAPI" -> "REST API")
            if cand.count(" ") > 1:
                continue
            min_accept_conf = 0.84 if has_pollution else 0.90
            if new_conf >= min_accept_conf and abs(len(cand) - len(old_tok)) <= max(3, len(old_tok) // 2):
                if has_pollution or new_conf > old_mean_prob + 0.02:
                    # Insert clean space if immediately preceded by a Thai letter without whitespace
                    prefix_space = (
                        " "
                        if s_idx > 0 and "\u0e00" <= repaired[s_idx - 1] <= "\u0e7f"
                        else ""
                    )
                    repaired = repaired[:s_idx] + prefix_space + cand + repaired[e_idx:]
        return repaired

    # ------------------------------------------------------------------ main entry point

    def ocr_image(
        self,
        pil_img: Image.Image,
        page_rect: fitz.Rect,
        languages: str = "tha+eng",
    ) -> PPOCRPageOutput:
        """Run full neural OCR pipeline on one rendered page image."""
        rgb = np.asarray(pil_img.convert("RGB"), dtype=np.uint8)
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

        # 1. Document orientation classification (0 / 90 / 180 / 270)
        orientation_deg, ori_conf = self.classify_doc_orientation(bgr)
        rotated_90_or_270 = False
        if orientation_deg != 0 and ori_conf >= 0.85:
            if orientation_deg == 90:
                bgr = cv2.rotate(bgr, cv2.ROTATE_90_COUNTERCLOCKWISE)
                rotated_90_or_270 = True
            elif orientation_deg == 180:
                bgr = cv2.rotate(bgr, cv2.ROTATE_180)
            elif orientation_deg == 270:
                bgr = cv2.rotate(bgr, cv2.ROTATE_90_CLOCKWISE)
                rotated_90_or_270 = True
        else:
            orientation_deg = 0

        # 2. High-recall text detection (PP-OCRv5_server_det)
        img_h, img_w = bgr.shape[:2]
        limit_side = 1920 if max(img_h, img_w) >= 2200 else 1600
        boxes = self.detect_boxes(bgr, limit_side_len=limit_side)

        # Low-contrast / faint-scan rescue if very few boxes found on a non-blank page
        gray_probe = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        if len(boxes) < 3 and float(gray_probe.std()) > 8.0:
            enhanced = self._apply_clahe_lab(bgr, clip_limit=2.6)
            alt_boxes = self.detect_boxes(enhanced, limit_side_len=limit_side, thresh=0.22, box_thresh=0.38)
            if len(alt_boxes) > len(boxes):
                bgr = enhanced
                boxes = alt_boxes

        if not boxes:
            eff_w = page_rect.height if rotated_90_or_270 else page_rect.width
            eff_h = page_rect.width if rotated_90_or_270 else page_rect.height
            return PPOCRPageOutput(
                text_blocks=[],
                page_dict={"blocks": []},
                mean_confidence=0.0,
                line_count=0,
                orientation_deg=orientation_deg,
                skew_deg=0.0,
                effective_page_size=(eff_w, eff_h),
            )

        # 3. Fine skew correction (phone photos tilted 0.8 - 20 deg)
        skew_deg = self.estimate_skew(boxes)
        if abs(skew_deg) >= 0.8:
            M = cv2.getRotationMatrix2D((img_w / 2.0, img_h / 2.0), skew_deg, 1.0)
            bgr = cv2.warpAffine(
                bgr, M, (img_w, img_h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
            )
            deskewed_boxes = self.detect_boxes(bgr, limit_side_len=limit_side)
            if deskewed_boxes:
                boxes = deskewed_boxes

        # 4. Crop all detected lines with Thai-safe padding
        crops = [self.crop_polygon(bgr, box) for box in boxes]

        want_thai = "tha" in languages.split("+")
        want_eng = "eng" in languages.split("+")

        # 5. Primary recognition
        primary_lang = "th" if want_thai else "en"
        primary_res = self.recognize_batch(crops, lang=primary_lang)

        # 5a. Upside-down textline check for very low-confidence crops
        if self._line_ori_sess is not None:
            flipped_indices: list[int] = []
            flipped_crops: list[np.ndarray] = []
            for idx, (txt, conf, _, _) in enumerate(primary_res):
                crop = crops[idx]
                if conf < 0.72 and crop.shape[1] > crop.shape[0] * 1.4:
                    l_angle, l_conf = self.classify_line_orientation(crop)
                    if l_angle == 180 and l_conf >= 0.85:
                        flipped = cv2.rotate(crop, cv2.ROTATE_180)
                        flipped_indices.append(idx)
                        flipped_crops.append(flipped)
            if flipped_crops:
                re_res = self.recognize_batch(flipped_crops, lang=primary_lang)
                for idx, fcrop, r in zip(flipped_indices, flipped_crops, re_res):
                    if r[1] > primary_res[idx][1] + 0.05:
                        crops[idx] = fcrop
                        primary_res[idx] = r

        # 5b. Full-crop English verification when both Thai & English are enabled
        en_map: dict[int, tuple[str, float, list[tuple[str, float, int, int]], int]] = {}
        if want_thai and want_eng:
            en_indices: list[int] = []
            for idx, (txt, conf, _, _) in enumerate(primary_res):
                stripped = txt.strip()
                if not stripped:
                    en_indices.append(idx)
                    continue
                has_th = bool(_THAI_CHAR_RE.search(stripped))
                has_lat = bool(_LATIN_CHAR_RE.search(stripped))
                if not has_th:
                    en_indices.append(idx)
                elif has_lat:
                    n_th = len(_THAI_CHAR_RE.findall(stripped))
                    n_lat = len(_LATIN_CHAR_RE.findall(stripped))
                    if _EMAIL_URL_HINT_RE.search(stripped) or (
                        n_lat >= 2 * n_th and n_th <= 3 and conf < 0.96
                    ):
                        en_indices.append(idx)
            if en_indices:
                en_res = self.recognize_batch([crops[i] for i in en_indices], lang="en")
                en_map = dict(zip(en_indices, en_res))

        # 5c. Combine primary + English verifier + CTC word-level repair + low-conf crop rescue
        chosen_texts: list[str] = []
        chosen_confs: list[float] = []
        rescue_indices: list[int] = []
        grafted_indices: set[int] = set()  # Thai read + English addresses; a re-read would undo it

        for idx, (crop, (txt, conf, spans, eff_t)) in enumerate(zip(crops, primary_res)):
            best_txt, best_conf = txt, conf
            used_primary = True

            if idx in en_map:
                e_txt, e_conf, _, _ = en_map[idx]
                if not _THAI_CHAR_RE.search(txt):
                    if e_txt.strip() and e_conf >= conf - 0.03:
                        best_txt, best_conf = e_txt, e_conf
                        used_primary = False
                elif len(_THAI_CHAR_RE.findall(txt)) >= 4:
                    # Real Thai words next to an e-mail/URL ("อีเมล: x@y.com", "email · อายุ 27 ปี"):
                    # taking the English read for the whole crop would delete them. Keep the Thai
                    # read and take only the addresses from the English read.
                    grafted = graft_contact_tokens(txt, e_txt) if e_txt.strip() else None
                    if grafted is not None:
                        best_txt = grafted
                        used_primary = False  # spans no longer match; skip the CTC repair
                        grafted_indices.add(idx)
                else:
                    # Suspicious Thai inside English-dominant / email / URL crop
                    if e_txt.strip() and e_conf >= max(0.88, conf - 0.03):
                        best_txt, best_conf = e_txt, e_conf
                        used_primary = False

            # CTC word-level English repair inside mixed Thai + English lines
            if (
                want_thai
                and want_eng
                and used_primary
                and _THAI_CHAR_RE.search(best_txt)
                and _LATIN_CHAR_RE.search(best_txt)
            ):
                best_txt = self._repair_mixed_line_english_tokens(crop, best_txt, spans, eff_t)

            chosen_texts.append(best_txt)
            chosen_confs.append(best_conf)
            if best_conf < 0.84 and idx not in grafted_indices:
                rescue_indices.append(idx)

        # Low-confidence crop rescue (CLAHE + wider vertical padding for tall Thai tone marks)
        if rescue_indices:
            rescue_crops_1 = [
                self._apply_clahe_lab(
                    self.crop_polygon(bgr, boxes[i], pad_top=0.14, pad_bottom=0.09, pad_x=0.07),
                    clip_limit=2.0,
                )
                for i in rescue_indices
            ]
            rescue_crops_2 = [self._sharpen_crop(crops[i], amount=0.40) for i in rescue_indices]
            r1 = self.recognize_batch(rescue_crops_1, lang=primary_lang)
            r2 = self.recognize_batch(rescue_crops_2, lang=primary_lang)
            for idx, cand1, cand2 in zip(rescue_indices, r1, r2):
                best_cand = max((cand1, cand2), key=lambda item: item[1])
                if best_cand[0].strip() and best_cand[1] > chosen_confs[idx] + 0.03:
                    chosen_texts[idx] = best_cand[0]
                    chosen_confs[idx] = best_cand[1]

        # 6. Filter noise, normalize text, and check visual bullets
        gray_final = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        items: list[_DetectedItem] = []
        for box, raw_txt, conf in zip(boxes, chosen_texts, chosen_confs):
            cleaned = normalize_ocr_line(raw_txt)
            if not cleaned or conf < 0.45:
                continue
            item = _DetectedItem(box=box, text=cleaned, confidence=conf)
            # Filter tiny isolated single-character icon artifacts (e.g. phone/mail icon -> "G" or "/")
            if len(cleaned) == 1 and conf < 0.88 and cleaned not in ("C", "R", "&", "|", "•"):
                if item.width < item.height * 1.25:
                    continue
            items.append(item)

        if not items:
            eff_w = page_rect.height if rotated_90_or_270 else page_rect.width
            eff_h = page_rect.width if rotated_90_or_270 else page_rect.height
            return PPOCRPageOutput(
                text_blocks=[],
                page_dict={"blocks": []},
                mean_confidence=0.0,
                line_count=0,
                orientation_deg=orientation_deg,
                skew_deg=skew_deg,
                effective_page_size=(eff_w, eff_h),
            )

        # 7. Column-aware same-row stitching + block grouping in page coordinates
        eff_page_w = float(page_rect.height if rotated_90_or_270 else page_rect.width)
        eff_page_h = float(page_rect.width if rotated_90_or_270 else page_rect.height)
        scale_x = eff_page_w / max(float(img_w), 1.0)
        scale_y = eff_page_h / max(float(img_h), 1.0)
        ox = float(page_rect.x0)
        oy = float(page_rect.y0)

        col_split_px = self._detect_column_gutter_px(items, img_w, img_h)
        stitched_lines = self._stitch_same_row_items(items, col_split_px, gray_final)
        blocks = self._group_lines_into_blocks(
            stitched_lines,
            scale_x=scale_x,
            scale_y=scale_y,
            origin=(ox, oy),
        )

        text_blocks: list[TextBlock] = []
        dict_blocks: list[dict[str, Any]] = []
        for blk in blocks:
            blk_text = "\n".join(ln["text"] for ln in blk["lines"] if ln["text"].strip())
            if not blk_text.strip():
                continue
            x0, y0, x1, y1 = blk["bbox"]
            text_blocks.append((x0, y0, x1, y1, blk_text + "\n"))
            dict_blocks.append(
                {
                    "type": 0,
                    "bbox": blk["bbox"],
                    "lines": [
                        {
                            "bbox": ln["bbox"],
                            "spans": [{"text": ln["text"], "size": ln["size"]}],
                        }
                        for ln in blk["lines"]
                    ],
                }
            )

        mean_conf = float(np.mean([it.confidence for it in items]))
        has_photo = self._detect_embedded_photo(bgr, [it.box for it in items])
        has_tables = self._detect_visual_tables(gray_final)
        return PPOCRPageOutput(
            text_blocks=text_blocks,
            page_dict={"blocks": dict_blocks},
            mean_confidence=round(mean_conf, 4),
            line_count=len(stitched_lines),
            orientation_deg=orientation_deg,
            skew_deg=round(skew_deg, 2),
            effective_page_size=(eff_page_w, eff_page_h),
            has_embedded_photo=has_photo,
            has_visual_tables=has_tables,
        )

    # ------------------------------------------------------------------ visual ATS cues

    @staticmethod
    def _detect_embedded_photo(bgr: np.ndarray, text_boxes: list[np.ndarray]) -> bool:
        """Detect an embedded portrait photo (color or B&W) or rich graphic inside a resume image.

        Ignores text boxes, flat solid-color banners/sidebars/pills, and smooth phone-photo shadows.
        """
        h, w = bgr.shape[:2]
        if h < 200 or w < 200:
            return False
        scale = min(1.0, 800.0 / max(h, w))
        sw, sh = max(32, int(round(w * scale))), max(32, int(round(h * scale)))
        small = cv2.resize(bgr, (sw, sh), interpolation=cv2.INTER_AREA)

        # Mask out detected text regions (with small margin) so dense text never triggers photo detection
        non_text = np.ones((sh, sw), dtype=np.uint8)
        for box in text_boxes:
            pts = (box * scale).astype(np.int32)
            cv2.fillPoly(non_text, [pts], 0)
        non_text = cv2.erode(non_text, np.ones((5, 5), np.uint8))

        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        # Edge density identifies structured visual content (portraits, charts, illustrations)
        # while ignoring smooth illumination gradients / phone shadows.
        edges = cv2.Canny(gray, 30, 100)
        edges &= non_text * 255

        cell = 12
        gh, gw = sh // cell, sw // cell
        if gh < 5 or gw < 5:
            return False

        edge_frac = (edges[: gh * cell, : gw * cell] > 0).reshape(gh, cell, gw, cell).mean(axis=(1, 3))
        active = (edge_frac > 0.035).astype(np.uint8)
        num_labels, _, stats, _ = cv2.connectedComponentsWithStats(active, connectivity=8)
        page_area = float(sh * sw)

        for lbl in range(1, num_labels):
            gx = int(stats[lbl, cv2.CC_STAT_LEFT])
            gy = int(stats[lbl, cv2.CC_STAT_TOP])
            gwb = int(stats[lbl, cv2.CC_STAT_WIDTH])
            ghb = int(stats[lbl, cv2.CC_STAT_HEIGHT])
            if gwb < 3 or ghb < 3:
                continue
            y0, y1 = gy * cell, (gy + ghb) * cell
            x0, x1 = gx * cell, (gx + gwb) * cell
            region_area = float((y1 - y0) * (x1 - x0))
            if region_area < 0.005 * page_area or region_area > 0.30 * page_area:
                continue
            gray_patch = gray[y0:y1, x0:x1]
            mask_patch = non_text[y0:y1, x0:x1] > 0
            valid_pixels = gray_patch[mask_patch]
            if valid_pixels.size < 100:
                continue
            # Count distinct 64-level luminance shades (works for BOTH color and B&W portraits;
            # flat boxes, solid sidebars, and divider lines have only 1-6 shades).
            shades = int(np.unique(valid_pixels >> 2).size)
            gray_std = float(valid_pixels.std())
            if shades >= 14 and gray_std >= 12.0:
                return True
        return False

    @staticmethod
    def _detect_visual_tables(gray: np.ndarray) -> bool:
        """Detect bordered grid tables (intersecting horizontal + vertical rules) in an image."""
        h, w = gray.shape[:2]
        if h < 200 or w < 200:
            return False
        scale = min(1.0, 900.0 / max(h, w))
        sw, sh = max(64, int(round(w * scale))), max(64, int(round(h * scale)))
        small = cv2.resize(gray, (sw, sh), interpolation=cv2.INTER_AREA)

        bw = cv2.adaptiveThreshold(
            small, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 15, 10
        )
        h_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (max(25, sw // 10), 1))
        v_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(25, sh // 16)))

        h_lines = cv2.morphologyEx(bw, cv2.MORPH_OPEN, h_kernel)
        v_lines = cv2.morphologyEx(bw, cv2.MORPH_OPEN, v_kernel)

        # Ignore outer 3% page frame borders
        mx, my = max(4, int(sw * 0.03)), max(4, int(sh * 0.03))
        h_inner = h_lines[my : sh - my, mx : sw - mx]
        v_inner = v_lines[my : sh - my, mx : sw - mx]

        joints = cv2.bitwise_and(
            cv2.dilate(h_inner, np.ones((3, 3), np.uint8)),
            cv2.dilate(v_inner, np.ones((3, 3), np.uint8)),
        )
        num_joints, _, _, _ = cv2.connectedComponentsWithStats(joints, connectivity=8)
        # A real bordered table (at least 2x2 cells) produces >= 6 grid intersections
        return (num_joints - 1) >= 6

    # ------------------------------------------------------------------ layout reconstruction

    @staticmethod
    def _detect_column_gutter_px(
        items: list[_DetectedItem], img_w: int, img_h: int
    ) -> float | None:
        """Find a clean vertical column boundary (e.g. sidebar | main) in pixel space."""
        body = [it for it in items if it.y1 > img_h * 0.08 and it.y0 < img_h * 0.94]
        if len(body) < 4:
            return None

        best_split: float | None = None
        best_score = 0.0
        for ratio in (0.28, 0.32, 0.36, 0.40, 0.45, 0.50):
            sx = img_w * ratio
            left = [it for it in body if it.x1 <= sx + 10.0]
            right = [it for it in body if it.x0 >= sx - 10.0]
            crossing = [it for it in body if it.x0 < sx - 10.0 and it.x1 > sx + 10.0]
            if len(left) < 2 or len(right) < 2:
                continue
            # Require genuine vertical overlap between left and right columns
            overlap_pairs = 0
            left_chars = 0
            right_chars = 0
            for lb in left:
                for rb in right:
                    y_ov = min(lb.y1, rb.y1) - max(lb.y0, rb.y0)
                    if y_ov > 4.0 and len(rb.text) > 15:
                        overlap_pairs += 1
            left_chars = sum(len(it.text) for it in left)
            right_chars = sum(len(it.text) for it in right)
            if overlap_pairs >= 2 and left_chars >= 35 and right_chars >= 50:
                # Prefer splits with few crossing boxes (full-width headers only)
                crossing_ratio = len(crossing) / max(len(body), 1)
                if crossing_ratio <= 0.25:
                    score = (left_chars + right_chars) * (1.0 - crossing_ratio)
                    if score > best_score:
                        best_score = score
                        best_split = sx
        return best_split

    def _stitch_same_row_items(
        self,
        items: list[_DetectedItem],
        col_split_px: float | None,
        gray: np.ndarray,
    ) -> list[dict[str, Any]]:
        """Merge horizontally adjacent word/phrase boxes on the same row within each column."""

        def zone_of(it: _DetectedItem) -> int:
            if col_split_px is None:
                return 0
            if it.x0 < col_split_px - 10.0 and it.x1 > col_split_px + 10.0:
                return 0  # full-width barrier
            return 1 if it.x1 <= col_split_px + 10.0 else 2

        by_zone: dict[int, list[_DetectedItem]] = {0: [], 1: [], 2: []}
        for it in items:
            by_zone[zone_of(it)].append(it)

        stitched: list[dict[str, Any]] = []
        for z_id, z_items in by_zone.items():
            if not z_items:
                continue
            rows: list[list[_DetectedItem]] = []
            for it in sorted(z_items, key=lambda x: (x.y0, x.x0)):
                placed = False
                for row in rows:
                    ry0 = min(r.y0 for r in row)
                    ry1 = max(r.y1 for r in row)
                    rh = max(1.0, ry1 - ry0)
                    y_ov = min(it.y1, ry1) - max(it.y0, ry0)
                    if y_ov > 0.48 * min(it.height, rh) and 0.45 < (it.height / rh) < 2.2:
                        row.append(it)
                        placed = True
                        break
                if not placed:
                    rows.append([it])

            for row in rows:
                row.sort(key=lambda x: x.x0)
                groups: list[list[_DetectedItem]] = [[row[0]]]
                for it in row[1:]:
                    prev = groups[-1][-1]
                    ref_h = max(prev.height, it.height)
                    gap = it.x0 - prev.x1
                    # Keep far-apart right-aligned metadata (e.g. dates) separate
                    if gap > 2.2 * ref_h:
                        groups.append([it])
                    else:
                        groups[-1].append(it)

                for grp in groups:
                    text = grp[0].text
                    for prev, nxt in zip(grp, grp[1:]):
                        ref_h = max(prev.height, nxt.height)
                        gap = nxt.x0 - prev.x1
                        both_thai = (
                            bool(text)
                            and bool(nxt.text)
                            and "\u0e00" <= text[-1] <= "\u0e7f"
                            and "\u0e00" <= nxt.text[0] <= "\u0e7f"
                        )
                        joiner = "" if (both_thai and gap <= 0.14 * ref_h) else " "
                        text = f"{text}{joiner}{nxt.text}"

                    gx0 = min(g.x0 for g in grp)
                    gy0 = min(g.y0 for g in grp)
                    gx1 = max(g.x1 for g in grp)
                    gy1 = max(g.y1 for g in grp)
                    gconf = float(np.mean([g.confidence for g in grp]))

                    # Re-attach visual bullet glyph immediately left of the line if DBNet omitted it
                    if (
                        len(text) >= 12
                        and not _LEADING_BULLET_RE.match(text)
                        and self._has_leading_bullet(gray, gx0, gy0, gy1)
                    ):
                        text = "• " + text

                    stitched.append(
                        {
                            "zone": z_id,
                            "px_bbox": (gx0, gy0, gx1, gy1),
                            "text": normalize_ocr_line(text),
                            "conf": gconf,
                        }
                    )

        return stitched

    @staticmethod
    def _group_lines_into_blocks(
        stitched_lines: list[dict[str, Any]],
        scale_x: float,
        scale_y: float,
        origin: tuple[float, float],
    ) -> list[dict[str, Any]]:
        """Group vertically adjacent lines inside each column into PyMuPDF-compatible blocks."""
        ox, oy = origin

        def to_pts(px: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
            return (
                ox + px[0] * scale_x,
                oy + px[1] * scale_y,
                ox + px[2] * scale_x,
                oy + px[3] * scale_y,
            )

        blocks: list[dict[str, Any]] = []
        for zone_id in (0, 1, 2):
            z_lines = [ln for ln in stitched_lines if ln["zone"] == zone_id]
            z_lines.sort(key=lambda ln: (ln["px_bbox"][1], ln["px_bbox"][0]))
            cur_block: dict[str, Any] | None = None

            for ln in z_lines:
                pt_bbox = to_pts(ln["px_bbox"])
                pt_h = max(4.0, pt_bbox[3] - pt_bbox[1])
                line_obj = {
                    "bbox": pt_bbox,
                    "text": ln["text"],
                    "size": round(pt_h * 0.82, 2),
                }

                if cur_block is None:
                    cur_block = {"bbox": pt_bbox, "lines": [line_obj]}
                    continue

                prev_bbox = cur_block["lines"][-1]["bbox"]
                prev_h = max(4.0, prev_bbox[3] - prev_bbox[1])
                v_gap = pt_bbox[1] - prev_bbox[3]
                same_row = min(pt_bbox[3], prev_bbox[3]) - max(pt_bbox[1], prev_bbox[1]) > 0.4 * min(pt_h, prev_h)
                similar_size = 0.65 <= (pt_h / prev_h) <= 1.55
                x_overlap = min(pt_bbox[2], cur_block["bbox"][2]) - max(pt_bbox[0], cur_block["bbox"][0])

                if not same_row and -2.0 <= v_gap <= 1.15 * max(pt_h, prev_h) and similar_size and x_overlap > -20.0:
                    cur_block["lines"].append(line_obj)
                    cur_block["bbox"] = (
                        min(cur_block["bbox"][0], pt_bbox[0]),
                        min(cur_block["bbox"][1], pt_bbox[1]),
                        max(cur_block["bbox"][2], pt_bbox[2]),
                        max(cur_block["bbox"][3], pt_bbox[3]),
                    )
                else:
                    blocks.append(cur_block)
                    cur_block = {"bbox": pt_bbox, "lines": [line_obj]}

            if cur_block is not None:
                blocks.append(cur_block)

        blocks.sort(key=lambda b: (round(b["bbox"][1] / 4.0), b["bbox"][0]))
        return blocks
