"""Vision-language-model triage of failed sequence windows."""
from __future__ import annotations

import base64
import io
import json
import re
from pathlib import Path

from PIL import Image

LABEL_DESC = {
    "motion_blur": "fast motion smears the image",
    "low_texture": "blank walls or floor, very little to track",
    "illumination": "too dark, overexposed, or flickering",
    "handling_event": "drone picked up, set down, or carried by a person",
    "no_visual_cause": "frames look fine; suspect estimator, config or timing",
    "unclear": "frames are ambiguous or mixed causes",
}
LABELS = list(LABEL_DESC)

PROMPT = """You are triaging a visual-inertial odometry failure.
The image is a contact sheet of consecutive frames from the LEFT camera, in time
order, left to right and top to bottom, covering a window where position error grew.
Context: sequence={sequence}, window={t0:.1f}s to {t1:.1f}s, peak error={peak:.2f} m.

Pick exactly ONE label for the most likely visual cause:
{label_help}

Rules: judge only from what is visible in the frames. Do not guess from the
sequence name. Reply with JSON only, no prose:
{{"label": "<label>", "confidence": <0..1>, "evidence": "<max 2 sentences>"}}"""

LABEL_HELP = "\n".join(f"- {k}: {v}" for k, v in LABEL_DESC.items())


