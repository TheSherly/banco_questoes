from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
import yaml

from backend.extractor.image_cropper import SpatialSpan
from backend.extractor.layout_reader import LayoutLine


QUESTION_START_RE = re.compile(r"^(?:QUEST[ÃA]O\s+)?0?(\d{1,2})\s*[-–—.)]\s+(\S.*)$", re.I)
OPTION_START_RE = re.compile(r"^([A-E])\s*\)\s*(.*)$")
INLINE_OPTION_SPLIT_RE = re.compile(r"(?<=\s)([B-E])\s*\)\s+")


@dataclass
class ParsedQuestion:
    numero: int
    area_conhecimento: str
    topicos: list[str]
    texto_apoio: str | None
    enunciado: str
    alternativas: dict[str, str]
    pagina_pdf: int  # 1-based page number
    spatial_spans: list[SpatialSpan] = field(default_factory=list)


def load_topics_config(config_path: Path) -> tuple[dict[str, str], dict[str, dict[str, re.Pattern]]]:
    if not config_path.exists():
        return {}, {}
    with config_path.open("r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    area_map = raw.get("areas_normalizacao") or {}
    compiled_topics: dict[str, dict[str, re.Pattern]] = {}
    for area_name, rules in (raw.get("topicos") or {}).items():
        compiled_topics[area_name] = {
            tag: re.compile(pattern) for tag, pattern in (rules or {}).items()
        }
    return area_map, compiled_topics


def tag_topics(
    area: str,
    enunciado: str,
    alternativas: dict[str, str],
    compiled_topics: dict[str, dict[str, re.Pattern]],
) -> list[str]:
    haystack = f"{enunciado}\n" + "\n".join(alternativas.values())
    matched: list[str] = []

    # Check specific area rules first, then fallback across all areas if Conhecimentos Específicos/Gerais
    area_rules = compiled_topics.get(area, {})
    for tag, regex in area_rules.items():
        if regex.search(haystack):
            matched.append(tag)

    if not matched:
        for other_area, rules in compiled_topics.items():
            if other_area == area:
                continue
            for tag, regex in rules.items():
                if regex.search(haystack) and tag not in matched:
                    matched.append(tag)
            if len(matched) >= 3:
                break

    return matched[:4]


def _extract_support_range(text: str) -> list[int] | None:
    """Detect shared support-text headers like 'As questões de 01 a 06', 'questões 01, 02 e 03', 'questão 03'."""
    head = text[:360]

    # Range: "questões de 01 a 06", "questões 01 a 05", "questions 01 to 05", "questões 01 e 03" (when range)
    m_range = re.search(
        r"(?:quest[õo]es|questions)\s*(?:de\s*|n[º°.]?\s*)?0?(\d{1,2})\s*(?:a|at[ée]|to|[-–])\s*0?(\d{1,2})\b",
        head,
        re.I,
    )
    if m_range:
        q1, q2 = int(m_range.group(1)), int(m_range.group(2))
        if 1 <= q1 <= q2 <= 80 and (q2 - q1) <= 20:
            return list(range(q1, q2 + 1))

    # Explicit list: "As questões 01, 02 e 03", "responda às questões 01 e 02"
    m_list = re.search(
        r"(?:quest[õo]es)\s+((?:0?\d{1,2}\s*(?:,\s*|\s+e\s+))+0?\d{1,2})\b",
        head,
        re.I,
    )
    if m_list:
        nums = [int(n) for n in re.findall(r"\d{1,2}", m_list.group(1))]
        if len(nums) >= 2 and min(nums) >= 1 and max(nums) <= 80:
            # Note: FAPEC MPMS 2023 wrote "responda às questões 01 e 03" meaning 01 to 03!
            if len(nums) == 2 and (nums[1] - nums[0]) <= 5:
                return list(range(nums[0], nums[1] + 1))
            return sorted(set(nums))

    # Single question intro: "Para responder à questão 03, leia..."
    m_single = re.search(r"(?:responder\s+[àa]\s+quest[ãa]o|leia.*quest[ãa]o)\s+0?(\d{1,2})\b", head, re.I)
    if m_single:
        q1 = int(m_single.group(1))
        if 1 <= q1 <= 80:
            return [q1]

    return None


def _looks_like_real_question_start(
    lines: list[LayoutLine],
    idx: int,
    candidate_num: int,
    last_q_num: int,
    raw_line_text: str,
    zero_padded_mode: bool,
) -> bool:
    """
    Distinguish genuine exam question headers ('01 - ...', '28 - ...', '36. ...') from internal
    numbered items ('1. ...', '4. ...') or wrapped numbers ('48.') inside a stem or option.
    """
    if candidate_num < 1 or candidate_num > 80:
        return False

    # If exam uses 01..09 zero-padding, reject unpadded single digits 1..9
    if zero_padded_mode and candidate_num < 10 and not re.match(r"^(?:QUEST[ÃA]O\s+)?0\d\b", raw_line_text, re.I):
        return False

    if last_q_num == 0:
        if candidate_num > 3:
            return False
    else:
        if candidate_num <= last_q_num or candidate_num > last_q_num + 4:
            return False

    # Always verify options A) .. D) appear before another valid header of the same or next question number
    seen_opts: set[str] = set()
    for look_idx in range(idx + 1, min(len(lines), idx + 140)):
        lt = lines[look_idx].text
        om = OPTION_START_RE.match(lt)
        if om:
            seen_opts.add(om.group(1))
            if {"A", "B", "C", "D"} <= seen_opts:
                return True
        qm = QUESTION_START_RE.match(lt)
        if qm:
            next_n = int(qm.group(1))
            if next_n in {candidate_num, candidate_num + 1} and re.match(r"^\d{2}\s*[-–—.]\s+\S", lt):
                break

    return {"A", "B", "C", "D"} <= seen_opts


def _build_spatial_spans(q_lines: list[LayoutLine], all_lines: list[LayoutLine], end_idx: int) -> list[SpatialSpan]:
    if not q_lines:
        return []
    grouped: list[SpatialSpan] = []
    for ln in q_lines:
        if grouped and grouped[-1].page_idx == ln.page_idx and grouped[-1].col_x0 == ln.col_x0:
            grouped[-1].y_start = min(grouped[-1].y_start, ln.y0)
            grouped[-1].y_end = max(grouped[-1].y_end, ln.y1)
        else:
            grouped.append(
                SpatialSpan(
                    page_idx=ln.page_idx,
                    col_x0=ln.col_x0,
                    col_x1=ln.col_x1,
                    y_start=ln.y0,
                    y_end=ln.y1,
                )
            )

    # Extend last span's y_end up to the next line in the same page & column (captures diagrams below stem/options)
    if end_idx < len(all_lines):
        nxt = all_lines[end_idx]
        last_sp = grouped[-1]
        if nxt.page_idx == last_sp.page_idx and abs(nxt.col_x0 - last_sp.col_x0) < 10.0 and nxt.y0 > last_sp.y_end:
            last_sp.y_end = nxt.y0 - 2.0

    # Also extend internal gaps within the same column where an image sits between stem and A)
    return grouped


def parse_questions_from_lines(
    lines: list[LayoutLine],
    compiled_topics: dict[str, dict[str, re.Pattern]],
) -> list[ParsedQuestion]:
    if not lines:
        return []

    # Step 1: Identify all real question start line indices
    q_starts: list[tuple[int, int]] = []  # (line_index, q_num)
    last_q = 0
    zero_padded_mode = any(re.match(r"^(?:QUEST[ÃA]O\s+)?01\s*[-–—.]", ln.text, re.I) for ln in lines[:80])
    for idx, ln in enumerate(lines):
        m = QUESTION_START_RE.match(ln.text)
        if not m:
            continue
        q_num = int(m.group(1))
        if _looks_like_real_question_start(lines, idx, q_num, last_q, ln.text, zero_padded_mode):
            q_starts.append((idx, q_num))
            last_q = q_num

    if not q_starts:
        return []

    # Step 2: Map pre-question preamble blocks and inter-question shared support texts
    support_by_qnum: dict[int, str] = {}
    support_spans_by_qnum: dict[int, list[SpatialSpan]] = {}

    if q_starts[0][0] > 0:
        preamble_lines = lines[: q_starts[0][0]]
        preamble_txt = "\n".join(l.text for l in preamble_lines).strip()
        if preamble_txt:
            rng = _extract_support_range(preamble_txt)
            target_qs = rng if rng else [q_starts[0][1]]
            for qn in target_qs:
                support_by_qnum[qn] = preamble_txt
                support_spans_by_qnum[qn] = _build_spatial_spans(preamble_lines, lines, q_starts[0][0])

    parsed_questions: list[ParsedQuestion] = []

    for q_idx, (start_line_i, q_num) in enumerate(q_starts):
        next_q_line_i = q_starts[q_idx + 1][0] if (q_idx + 1 < len(q_starts)) else len(lines)
        raw_slice = lines[start_line_i:next_q_line_i]

        # Check if trailing lines after option E) belong to a shared support text for subsequent questions!
        seen_e = False
        split_support_at: int | None = None
        for rel_i, ln in enumerate(raw_slice):
            if rel_i == 0:
                continue
            if OPTION_START_RE.match(ln.text) and ln.text.lstrip().startswith("E)"):
                seen_e = True
            elif seen_e:
                # Check if this line initiates a support block for upcoming questions
                tail_txt = "\n".join(x.text for x in raw_slice[rel_i:])
                if (
                    _extract_support_range(ln.text) is not None
                    or re.match(
                        r"^(?:Leia\s+o\s+texto|Leia\s+a\s+|Texto\s+para\s+as\s+quest|As\s+quest[õo]es|Para\s+responder|Considere\s+o\s+texto|Analise\s+a\s+charge|Observe\s+a\s+figura)",
                        ln.text,
                        re.I,
                    )
                ):
                    split_support_at = rel_i
                    rng = _extract_support_range(tail_txt)
                    next_q_num = q_starts[q_idx + 1][1] if (q_idx + 1 < len(q_starts)) else None
                    targets = rng if rng else ([next_q_num] if next_q_num else [])
                    sup_lines = raw_slice[rel_i:]
                    for tq in targets:
                        support_by_qnum[tq] = tail_txt.strip()
                        support_spans_by_qnum[tq] = _build_spatial_spans(sup_lines, lines, next_q_line_i)
                    break

        q_lines = raw_slice[:split_support_at] if split_support_at is not None else raw_slice
        q_end_abs = start_line_i + len(q_lines)

        # Strip leading "01 - " from first line
        first_m = QUESTION_START_RE.match(q_lines[0].text)
        first_rest = first_m.group(2).strip() if first_m else q_lines[0].text

        stem_parts: list[str] = [first_rest] if first_rest else []
        options: dict[str, list[str]] = {}
        current_opt: str | None = None

        for ln in q_lines[1:]:
            # Split inline options if two options ever share one line (e.g. "... Paraguai. E) o rio Pardo...")
            sub_segments: list[str] = []
            parts = INLINE_OPTION_SPLIT_RE.split(ln.text)
            if len(parts) > 1 and (current_opt is not None or OPTION_START_RE.match(parts[0])):
                sub_segments.append(parts[0])
                for k in range(1, len(parts), 2):
                    sub_segments.append(f"{parts[k]}) {parts[k + 1]}")
            else:
                sub_segments.append(ln.text)

            for seg in sub_segments:
                om = OPTION_START_RE.match(seg)
                if om:
                    letter = om.group(1).upper()
                    rest = om.group(2).strip()
                    # Handle FAPEC booklet typo where 5th option after D) was printed as 'A)' instead of 'E)'
                    if letter == "A" and "D" in options and "E" not in options:
                        letter = "E"
                    # Ensure options appear in valid A->B->C->D->E progression
                    expected_prev = {"B": "A", "C": "B", "D": "C", "E": "D"}.get(letter)
                    if (letter == "A" and "A" not in options) or (expected_prev and expected_prev in options):
                        current_opt = letter
                        options.setdefault(letter, [])
                        if rest:
                            options[letter].append(rest)
                        continue

                if current_opt is None:
                    stem_parts.append(seg)
                else:
                    options[current_opt].append(seg)

        enunciado = re.sub(r"\s+\n", "\n", "\n".join(p for p in stem_parts if p).strip())
        # Join wrapped prose lines cleanly while preserving intentional bullet/code breaks
        enunciado = _clean_wrapped_paragraphs(enunciado)
        clean_alts = {
            k: _clean_wrapped_paragraphs("\n".join(v).strip())
            for k, v in options.items()
        }

        # Only accept questions with all 5 alternatives A-E (or A-D if 4-option, though FAPEC uses A-E)
        if not ({"A", "B", "C", "D", "E"} <= set(clean_alts.keys())):
            continue
        if not enunciado:
            enunciado = "Assinale a alternativa correta."

        area = q_lines[0].area
        texto_apoio = support_by_qnum.get(q_num)
        if texto_apoio:
            texto_apoio = _clean_wrapped_paragraphs(texto_apoio)

        spans = _build_spatial_spans(q_lines, lines, q_end_abs)
        # If support text is short (e.g., comic strip / charge / figure caption <= 320 chars), include its spatial span for image cropping!
        if q_num in support_spans_by_qnum and texto_apoio and len(texto_apoio) <= 340:
            spans = support_spans_by_qnum[q_num] + spans

        topicos = tag_topics(area, enunciado, clean_alts, compiled_topics)

        parsed_questions.append(
            ParsedQuestion(
                numero=q_num,
                area_conhecimento=area,
                topicos=topicos,
                texto_apoio=texto_apoio,
                enunciado=enunciado,
                alternativas={k: clean_alts[k] for k in ("A", "B", "C", "D", "E")},
                pagina_pdf=q_lines[0].page_idx + 1,
                spatial_spans=spans,
            )
        )

    return parsed_questions


def _clean_wrapped_paragraphs(text: str) -> str:
    """Reflow hard-wrapped PDF column lines while keeping lists, Roman numerals, code, and paragraphs intact."""
    raw_lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not raw_lines:
        return ""
    merged: list[str] = [raw_lines[0]]
    for ln in raw_lines[1:]:
        prev = merged[-1]
        is_new_block = bool(
            re.match(r"^(?:[IVXLCDM]+\s*[-–.)]|\(\s*[VF]\s*\)|•|-|\d+\s*[.)]|Dispon[íi]vel em:|Fonte:)", ln)
            or prev.endswith((":", "?", "!"))
        )
        if is_new_block:
            merged.append(ln)
        elif prev.endswith("-") and ln and ln[0].islower():
            merged[-1] = prev[:-1] + ln
        else:
            merged[-1] = f"{prev} {ln}"
    return "\n".join(merged)
