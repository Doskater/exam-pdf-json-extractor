"""Question, option, and answer-key parsing heuristics."""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any

from .text_utils import clean_inline, clean_text, slugify


QUESTION_LINE_RE = re.compile(r"^\s*(\d{1,3})(?:[.)])\s+(.+)")
QUESTION_NUMBER_RE = re.compile(r"^\s*(\d{1,3})\s*$")
OPTION_RE = re.compile(r"(?<![A-Za-z0-9])([A-J])(?:\)|\.)(?:\s+)")
PISA_ITEM_RE = re.compile(r"\b(CMA\d{3}Q\d{2})\b")
ANSWER_KEY_ROW_RE = re.compile(r"\b(\d{1,3})\s+([A-J])\b")
SECTION_KEY_RE = re.compile(r"\b(English|Mathematics|Math|Reading|Science)\s+Scoring Key\b", re.I)


@dataclass
class TextLine:
    text: str
    page: int
    bbox: tuple[float, float, float, float]
    source: str = "embedded"

    @property
    def x0(self) -> float:
        return self.bbox[0]

    @property
    def y0(self) -> float:
        return self.bbox[1]

    @property
    def x1(self) -> float:
        return self.bbox[2]

    @property
    def y1(self) -> float:
        return self.bbox[3]

    @property
    def center_x(self) -> float:
        return (self.x0 + self.x1) / 2


@dataclass
class PageRecord:
    page: int
    width: float
    height: float
    rotation: int
    text: str
    text_source: str
    text_chars: int
    image_count: int
    drawing_count: int
    lines: list[TextLine] = field(default_factory=list)


@dataclass
class QuestionDraft:
    number: str
    label: str
    section: str
    source_type: str
    page_start: int
    page_end: int
    text: str
    regions: list[dict[str, float]]
    confidence: float
    notes: list[str] = field(default_factory=list)
    answer: dict[str, Any] | None = None


def parse_options(question_text: str) -> tuple[str, list[dict[str, str]]]:
    matches = list(OPTION_RE.finditer(question_text))
    if len(matches) < 2:
        return clean_inline(question_text), []

    prompt = clean_inline(question_text[: matches[0].start()])
    options: list[dict[str, str]] = []
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(question_text)
        option_text = clean_inline(question_text[start:end])
        if option_text:
            options.append({"label": match.group(1), "text": option_text})
    return prompt, options


def extract_answer_key(pages: list[PageRecord]) -> dict[str, dict[str, Any]]:
    answer_key: dict[str, dict[str, Any]] = {}
    current_section: str | None = None

    for page in pages:
        for line in clean_text(page.text).splitlines():
            section_match = SECTION_KEY_RE.search(line)
            if section_match:
                current_section = normalize_section(section_match.group(1))
                continue
            if not current_section:
                continue
            for row_match in ANSWER_KEY_ROW_RE.finditer(line):
                number, answer = row_match.groups()
                key = answer_key_id(current_section, number)
                answer_key[key] = {
                    "value": answer,
                    "source": "answer_key",
                    "page": page.page,
                    "confidence": 0.86,
                }
    return answer_key


def answer_key_id(section: str, number: str | int) -> str:
    return f"{normalize_section(section).lower()}:{int(number)}"


def normalize_section(value: str) -> str:
    value = clean_inline(value)
    lower = value.lower()
    if "english" in lower:
        return "English"
    if "math" in lower:
        return "Mathematics"
    if "reading" in lower:
        return "Reading"
    if "science" in lower:
        return "Science"
    if "physics" in lower:
        return "Cambridge IGCSE Physics"
    if "mathematics" in lower or "0580" in lower:
        return "Cambridge IGCSE Mathematics"
    if "pisa" in lower:
        return "PISA Mathematics"
    return value or "Unknown"