def make_contact_sheet(paths: list[Path], cols: int = 4,
                       tile: tuple[int, int] = (376, 240)) -> bytes:
    """Tile frames into one PNG. One image per call keeps cost and latency down."""
    rows = (len(paths) + cols - 1) // cols
    sheet = Image.new("L", (cols * tile[0], rows * tile[1]))
    for k, p in enumerate(paths):
        im = Image.open(p).convert("L").resize(tile)
        sheet.paste(im, ((k % cols) * tile[0], (k // cols) * tile[1]))
    buf = io.BytesIO()
    sheet.save(buf, format="PNG")
    return buf.getvalue()


def parse_verdict(text: str) -> dict:
    """Extract and validate the JSON verdict. Raises ValueError on anything odd."""
    m = re.search(r"\{.*\}", text, flags=re.S)
    if not m:
        raise ValueError(f"no JSON object in reply: {text[:80]!r}")
    obj = json.loads(m.group(0))
    if obj.get("label") not in LABELS:
        raise ValueError(f"label not in taxonomy: {obj.get('label')!r}")
    conf = float(obj.get("confidence", 0.0))
    if not 0.0 <= conf <= 1.0:
        raise ValueError(f"confidence out of range: {conf}")
    return {"label": obj["label"], "confidence": conf,
            "evidence": str(obj.get("evidence", ""))[:400]}


def judge_window(client, model: str, png: bytes, sequence: str,
                 t0: float, t1: float, peak: float, max_retries: int = 2) -> dict:
    """`client` is anything with .messages.create (the Anthropic SDK client, or a fake)."""
    prompt = PROMPT.format(sequence=sequence, t0=t0, t1=t1, peak=peak,
                           label_help=LABEL_HELP)
    content = [
        {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                     "data": base64.b64encode(png).decode()}},
        {"type": "text", "text": prompt},
    ]
    last: Exception | None = None
    for _ in range(max_retries + 1):
        resp = client.messages.create(model=model, max_tokens=300,
                                      messages=[{"role": "user", "content": content}])
        try:
            return parse_verdict(reply_text(resp))
        except (ValueError, json.JSONDecodeError) as exc:
            last = exc
    return {"label": "unclear", "confidence": 0.0, "evidence": f"parse failure: {last}"}


def reply_text(resp) -> str:
    """Text of a reply. Models with thinking return thinking blocks (no .text) before the answer,
    so take only text blocks. Fakes without a .type count as text."""
    return "".join(b.text for b in resp.content if getattr(b, "type", "text") == "text")


# Thinking tokens count toward max_tokens and are billed as output, so leave room and keep the
# effort low: this is a classification of one image, not a reasoning task.
MAX_TOKENS = 1500
EFFORT = "low"
REQUEST_SETTINGS_ID = f"max_tokens={MAX_TOKENS};effort={EFFORT}"
PROMPT_VERSION = "v1"

LABEL_DESC_V1 = {
    "motion_blur": "fast motion smears the image; streaked edges across several consecutive frames",
    "low_texture": "little to track; a blank wall or floor fills most of the frame",
    "illumination": "too dark, overexposed or flickering; washed out or crushed regions, or brightness changing between frames",
    "handling_event": "the camera is picked up, set down or carried; sudden large view changes",
    "no_visual_cause": "the frames look fine (sharp, well exposed, textured); any problem would come from the estimator, configuration or timing",
    "unclear": "ambiguous or mixed causes; use sparingly",
}
LABEL_HELP_V1 = "\n".join(f"- {k}: {v}" for k, v in LABEL_DESC_V1.items())

# V2 changes ONLY low_texture. Dev finding (2026-12-01): V1 called low_texture 15 times against 5
# human labels; in the sheets inspected, one big blank panel or curtain filled part of the frame
# while the rest of the scene had plenty to track. Everything else is word for word V1.
LABEL_DESC_V2 = {**LABEL_DESC_V1, "low_texture": (
    "little to track in the whole view: blank walls, floor or panels fill most of the frame and "
    "almost nothing else with texture is visible. A large blank area covering only part of the "
    "frame does not count when the rest of the scene has plenty of texture to track")}
LABEL_HELP_V2 = "\n".join(f"- {k}: {v}" for k, v in LABEL_DESC_V2.items())

PROMPT_V1 = """The image is one contact sheet of 12 frames from the left camera of a drone,
covering about 5 seconds, in time order: left to right, top to bottom. A visual-inertial
odometry system estimates the drone's motion from images like these.

Pick exactly ONE label for the most plausible visual cause of tracking trouble that you can see
in the frames:
{label_help}

Rules: judge only from what is visible in the 12 frames. If the frames look fine, choose
no_visual_cause. Choose unclear only if you cannot decide. Reply with JSON only, no prose:
{{"label": "<label>", "confidence": <0..1>, "evidence": "<max 2 sentences>"}}""".format(
    label_help=LABEL_HELP_V1)

PROMPT_V2 = PROMPT_V1.replace(LABEL_HELP_V1, LABEL_HELP_V2)
assert PROMPT_V2 != PROMPT_V1

PROMPTS = {"v1": PROMPT_V1, "v2": PROMPT_V2}


def get_prompt(version: str) -> str:
    if version not in PROMPTS:
        raise ValueError(f"unknown prompt version {version!r}; known: {sorted(PROMPTS)}")
    return PROMPTS[version]


def cache_prompt(version: str) -> str:
    """Cache-key text for one prompt version; changes with the prompt and any request setting."""
    return get_prompt(version) + "\n#" + REQUEST_SETTINGS_ID


CACHE_PROMPT = cache_prompt("v1")  # unchanged, so the V1 cache stays valid


def judge_sheet(client, model: str, png: bytes, max_retries: int = 2,
                prompt_version: str = "v1") -> dict:
    """Frames-only judging of one contact sheet. Every client call is a billable call, so each
    retry goes through `client` (the runner counts them). Parse failures become unclear with
    ok=False and are not trusted as a verdict."""
    content = [
        {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                     "data": base64.b64encode(png).decode()}},
        {"type": "text", "text": get_prompt(prompt_version)},
    ]
    last = None
    for _ in range(max_retries + 1):
        resp = client.messages.create(model=model, max_tokens=MAX_TOKENS,
                                      extra_body={"output_config": {"effort": EFFORT}},
                                      messages=[{"role": "user", "content": content}])
        try:
            return {**parse_verdict(reply_text(resp)), "ok": True}
        except (ValueError, json.JSONDecodeError) as exc:
            last = exc
    return {"label": "unclear", "confidence": 0.0, "evidence": f"parse failure: {last}"[:400],
            "ok": False}
