"""Visual asset detection and cropping."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import fitz

from .text_utils import slugify


def extract_visual_assets(
    doc: fitz.Document,
    source_stem: str,
    assets_dir: Path,
    render_scale: float = 2.0,
    max_assets_per_page: int = 3,
) -> list[dict[str, Any]]:
    assets_dir.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []

    for page_index, page in enumerate(doc, start=1):
        boxes = _visual_boxes(page, max_assets_per_page=max_assets_per_page)
        for asset_index, item in enumerate(boxes, start=1):
            rect = item["rect"]
            asset_id = f"{slugify(source_stem)}-p{page_index:03d}-a{asset_index:02d}"
            filename = f"{asset_id}.png"
            output_path = assets_dir / filename
            _save_crop(page, rect, output_path, render_scale)
            records.append(
                {
                    "id": asset_id,
                    "type": item["type"],
                    "page": page_index,
                    "bbox": [round(rect.x0, 2), round(rect.y0, 2), round(rect.x1, 2), round(rect.y1, 2)],
                    "file": str(output_path.relative_to(assets_dir.parent.parent)),
                    "associated_question_id": None,
                    "confidence": item["confidence"],
                }
            )
    return records


def associate_assets(questions: list[dict[str, Any]], assets: list[dict[str, Any]]) -> None:
    for asset in assets:
        asset_page = asset["page"]
        asset_bbox = asset["bbox"]
        asset_cx = (asset_bbox[0] + asset_bbox[2]) / 2
        asset_cy = (asset_bbox[1] + asset_bbox[3]) / 2
        best: tuple[float, dict[str, Any]] | None = None

        for question in questions:
            for region in question.get("layout_regions", []):
                if int(region["page"]) != asset_page:
                    continue
                x0, y0, x1, y1 = region["x0"], region["y0"], region["x1"], region["y1"]
                if not (x0 <= asset_cx <= x1):
                    continue
                vertical_penalty = 0.0
                if asset_cy < y0:
                    vertical_penalty = y0 - asset_cy
                elif asset_cy > y1:
                    vertical_penalty = asset_cy - y1
                score = vertical_penalty + abs(asset_cx - ((x0 + x1) / 2)) * 0.05
                if best is None or score < best[0]:
                    best = (score, question)

        if best:
            question = best[1]
            asset["associated_question_id"] = question["id"]
            question["assets"].append(asset["id"])


def _visual_boxes(page: fitz.Page, max_assets_per_page: int) -> list[dict[str, Any]]:
    page_area = page.rect.width * page.rect.height
    image_boxes = _image_boxes(page, page_area)
    drawing_boxes = _drawing_boxes(page, page_area)
    combined = _drop_overlaps(image_boxes + drawing_boxes)
    combined.sort(key=lambda item: _area(item["rect"]), reverse=True)
    return combined[:max_assets_per_page]


def _image_boxes(page: fitz.Page, page_area: float) -> list[dict[str, Any]]:
    raw_rects: list[fitz.Rect] = []
    page_dict = page.get_text("dict")
    for block in page_dict.get("blocks", []):
        if block.get("type") != 1:
            continue
        rect = fitz.Rect(block["bbox"])
        ratio = _area(rect) / page_area
        if ratio < 0.004 or ratio > 0.85:
            continue
        raw_rects.append(rect)

    if _looks_like_page_image_mosaic(raw_rects, page.rect, page_area):
        union = raw_rects[0]
        for rect in raw_rects[1:]:
            union = union | rect
        return [{"rect": _expand(union, page.rect, 4), "type": "page_image_mosaic", "confidence": 0.74}]

    boxes: list[dict[str, Any]] = []
    for rect in raw_rects:
        aspect = max(rect.width / max(rect.height, 1), rect.height / max(rect.width, 1))
        if aspect > 14:
            continue
        boxes.append({"rect": _expand(rect, page.rect, 6), "type": "embedded_image", "confidence": 0.9})
    return boxes


def _looks_like_page_image_mosaic(rects: list[fitz.Rect], page_rect: fitz.Rect, page_area: float) -> bool:
    if len(rects) < 4:
        return False
    union = rects[0]
    for rect in rects[1:]:
        union = union | rect
    if _area(union) / page_area < 0.65:
        return False
    full_width_strips = sum(1 for rect in rects if rect.width >= page_rect.width * 0.85)
    return full_width_strips >= max(4, len(rects) // 2)


def _drawing_boxes(page: fitz.Page, page_area: float) -> list[dict[str, Any]]:
    rects: list[fitz.Rect] = []
    for drawing in page.get_drawings():
        rect = fitz.Rect(drawing.get("rect", fitz.Rect()))
        if rect.is_empty or rect.is_infinite:
            continue
        if rect.width < 12 and rect.height < 12:
            continue
        ratio = _area(rect) / page_area
        if ratio > 0.7:
            continue
        rects.append(rect)

    groups: list[fitz.Rect] = []
    for rect in sorted(rects, key=lambda item: (item.y0, item.x0)):
        added = False
        for index, group in enumerate(groups):
            if _near(group, rect):
                groups[index] = group | rect
                added = True
                break
        if not added:
            groups.append(rect)

    boxes: list[dict[str, Any]] = []
    for rect in groups:
        ratio = _area(rect) / page_area
        if ratio < 0.006 or ratio > 0.65:
            continue
        if rect.width < 35 or rect.height < 25:
            continue
        boxes.append({"rect": _expand(rect, page.rect, 8), "type": "vector_drawing_cluster", "confidence": 0.68})
    return boxes


def _near(left: fitz.Rect, right: fitz.Rect) -> bool:
    vertical_gap = max(0.0, max(left.y0, right.y0) - min(left.y1, right.y1))
    horizontal_gap = max(0.0, max(left.x0, right.x0) - min(left.x1, right.x1))
    if vertical_gap <= 18 and horizontal_gap <= 50:
        return True
    if horizontal_gap <= 12 and vertical_gap <= 65:
        return True
    return False


def _drop_overlaps(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    kept: list[dict[str, Any]] = []
    for item in items:
        rect = item["rect"]
        duplicate = False
        for existing in kept:
            overlap = rect & existing["rect"]
            if overlap.is_empty:
                continue
            overlap_ratio = _area(overlap) / min(_area(rect), _area(existing["rect"]))
            if overlap_ratio > 0.6:
                duplicate = True
                break
        if not duplicate:
            kept.append(item)
    return kept


def _expand(rect: fitz.Rect, page_rect: fitz.Rect, margin: float) -> fitz.Rect:
    expanded = fitz.Rect(rect.x0 - margin, rect.y0 - margin, rect.x1 + margin, rect.y1 + margin)
    return expanded & page_rect


def _save_crop(page: fitz.Page, rect: fitz.Rect, output_path: Path, render_scale: float) -> None:
    matrix = fitz.Matrix(render_scale, render_scale)
    pixmap = page.get_pixmap(matrix=matrix, clip=rect, alpha=False)
    pixmap.save(output_path)


def _area(rect: fitz.Rect) -> float:
    if hasattr(rect, "get_area"):
        return float(rect.get_area())
    return max(0.0, float(rect.width) * float(rect.height))