def detect_section(page: PageRecord, current_section: str | None) -> str | None:
    text = page.text
    normalized = clean_inline(text)

    if re.search(r"\bENGLISH TEST\b", normalized):
        return "English"
    if re.search(r"\bMATHEMATICS TEST\b", normalized):
        return "Mathematics"
    if re.search(r"\bREADING TEST\b", normalized):
        return "Reading"
    if re.search(r"\bSCIENCE TEST\b", normalized):
        return "Science"
    if "Reading and Writing" in normalized and "Module" in normalized:
        module = _module_number(normalized)
        return f"SAT Reading and Writing Module {module}" if module else "SAT Reading and Writing"
    if "For multiple-choice questions" in normalized and "student-produced response" in normalized:
        module = _module_number(normalized)
        return f"SAT Math Module {module}" if module else "SAT Math"
    if "PHYSICS 0625" in normalized:
        return "Cambridge IGCSE Physics"
    if "MATHEMATICS 0580" in normalized:
        return "Cambridge IGCSE Mathematics"
    if "Edexcel Higher Tier" in normalized or "Paper 1 (Non Calculator)" in normalized:
        return "Edexcel Mathematics"
    if "Mathematics November" in normalized and "Paper 1" in normalized:
        return "Edexcel Mathematics"
    if "PISA 2022" in normalized or "Released Units" in normalized:
        return "PISA Mathematics"

    return current_section


def _module_number(text: str) -> str | None:
    match = re.search(r"\bModule\s+([12])\b", text)
    return match.group(1) if match else None


def extract_questions(source_stem: str, pages: list[PageRecord]) -> list[dict[str, Any]]:
    if any("PISA 2022" in page.text for page in pages):
        drafts = extract_pisa_items(pages)
    else:
        drafts = extract_numeric_questions(pages)

    answer_key = extract_answer_key(pages)
    records: list[dict[str, Any]] = []
    seen_ids: dict[str, int] = {}

    for draft in drafts:
        answer = draft.answer
        if answer is None and draft.number.isdigit():
            lookup_sections = [draft.section, normalize_section(draft.section)]
            for section in lookup_sections:
                key = answer_key_id(section, draft.number)
                if key in answer_key:
                    answer = answer_key[key]
                    break

        prompt, options = parse_options(draft.text)
        confidence = draft.confidence
        notes = list(draft.notes)
        if options:
            confidence = min(0.95, confidence + 0.08)
        if answer:
            confidence = min(0.98, confidence + 0.05)
        if not options and draft.source_type == "numeric":
            notes.append("No multiple-choice options detected; likely open-response or layout review needed.")
            confidence = min(confidence, 0.72)

        base_id = f"{slugify(source_stem)}-{slugify(draft.section)}-{slugify(draft.label)}"
        count = seen_ids.get(base_id, 0) + 1
        seen_ids[base_id] = count
        question_id = base_id if count == 1 else f"{base_id}-{count}"

        records.append(
            {
                "id": question_id,
                "number": draft.number,
                "label": draft.label,
                "section": draft.section,
                "source_type": draft.source_type,
                "page_start": draft.page_start,
                "page_end": draft.page_end,
                "page_span": list(range(draft.page_start, draft.page_end + 1)),
                "prompt": prompt,
                "options": options,
                "answer": answer,
                "assets": [],
                "layout_regions": draft.regions,
                "confidence": round(confidence, 2),
                "extraction_notes": sorted(set(notes)),
            }
        )
    return records


def extract_numeric_questions(pages: list[PageRecord]) -> list[QuestionDraft]:
    drafts: list[QuestionDraft] = []
    current_section: str | None = None
    last_draft: QuestionDraft | None = None

    for page in pages:
        current_section = detect_section(page, current_section)
        if not _question_page_allowed(page, current_section):
            continue

        markers = _find_question_markers(page, current_section)
        if markers:
            for marker_index, marker in enumerate(markers):
                column = _column_bounds(page, markers, marker)
                next_y = _next_marker_y(markers, marker_index, column)
                segment_lines = _lines_for_marker(page, marker, column, next_y)
                text = _segment_text(marker, segment_lines)
                if len(clean_inline(text)) < 20:
                    continue
                draft = QuestionDraft(
                    number=marker["number"],
                    label=f"q{marker['number']}",
                    section=current_section or "Unknown",
                    source_type="numeric",
                    page_start=page.page,
                    page_end=page.page,
                    text=text,
                    regions=[
                        {
                            "page": page.page,
                            "x0": column[0],
                            "y0": marker["bbox"][1],
                            "x1": column[1],
                            "y1": next_y or page.height - 55,
                        }
                    ],
                    confidence=0.72 if page.text_source == "ocr" else 0.79,
                    notes=[] if page.text_source == "embedded" else ["Question was extracted from OCR text."],
                )
                drafts.append(draft)
                last_draft = draft
            continue

        if last_draft and _looks_like_continuation_page(page):
            continuation = _page_body_text(page)
            if continuation:
                last_draft.text = f"{last_draft.text}\n{continuation}"
                last_draft.page_end = page.page
                last_draft.regions.append(
                    {
                        "page": page.page,
                        "x0": 0.0,
                        "y0": 55.0,
                        "x1": page.width,
                        "y1": page.height - 55,
                    }
                )
                last_draft.notes.append("Question appears to continue across pages.")

    return drafts


