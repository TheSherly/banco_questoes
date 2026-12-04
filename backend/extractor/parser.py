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
SUPPORT_INTRO_START_RE = re.compile(
    r"^(?:Leia\s+(?:o\s+texto|a\s+can[çc][ãa]o|o\s+fragmento|o\s+trecho|o\s+poema|a\s+tirinha|a\s+charge|o\s+enunciado|este\s+enunciado)|"
    r"Read\s+(?:the\s+)?text|Texto\s+para\s+as\s+quest|As\s+quest[õo]es|Para\s+responder|"
    r"Considere\s+o\s+(?:seguinte\s+)?(?:texto|fragmento|trecho|enunciado)|"
    r"Com\s+base\s+no\s+texto|Analise\s+a\s+charge|Observe\s+a\s+figura|Utilize\s+a\s+estrutura)",
    re.I,
)
CITATION_START_RE = re.compile(
    r"^\(?\s*(?:Dispon[íi]vel\s+em:|Texto\s+Adaptado|Fonte:|Adaptado\s+de|[A-ZÁÉÍÓÚÂÊÔÃÕÇ]{2,},\s+[A-Z])",
    re.I,
)
TOPIC_MARKER_RE = re.compile(r"^(?:\[\d+\]|\[\.\.\.\]|\(\d+\)|[ivx]{1,4}\)\s+)", re.I)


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

    m_range = re.search(
        r"(?:quest[õo]es|questions)\s*(?:de\s*|n[º°.]?\s*)?0?(\d{1,2})\s*(?:a|at[ée]|to|[-–])\s*0?(\d{1,2})\b",
        head,
        re.I,
    )
    if m_range:
        q1, q2 = int(m_range.group(1)), int(m_range.group(2))
        if 1 <= q1 <= q2 <= 80 and (q2 - q1) <= 20:
            return list(range(q1, q2 + 1))

    m_list = re.search(
        r"(?:quest[õo]es)\s+((?:0?\d{1,2}\s*(?:,\s*|\s+e\s+))+0?\d{1,2})\b",
        head,
        re.I,
    )
    if m_list:
        nums = [int(n) for n in re.findall(r"\d{1,2}", m_list.group(1))]
        if len(nums) >= 2 and min(nums) >= 1 and max(nums) <= 80:
            if len(nums) == 2 and (nums[1] - nums[0]) <= 5:
                return list(range(nums[0], nums[1] + 1))
            return sorted(set(nums))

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

    if zero_padded_mode and candidate_num < 10 and not re.match(r"^(?:QUEST[ÃA]O\s+)?0\d\b", raw_line_text, re.I):
        return False

    if last_q_num == 0:
        if candidate_num > 3:
            return False
    else:
        if candidate_num <= last_q_num or candidate_num > last_q_num + 4:
            return False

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

    if end_idx < len(all_lines):
        nxt = all_lines[end_idx]
        last_sp = grouped[-1]
        if nxt.page_idx == last_sp.page_idx and abs(nxt.col_x0 - last_sp.col_x0) < 10.0 and nxt.y0 > last_sp.y_end:
            last_sp.y_end = nxt.y0 - 2.0

    return grouped


def _join_block_lines(lines: list[LayoutLine], preserve_verses: bool = False) -> str:
    if not lines:
        return ""
    if preserve_verses:
        return "\n".join(ln.text.strip() for ln in lines if ln.text.strip())

    out = lines[0].text.strip()
    for ln in lines[1:]:
        nxt = ln.text.strip()
        if not nxt:
            continue
        if out.endswith("-") and not out.endswith(" -") and nxt[0].islower():
            out = out[:-1] + nxt
        else:
            out = f"{out} {nxt}"
    # Clean occasional double-hyphen from wrapped URLs/compounds
    out = re.sub(r"\s{2,}", " ", out)
    return out.strip()


