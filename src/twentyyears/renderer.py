from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .config import Settings
from .categories import CATEGORIES

WIDTH, HEIGHT = 1080, 1350
BG = (246, 240, 226)
INK = (33, 38, 42)
MUTED = (105, 99, 88)
ACCENT = (164, 73, 48)


def _font(settings: Settings, size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [settings.font_path]
    if bold:
        candidates += [
            r"C:\Windows\Fonts\malgunbd.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            "/usr/share/fonts/truetype/nanum/NanumBarunGothicBold.ttf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        ]
    else:
        candidates += [
            r"C:\Windows\Fonts\malgun.ttf",
            r"C:\Windows\Fonts\arial.ttf",
            "/usr/share/fonts/truetype/nanum/NanumBarunGothic.ttf",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    for path in candidates:
        try:
            if path and Path(path).exists():
                return ImageFont.truetype(path, size=size)
        except OSError:
            continue
    raise FileNotFoundError("한글 폰트를 찾지 못했습니다. .env의 FONT_PATH에 한글 TTF/OTF 경로를 지정하세요.")


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in str(text).split("\n"):
        words = paragraph.split()
        current = ""
        for word in words:
            trial = f"{current} {word}".strip()
            if draw.textbbox((0, 0), trial, font=font)[2] <= max_width:
                current = trial
                continue
            if current:
                lines.append(current)
                current = ""
            # A single long token (or Korean text with no spaces) is broken by characters.
            token_line = ""
            for char in word:
                char_trial = token_line + char
                if draw.textbbox((0, 0), char_trial, font=font)[2] <= max_width:
                    token_line = char_trial
                else:
                    if token_line:
                        lines.append(token_line)
                    token_line = char
            current = token_line
        if current:
            lines.append(current)
    return lines


def _draw_wrapped(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, font: ImageFont.FreeTypeFont,
                  fill: tuple[int, int, int], max_width: int, line_gap: int = 18, max_lines: int = 8) -> int:
    x, y = xy
    lines = _wrap(draw, text, font, max_width)[:max_lines]
    for line in lines:
        draw.text((x, y), line, font=font, fill=fill)
        y += font.size + line_gap
    return y


def _load_image(path: str | None) -> Image.Image | None:
    if not path:
        return None
    candidate = Path(path)
    if not candidate.exists():
        return None
    try:
        with Image.open(candidate) as im:
            return ImageOps.exif_transpose(im).convert("RGB")
    except Exception:
        return None


def render_slide(settings: Settings, draft: dict[str, Any], slide: dict[str, Any], slide_no: int,
                 total: int, image_by_id: dict[int, dict[str, Any]], out_path: Path,
                 record_by_id: dict[int, dict[str, Any]] | None = None) -> None:
    canvas = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(canvas)

    # Subtle paper-like rules, deterministic and template-consistent.
    draw.rectangle((44, 44, WIDTH - 44, HEIGHT - 44), outline=(209, 197, 174), width=2)
    draw.text((82, 78), "20 YEARS AGO", font=_font(settings, 25, True), fill=ACCENT)
    category_label = CATEGORIES.get(draft.get("category", ""), draft.get("category", "").upper())
    draw.text((82, 116), f"기준 날짜 {draft.get('target_date', '')}  |  {category_label}",
              font=_font(settings, 21), fill=MUTED)
    draw.line((82, 162, WIDTH - 82, 162), fill=(183, 168, 143), width=2)

    title_font = _font(settings, 58, True)
    body_font = _font(settings, 34)
    small_font = _font(settings, 20)

    y = 205
    y = _draw_wrapped(draw, (82, y), slide.get("title", ""), title_font, INK, WIDTH - 164, 12, 2)
    y += 20
    date_label = slide.get("date_label") or draft.get("target_date", "")
    if date_label:
        draw.text((84, y), str(date_label), font=_font(settings, 23, True), fill=ACCENT)
        y += 58

    image_id = slide.get("image_asset_id")
    asset = image_by_id.get(int(image_id)) if image_id is not None else None
    image = _load_image(asset.get("local_path") if asset and asset.get("approved_for_use") else None)
    if image:
        image = ImageOps.fit(image, (WIDTH - 164, 410), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
        canvas.paste(image, (82, y))
        y += 440
        caption = slide.get("image_caption") or (asset.get("title") if asset else "")
        if asset:
            image_date_status = asset.get("image_date_status") or "UNVERIFIED"
            image_notes = {
                "VERIFIED_TARGET_DATE": "",
                "VERIFIED_2006": "자료 이미지 · 2006년 촬영",
                "VERIFIED_OTHER": "자료 이미지 · 다른 연도 촬영",
                "NOT_RELEVANT": "참고 이미지",
                "UNVERIFIED": "자료 이미지 · 촬영일 미확인",
            }
            note = image_notes.get(image_date_status, "자료 이미지 · 촬영일 미확인")
            if note:
                caption = f"{caption} | {note}" if caption else note
        if caption:
            draw.text((84, y - 18), str(caption)[:100], font=small_font, fill=MUTED)
            y += 28
    else:
        # Decorative divider panel when no licensed photo has been downloaded.
        draw.rounded_rectangle((82, y, WIDTH - 82, y + 175), radius=12, fill=(232, 222, 202), outline=(213, 198, 171), width=2)
        draw.text((116, y + 58), "ARCHIVE NOTE", font=_font(settings, 30, True), fill=ACCENT)
        draw.text((116, y + 108), "검증된 당시의 사진을 이곳에 배치합니다", font=_font(settings, 24), fill=MUTED)
        y += 195

    y = _draw_wrapped(draw, (84, y + 5), slide.get("body", ""), body_font, INK, WIDTH - 168, 14, 5)

    # Footer citation is derived from evidence IDs; full URLs/licenses are written to sources.json.
    evidence_ids = slide.get("evidence_record_ids", [])
    cited_records = [record_by_id[int(rid)] for rid in evidence_ids if record_by_id and int(rid) in record_by_id]
    if cited_records:
        publishers = list(dict.fromkeys((r.get("publisher") or r.get("source_name") or "자료 출처") for r in cited_records))
        source_line = "자료: " + ", ".join(publishers[:3])
    else:
        source_line = "자료 출처 확인 필요"
    source_line = source_line[:130]
    footer_y = HEIGHT - 178
    draw.line((82, footer_y - 22, WIDTH - 82, footer_y - 22), fill=(183, 168, 143), width=2)
    _draw_wrapped(draw, (84, footer_y), source_line, small_font, MUTED, WIDTH - 168, 6, 2)
    if asset and asset.get("approved_for_use"):
        credit = f"사진: {asset.get('artist') or '저작자 미상'} | {asset.get('license_short') or '라이선스 정보'} | Wikimedia Commons"
        _draw_wrapped(draw, (84, footer_y + 48), credit[:180], _font(settings, 17), MUTED, WIDTH - 168, 4, 1)
    draw.text((WIDTH - 180, HEIGHT - 75), f"{slide_no:02d} / {total:02d}", font=_font(settings, 23, True), fill=ACCENT)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG", optimize=True)
