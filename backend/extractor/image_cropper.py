from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import pymupdf


@dataclass
class SpatialSpan:
    page_idx: int
    col_x0: float
    col_x1: float
    y_start: float
    y_end: float


def _rects_overlap_region(
    rx0: float,
    ry0: float,
    rx1: float,
    ry1: float,
    region: SpatialSpan,
) -> bool:
    cx = (rx0 + rx1) / 2.0
    cy = (ry0 + ry1) / 2.0
    if cx < region.col_x0 - 8.0 or cx > region.col_x1 + 8.0:
        return False
    if cy < region.y_start - 4.0 or cy > region.y_end + 8.0:
        return False
    return True


def crop_question_image(
    doc: pymupdf.Document,
    questao_id: str,
    regions: list[SpatialSpan],
    output_dir: Path,
) -> str | None:
    """
    Detect embedded raster images or significant vector diagrams/tables within a question's
    spatial envelope, render at 200 DPI, save to data/assets/images/<id>.png and return '<id>.png'.
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    best_page_idx: int | None = None
    best_rect: pymupdf.Rect | None = None
    best_area = 0.0

    for reg in regions:
        page = doc[reg.page_idx]
        pw, ph = page.rect.width, page.rect.height
        page_area = pw * ph
        candidates: list[pymupdf.Rect] = []

        # 1. Raster images embedded in page
        for img_info in page.get_image_info():
            bbox = img_info.get("bbox")
            if not bbox:
                continue
            rx0, ry0, rx1, ry1 = bbox
            rw, rh = rx1 - rx0, ry1 - ry0
            # Skip tiny icons/watermarks or full-page background scans
            if rw < 28 or rh < 22 or (rw * rh) > 0.65 * page_area:
                continue
            if _rects_overlap_region(rx0, ry0, rx1, ry1, reg):
                candidates.append(pymupdf.Rect(rx0, ry0, rx1, ry1))

        # 2. Vector drawings (diagrams, tables, charts, logic circuits)
        vec_boxes: list[pymupdf.Rect] = []
        for dr in page.get_drawings():
            r = dr.get("rect")
            if not r:
                continue
            rw, rh = r.x1 - r.x0, r.y1 - r.y0
            # Ignore full-width area banners, page borders, or simple underlines/hairlines
            if rw > 0.55 * pw and rh < 44.0:
                continue
            if (rw * rh) > 0.60 * page_area:
                continue
            if rw < 4.0 and rh < 4.0:
                continue
            if rh < 3.5 and rw > 15.0:  # simple horizontal underline
                continue
            if _rects_overlap_region(r.x0, r.y0, r.x1, r.y1, reg):
                vec_boxes.append(pymupdf.Rect(r.x0, r.y0, r.x1, r.y1))

        # Cluster nearby vector primitives into a composite diagram/table bounding box
        if len(vec_boxes) >= 3:
            union_r = vec_boxes[0]
            for vb in vec_boxes[1:]:
                union_r |= vb
            uw, uh = union_r.width, union_r.height
            if uw >= 48.0 and uh >= 32.0 and (uw * uh) >= 2200.0:
                candidates.append(union_r)

        if not candidates:
            continue

        merged = candidates[0]
        for c in candidates[1:]:
            merged |= c

        area = merged.width * merged.height
        if merged.width >= 32.0 and merged.height >= 24.0 and area > best_area:
            pad = 6.0
            clipped = pymupdf.Rect(
                max(reg.col_x0 - 4.0, merged.x0 - pad),
                max(reg.y_start - 2.0, merged.y0 - pad),
                min(reg.col_x1 + 4.0, merged.x1 + pad),
                min(reg.y_end + 4.0, merged.y1 + pad),
            ) & page.rect
            if clipped.width >= 30.0 and clipped.height >= 22.0:
                best_area = area
                best_page_idx = reg.page_idx
                best_rect = clipped

    if best_page_idx is None or best_rect is None:
        return None

    pix = doc[best_page_idx].get_pixmap(clip=best_rect, dpi=200)
    filename = f"{questao_id}.png"
    out_path = output_dir / filename
    pix.save(str(out_path))
    return filename