def extract_pisa_items(pages: list[PageRecord]) -> list[QuestionDraft]:
    page_texts = [(page.page, page.text) for page in pages]
    joined_parts: list[str] = []
    offsets: list[tuple[int, int]] = []
    cursor = 0
    for page_num, text in page_texts:
        marker = f"\n[[PAGE {page_num}]]\n"
        joined_parts.append(marker)
        cursor += len(marker)
        offsets.append((cursor, page_num))
        joined_parts.append(text)
        cursor += len(text)
    joined = "\n".join(joined_parts)
    matches = list(PISA_ITEM_RE.finditer(joined))
    drafts: list[QuestionDraft] = []
    seen: set[str] = set()
    item_starts: list[dict[str, Any]] = []

    for match in matches:
        item_id = match.group(1)
        start = match.start()
        segment_head = clean_text(joined[start : start + 260])
        page_start = _page_at_offset(offsets, start)
        if item_id in seen:
            continue
        if page_start < 6 or re.match(rf"{re.escape(item_id)}\s*[. ]{{5,}}", segment_head):
            continue
        seen.add(item_id)
        item_starts.append({"item_id": item_id, "start": start, "page_start": page_start})

    for index, item in enumerate(item_starts):
        item_id = item["item_id"]
        start = item["start"]
        end = item_starts[index + 1]["start"] if index + 1 < len(item_starts) else len(joined)
        segment = clean_text(joined[start:end])
        page_start = item["page_start"]
        page_end = _page_at_offset(offsets, end)
        answer = _extract_pisa_answer(segment, page_start)
        notes = []
        confidence = 0.83
        if answer is None:
            notes.append("No explicit PISA answer/rubric sentence detected near item.")
            confidence = 0.72
        drafts.append(
            QuestionDraft(
                number=item_id,
                label=item_id,
                section="PISA Mathematics",
                source_type="pisa_item",
                page_start=page_start,
                page_end=page_end,
                text=segment,
                regions=[
                    {
                        "page": page_start,
                        "x0": 0.0,
                        "y0": 55.0,
                        "x1": 612.0,
                        "y1": 737.0,
                    }
                ],
                confidence=confidence,
                notes=notes,
                answer=answer,
            )
        )
    return drafts


def _extract_pisa_answer(segment: str, page: int) -> dict[str, Any] | None:
    patterns = [
        r"The correct answer[^.]*\.",
        r"Answer\s+([^\n]{1,180})",
        r"Full Credit:\s*([^\n]{1,220})",
    ]
    for pattern in patterns:
        match = re.search(pattern, segment, re.I)
        if match:
            value = match.group(0) if match.lastindex is None else match.group(1)
            return {
                "value": clean_inline(value),
                "source": "rubric_text",
                "page": page,
                "confidence": 0.82,
            }
    return None


def _page_at_offset(offsets: list[tuple[int, int]], offset: int) -> int:
    current = offsets[0][1] if offsets else 1
    for start, page_num in offsets:
        if start > offset:
            break
        current = page_num
    return current


def _question_page_allowed(page: PageRecord, current_section: str | None) -> bool:
    text = clean_inline(page.text)
    if not current_section:
        return False
    if "Scoring Key" in text or "How to Score" in text or "Scale Score Conversion" in text:
        return False
    if "Scoring the Practice" in text or "Practice Answer Document" in text:
        return False
    if "ACT Education Corp" in text and page.page >= 60:
        return False
    if page.page == 1 and "cover" in text.lower():
        return False
    return True