def _is_centered_in_column(ln: LayoutLine, col_left: float, col_right: float) -> bool:
    col_w = col_right - col_left
    if col_w < 80:
        return False
    line_w = ln.x1 - ln.x0
    if line_w >= col_w * 0.90:
        return False
    left_margin = ln.x0 - col_left
    right_margin = col_right - ln.x1
    return left_margin >= 8.0 and right_margin >= 8.0 and abs(left_margin - right_margin) <= 26.0


def _is_right_aligned_in_column(ln: LayoutLine, col_left: float, col_right: float) -> bool:
    col_w = col_right - col_left
    if col_w < 80:
        return False
    left_margin = ln.x0 - col_left
    right_margin = col_right - ln.x1
    return left_margin >= col_w * 0.28 and right_margin <= 18.0


def _format_support_text(sup_lines: list[LayoutLine]) -> str:
    """
    Reconstruct structured editorial support text from PDF line geometry & typography:
      - `> ...`   instruction lead-in (e.g. 'As questões de 01 a 06 referem-se ao texto a seguir...')
      - `# ...`   passage title
      - `## ...`  subtitle or author byline
      - Paragraphs separated by blank lines (`\\n\\n`), including numbered paragraphs `[1]`, `[2]`, `[4]`, `[5]`...
      - Verses preserved line-by-line for poems / song lyrics
      - Bibliographic citations separated cleanly as trailing block
    """
    if not sup_lines:
        return ""

    # Estimate typical body font size and per-(page, col) margins
    sizes = sorted(ln.font_size for ln in sup_lines if ln.font_size > 0)
    body_size = sizes[len(sizes) // 2] if sizes else 10.0

    col_bounds: dict[tuple[int, str], tuple[float, float]] = {}
    for ln in sup_lines:
        key = (ln.page_idx, ln.col)
        if key not in col_bounds:
            col_bounds[key] = (ln.x0, ln.x1)
        else:
            mn, mx = col_bounds[key]
            col_bounds[key] = (min(mn, ln.x0), max(mx, ln.x1))

    # Estimate normal vertical line step within the same column
    steps: list[float] = []
    for i in range(1, len(sup_lines)):
        a, b = sup_lines[i - 1], sup_lines[i]
        if a.page_idx == b.page_idx and a.col == b.col:
            dy = b.y0 - a.y0
            if 6.0 <= dy <= 16.0:
                steps.append(dy)
    normal_step = sorted(steps)[len(steps) // 2] if steps else (body_size * 1.2)

    # Step 1: Partition lines into geometric/semantic paragraphs
    groups: list[list[LayoutLine]] = [[sup_lines[0]]]

    for i in range(1, len(sup_lines)):
        prev = sup_lines[i - 1]
        curr = sup_lines[i]
        c_left, c_right = col_bounds[(curr.page_idx, curr.col)]
        p_left, p_right = col_bounds[(prev.page_idx, prev.col)]
        same_col = (prev.page_idx == curr.page_idx and prev.col == curr.col)
        dy = (curr.y0 - prev.y0) if same_col else 0.0

        prev_centered = _is_centered_in_column(prev, p_left, p_right)
        curr_centered = _is_centered_in_column(curr, c_left, c_right)
        curr_right = _is_right_aligned_in_column(curr, c_left, c_right)
        prev_right = _is_right_aligned_in_column(prev, p_left, p_right)
        # First-line paragraph indent: indented relative to column margin AND further right than previous line (or after short end)
        curr_indented = (
            (curr.x0 - c_left) >= 14.0
            and not curr_centered
            and not curr_right
            and ((curr.x0 - prev.x0) >= 10.0 or not same_col)
        )
        prev_short_end = (p_right - prev.x1) >= 24.0 and prev.text.endswith((".", "!", "?", ":", "”", '"'))

        size_changed = abs(curr.font_size - prev.font_size) >= 0.8
        large_vgap = same_col and dy > (normal_step * 1.28)
        starts_topic = bool(TOPIC_MARKER_RE.match(curr.text))
        starts_citation = bool(CITATION_START_RE.match(curr.text)) and (
            curr.font_size <= body_size - 0.5 or large_vgap or prev_short_end or not same_col
        )
        prev_was_ellipsis = prev.text.strip() in {"[...]", "(...)"}
        curr_is_ellipsis = curr.text.strip() in {"[...]", "(...)"}
        # Avoid splitting wrapped centered headings/subtitles (e.g. "Medida é para prevenir...\ndoença")
        wrapped_continuation = (
            same_col
            and dy <= (normal_step * 1.25)
            and not prev.text.endswith((".", "!", "?", ":"))
            and curr.text
            and curr.text[0].islower()
        )
        alignment_shift = (
            not wrapped_continuation
            and (
                (prev_centered != curr_centered)
                or (prev_right != curr_right and curr.font_size <= body_size - 0.5)
            )
        )

        new_block = (
            large_vgap
            or curr_indented
            or size_changed
            or starts_topic
            or starts_citation
            or prev_was_ellipsis
            or curr_is_ellipsis
            or (alignment_shift and not (curr.text.startswith("(") and prev.text.endswith(",")))
        )

        # Keep multi-line citation together once started
        if CITATION_START_RE.match(groups[-1][0].text) and curr.font_size <= body_size - 0.5 and (not same_col or dy <= normal_step * 1.4):
            new_block = False

        if new_block:
            groups.append([curr])
        else:
            groups[-1].append(curr)

    # Step 2: Classify and format each block cleanly
    formatted_blocks: list[str] = []
    has_title = False
    has_body = False
    intro_done = False

    for g_idx, grp in enumerate(groups):
        first_ln = grp[0]
        c_left, c_right = col_bounds[(first_ln.page_idx, first_ln.col)]
        page_col_w = max(180.0, first_ln.col_x1 - first_ln.col_x0 - 16.0)

        # Detect verse / song lyrics (multiple lines starting mostly with uppercase, rarely filling column width)
        is_verse_block = (
            len(grp) >= 4
            and sum(1 for ln in grp if (ln.x1 - ln.x0) < page_col_w * 0.88) >= len(grp) * 0.60
            and sum(1 for ln in grp if ln.text and ln.text[0].isupper()) >= len(grp) * 0.65
            and not any(TOPIC_MARKER_RE.match(ln.text) for ln in grp)
            and not CITATION_START_RE.match(first_ln.text)
            and not any(ln.text.endswith(".") for ln in grp[:-1])
        )

        # If a verse block starts with a short title on line 0 (like 'Trem bala' above 'Não é sobre...'), split it
        if is_verse_block and not has_title and len(grp[0].text) <= 42 and (grp[1].y0 - grp[0].y0) >= normal_step * 1.05:
            formatted_blocks.append(f"# {grp[0].text.strip()}")
            has_title = True
            grp = grp[1:]

        text = _join_block_lines(grp, preserve_verses=is_verse_block)
        if not text:
            continue

        # 1. Instruction lead-in block (first block only)
        if g_idx == 0 and (SUPPORT_INTRO_START_RE.match(text) or _extract_support_range(text) is not None):
            quote_split = re.match(r"^([^:“\"]{12,160}:)\s+([“\"].+)$", text, re.S)
            if quote_split:
                formatted_blocks.append(f"> {quote_split.group(1).strip()}")
                body_rest = quote_split.group(2).strip()
                cit_m = re.search(r"\s+(\([A-ZÁÉÍÓÚÂÊÔÃÕÇ]{2,},\s+.+\))\s*$", body_rest)
                if cit_m:
                    formatted_blocks.append(body_rest[: cit_m.start()].strip())
                    formatted_blocks.append(cit_m.group(1).strip())
                else:
                    formatted_blocks.append(body_rest)
                has_body = True
            else:
                formatted_blocks.append(f"> {text}")
            intro_done = True
            continue

        # 2. Trailing bibliographic citation / credit
        if CITATION_START_RE.match(text) and g_idx >= len(groups) - 2:
            formatted_blocks.append(text)
            continue

        # 3. Title detection (only BEFORE body paragraphs begin)
        all_centered = all(_is_centered_in_column(ln, c_left, c_right) for ln in grp)
        is_larger = first_ln.font_size >= body_size + 0.5
        is_smaller = first_ln.font_size <= body_size - 0.8
        is_right = _is_right_aligned_in_column(first_ln, c_left, c_right)
        is_short_heading = (
            len(text) <= 135
            and not TOPIC_MARKER_RE.match(text)
            and not text.endswith((".", ";"))
            and not text.startswith(("“", '"', "("))
        )

        if not has_title and not has_body and g_idx <= 2 and is_short_heading and (all_centered or is_larger or first_ln.is_bold or (intro_done and len(grp) <= 2 and len(text) <= 70)):
            formatted_blocks.append(f"# {text}")
            has_title = True
            continue

        # 4. Subtitle or Author byline right after Title (before body begins)
        if has_title and not has_body and formatted_blocks and formatted_blocks[-1].startswith("# ") and len(text) <= 160 and not TOPIC_MARKER_RE.match(text):
            if is_smaller or is_right or all_centered or first_ln.is_italic or (len(grp) <= 2 and not text.endswith(".")):
                formatted_blocks.append(f"## {text}")
                continue

        # 5. Split inline citation glued to end of last body paragraph
        if g_idx == len(groups) - 1:
            cit_inline = re.search(
                r"\s+(\((?:Dispon[íi]vel\s+em:|Texto\s+Adaptado|[A-ZÁÉÍÓÚÂÊÔÃÕÇ]{2,},\s+).+\))\s*$",
                text,
            )
            if cit_inline:
                before = text[: cit_inline.start()].strip()
                if before:
                    formatted_blocks.append(before)
                    has_body = True
                formatted_blocks.append(cit_inline.group(1).strip())
                continue

        # 6. Split inline lowercase roman-numeral items like "i) ... ii) ..." inside one block
        if re.search(r"\bii\)\s+", text) and text.startswith("i)"):
            parts = re.split(r"\s+(?=[ivx]{1,4}\)\s+)", text)
            formatted_blocks.extend(p.strip() for p in parts if p.strip())
            has_body = True
            continue

        formatted_blocks.append(text)
        if text not in {"[...]", "(...)"}:
            has_body = True

    return "\n\n".join(formatted_blocks).strip()


def parse_questions_from_lines(
    lines: list[LayoutLine],
    compiled_topics: dict[str, dict[str, re.Pattern]],
) -> list[ParsedQuestion]:
    if not lines:
        return []

    # Step 1: Identify all real question start line indices
    q_starts: list[tuple[int, int]] = []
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
    support_range_ends: dict[int, tuple[str, list[SpatialSpan]]] = {}

    if q_starts[0][0] > 0:
        preamble_lines = lines[: q_starts[0][0]]
        raw_pre = "\n".join(l.text for l in preamble_lines).strip()
        if raw_pre:
            formatted_pre = _format_support_text(preamble_lines)
            rng = _extract_support_range(raw_pre)
            target_qs = rng if rng else [q_starts[0][1]]
            spans_pre = _build_spatial_spans(preamble_lines, lines, q_starts[0][0])
            for qn in target_qs:
                support_by_qnum[qn] = formatted_pre
                support_spans_by_qnum[qn] = spans_pre
            if rng:
                support_range_ends[max(rng)] = (formatted_pre, spans_pre)

    parsed_questions: list[ParsedQuestion] = []

    for q_idx, (start_line_i, q_num) in enumerate(q_starts):
        next_q_line_i = q_starts[q_idx + 1][0] if (q_idx + 1 < len(q_starts)) else len(lines)
        raw_slice = lines[start_line_i:next_q_line_i]

        # Check if trailing lines after option E) belong to a shared support text for subsequent questions
        seen_e = False
        split_support_at: int | None = None
        for rel_i, ln in enumerate(raw_slice):
            if rel_i == 0:
                continue
            if OPTION_START_RE.match(ln.text) and ln.text.lstrip().startswith("E)"):
                seen_e = True
            elif seen_e:
                # Only use a 2-line lookahead when the current line itself is an incomplete intro (not ending option E with '.')
                # and the next line is not already a clean intro start!
                nxt_txt = raw_slice[rel_i + 1].text if (rel_i + 1 < len(raw_slice)) else ""
                is_clean_start = bool(SUPPORT_INTRO_START_RE.match(ln.text)) or _extract_support_range(ln.text) is not None
                is_wrapped_intro = (
                    not ln.text.endswith((".", "!", "?", ";"))
                    and not SUPPORT_INTRO_START_RE.match(nxt_txt)
                    and _extract_support_range(f"{ln.text} {nxt_txt}") is not None
                )
                if is_clean_start or is_wrapped_intro:
                    split_support_at = rel_i
                    sup_lines = raw_slice[rel_i:]
                    raw_tail = "\n".join(x.text for x in sup_lines)
                    formatted_tail = _format_support_text(sup_lines)
                    rng = _extract_support_range(raw_tail)
                    next_q_num = q_starts[q_idx + 1][1] if (q_idx + 1 < len(q_starts)) else None
                    targets = rng if rng else ([next_q_num] if next_q_num else [])
                    spans_sup = _build_spatial_spans(sup_lines, lines, next_q_line_i)
                    for tq in targets:
                        support_by_qnum[tq] = formatted_tail
                        support_spans_by_qnum[tq] = spans_sup
                    if rng:
                        support_range_ends[max(rng)] = (formatted_tail, spans_sup)
                    break

        q_lines = raw_slice[:split_support_at] if split_support_at is not None else raw_slice
        q_end_abs = start_line_i + len(q_lines)

        first_m = QUESTION_START_RE.match(q_lines[0].text)
        first_rest = first_m.group(2).strip() if first_m else q_lines[0].text

        stem_parts: list[str] = [first_rest] if first_rest else []
        options: dict[str, list[str]] = {}
        current_opt: str | None = None

        for ln in q_lines[1:]:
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
                    if letter == "A" and "D" in options and "E" not in options:
                        letter = "E"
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
        enunciado = _clean_wrapped_paragraphs(enunciado)
        clean_alts = {
            k: _clean_wrapped_paragraphs("\n".join(v).strip())
            for k, v in options.items()
        }

        if not ({"A", "B", "C", "D", "E"} <= set(clean_alts.keys())):
            continue
        if not enunciado:
            enunciado = "Assinale a alternativa correta."

        area = q_lines[0].area
        texto_apoio = support_by_qnum.get(q_num)
        sup_spans_for_q = support_spans_by_qnum.get(q_num)

        # Fallback for FAPEC booklet typos where the question immediately after a stated range
        # (e.g. UFGD Q07 after "questões de 01 a 06") still explicitly references a numbered paragraph [N] of the same text!
        if texto_apoio is None and (q_num - 1) in support_range_ends:
            if re.search(r"(?:par[áa]grafo\s*\[\d+\]|\[\d+\]|segundo\s+o\s+texto|no\s+texto\b)", enunciado, re.I):
                texto_apoio, sup_spans_for_q = support_range_ends[q_num - 1]
                support_range_ends[q_num] = (texto_apoio, sup_spans_for_q)

        spans = _build_spatial_spans(q_lines, lines, q_end_abs)
        if sup_spans_for_q and texto_apoio and len(texto_apoio) <= 340:
            spans = sup_spans_for_q + spans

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