def _find_question_markers(page: PageRecord, current_section: str | None) -> list[dict[str, Any]]:
    markers: list[dict[str, Any]] = []
    for line in page.lines:
        text = clean_inline(line.text)
        if not text:
            continue
        if line.y0 < 55 or line.y0 > page.height - 70:
            continue

        match = QUESTION_LINE_RE.match(text)
        number: str | None = None
        remainder = ""
        if match:
            number = match.group(1)
            remainder = match.group(2)
        else:
            number_match = QUESTION_NUMBER_RE.match(text)
            if number_match:
                if _section_uses_dotted_question_numbers(current_section):
                    continue
                number = number_match.group(1)

        if number is None:
            continue
        if not _marker_position_allowed(page, line, text):
            continue
        if not _marker_number_allowed(int(number)):
            continue
        markers.append(
            {
                "number": number,
                "text": text,
                "remainder": remainder,
                "bbox": line.bbox,
                "center_x": line.center_x,
                "source": line.source,
            }
        )

    deduped: list[dict[str, Any]] = []
    for marker in sorted(markers, key=lambda item: (item["bbox"][1], item["bbox"][0])):
        if deduped and marker["number"] == deduped[-1]["number"] and abs(marker["bbox"][1] - deduped[-1]["bbox"][1]) < 4:
            continue
        deduped.append(marker)
    return deduped


def _section_uses_dotted_question_numbers(section: str | None) -> bool:
    return (section or "") in {"English", "Mathematics", "Reading", "Science"}


def _marker_position_allowed(page: PageRecord, line: TextLine, text: str) -> bool:
    if text.startswith("Page "):
        return False
    if line.x0 <= 70:
        return True
    if line.x0 >= page.width / 2 - 20:
        return True
    return False


def _marker_number_allowed(number: int) -> bool:
    return 1 <= number <= 200


def _column_bounds(page: PageRecord, markers: list[dict[str, Any]], marker: dict[str, Any]) -> tuple[float, float]:
    has_right = any(item["center_x"] > page.width / 2 for item in markers)
    has_left = any(item["center_x"] < page.width / 2 for item in markers)
    if has_left and has_right:
        if marker["center_x"] < page.width / 2:
            return (0.0, page.width / 2)
        return (page.width / 2, page.width)
    return (0.0, page.width)


def _next_marker_y(
    markers: list[dict[str, Any]],
    marker_index: int,
    column: tuple[float, float],
) -> float | None:
    x0, x1 = column
    for candidate in markers[marker_index + 1 :]:
        if x0 <= candidate["center_x"] <= x1:
            return candidate["bbox"][1] - 2
    return None


def _lines_for_marker(
    page: PageRecord,
    marker: dict[str, Any],
    column: tuple[float, float],
    next_y: float | None,
) -> list[TextLine]:
    x0, x1 = column
    lower_y = marker["bbox"][1] + 1
    upper_y = next_y or page.height - 55
    lines: list[TextLine] = []
    for line in sorted(page.lines, key=lambda item: (item.y0, item.x0)):
        text = clean_inline(line.text)
        if not text:
            continue
        if line.y0 < lower_y or line.y0 >= upper_y:
            continue
        if not (x0 <= line.center_x <= x1):
            continue
        if _is_noise_line(text):
            continue
        if QUESTION_NUMBER_RE.match(text) and abs(line.y0 - marker["bbox"][1]) > 2:
            continue
        lines.append(line)
    return lines


def _segment_text(marker: dict[str, Any], lines: list[TextLine]) -> str:
    parts: list[str] = []
    if marker["remainder"]:
        parts.append(marker["remainder"])
    for line in lines:
        text = clean_inline(line.text)
        if text == marker["text"]:
            continue
        parts.append(text)
    return clean_text("\n".join(parts))


def _is_noise_line(text: str) -> bool:
    lower = text.lower()
    if not text:
        return True
    if "unauthorized copying" in lower:
        return True
    if "go on to the next page" in lower:
        return True
    if "continue" == lower:
        return True
    if "©" in text or "all rights reserved" in lower:
        return True
    if re.fullmatch(r"\d+\s+\d+", text):
        return True
    if re.fullmatch(r"[-~.\s]+", text):
        return True
    return False


def _looks_like_continuation_page(page: PageRecord) -> bool:
    body = _page_body_text(page)
    if not body:
        return False
    first = body.splitlines()[0]
    if first.startswith("("):
        return True
    return bool(re.search(r"\bFig\.\s+\d+\.\d+", body[:300]))


def _page_body_text(page: PageRecord) -> str:
    lines = []
    for line in sorted(page.lines, key=lambda item: (item.y0, item.x0)):
        text = clean_inline(line.text)
        if line.y0 < 55 or line.y0 > page.height - 55:
            continue
        if _is_noise_line(text):
            continue
        lines.append(text)
    return clean_text("\n".join(lines))
