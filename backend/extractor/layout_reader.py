from __future__ import annotations

from dataclasses import dataclass
import re
import unicodedata
import pymupdf


@dataclass
class LayoutLine:
    page_idx: int       # 0-based page index
    col: str            # "left", "right", or "full"
    x0: float
    y0: float
    x1: float
    y1: float
    col_x0: float
    col_x1: float
    text: str
    area: str
    is_bold: bool = False
    font_size: float = 10.0
    is_italic: bool = False


KNOWN_AREA_PREFIXES = (
    "LÍNGUA PORTUGUESA",
    "LINGUA PORTUGUESA",
    "LÍNGUA INGLESA",
    "LINGUA INGLESA",
    "INGLÊS",
    "INGLES",
    "LÍNGUA ESPANHOLA",
    "LINGUA ESPANHOLA",
    "RACIOCÍNIO LÓGICO",
    "RACIOCINIO LOGICO",
    "MATEMÁTICA",
    "MATEMATICA",
    "LEGISLAÇÃO",
    "LEGISLACAO",
    "ADMINISTRAÇÃO PÚBLICA",
    "ADMINISTRACAO PUBLICA",
    "NOÇÕES DE DIREITO",
    "NOCOES DE DIREITO",
    "NOÇÕES DE INFORMÁTICA",
    "NOCOES DE INFORMATICA",
    "INFORMÁTICA",
    "INFORMATICA",
    "CONHECIMENTOS GERAIS",
    "CONHECIMENTOS ESPECÍFICOS",
    "CONHECIMENTOS ESPECIFICOS",
    "ATUALIDADES",
)


def _strip_accents_upper(s: str) -> str:
    nfkd = unicodedata.normalize("NFKD", s)
    clean = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", clean).strip().upper()


def normalize_area_name(raw_banner: str, area_map: dict[str, str]) -> str:
    cleaned = re.sub(r"\s+", " ", raw_banner).strip(" -–—:.")
    up_no_acc = _strip_accents_upper(cleaned)

    for key, canonical in area_map.items():
        if _strip_accents_upper(key) in up_no_acc:
            return canonical

    if "PORTUGUES" in up_no_acc:
        return "Língua Portuguesa"
    if "INGLES" in up_no_acc:
        return "Língua Inglesa"
    if "ESPANHOL" in up_no_acc:
        return "Língua Espanhola"
    if "LOGICO" in up_no_acc or "MATEMATICA" in up_no_acc:
        return "Raciocínio Lógico e Matemático"
    if "LEGISLACAO" in up_no_acc or "ETICA" in up_no_acc or "ADMINISTRACAO PUBLICA" in up_no_acc:
        return "Legislação e Ética"
    if "DIREITO" in up_no_acc:
        return "Noções de Direito"
    if "ESPECIFICO" in up_no_acc:
        return "Conhecimentos Específicos"
    if "INFORMATICA" in up_no_acc:
        return "Noções de Informática"
    if "GERAIS" in up_no_acc or "ATUALIDADES" in up_no_acc:
        return "Conhecimentos Gerais"

    return cleaned.title()


def _is_noise_header_footer(text: str, y0: float, y1: float, page_h: float) -> bool:
    t = text.strip()
    if not t:
        return True
    if t.startswith("pcimarkpci ") or "www.pciconcursos.com.br" in t.lower():
        return True
    if re.match(r"^P[áa]gina\s+\d+\s+de\s+\d+$", t, re.I):
        return True
    if re.search(r"Concurso P[úu]blico\s*-.*P[áa]gina\s+\d+\s+de\s+\d+", t, re.I):
        return True
    if (y0 < 36 or y1 > page_h - 36) and re.match(r"^\d+$", t):
        return True
    return False


def _extract_page_raw_lines(
    page: pymupdf.Page,
    font_decoders: dict[str, dict[int, str]],
) -> list[tuple[float, float, float, float, str, bool, float, bool]]:
    """Extract lines as (x0, y0, x1, y1, text, is_bold, font_size, is_italic)."""
    page_h = page.rect.height
    results: list[tuple[float, float, float, float, str, bool, float, bool]] = []

    if font_decoders:
        flags = (
            pymupdf.TEXT_CID_FOR_UNKNOWN_UNICODE
            | pymupdf.TEXT_INHIBIT_SPACES
            | pymupdf.TEXT_PRESERVE_WHITESPACE
            | pymupdf.TEXT_PRESERVE_LIGATURES
        )
        raw = page.get_text("rawdict", flags=flags)
        for block in raw.get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                lx0, ly0, lx1, ly1 = line["bbox"]
                pieces: list[str] = []
                prev_x1: float | None = None
                bold_chars = 0
                italic_chars = 0
                size_weighted = 0.0
                total_chars = 0
                for span in line.get("spans", []):
                    fn = span.get("font", "")
                    fsize = float(span.get("size", 10.0))
                    is_span_bold = "bold" in fn.lower() or bool(span.get("flags", 0) & 16)
                    is_span_italic = "italic" in fn.lower() or "oblique" in fn.lower() or bool(span.get("flags", 0) & 2)
                    dec = font_decoders.get(fn) or font_decoders.get(fn.split("+")[-1])
                    for ch_obj in span.get("chars", []):
                        cx0, _, cx1, _ = ch_obj["bbox"]
                        raw_c = ch_obj["c"]
                        gid_or_code = ord(raw_c)
                        decoded = dec.get(gid_or_code, raw_c) if dec is not None else raw_c
                        if prev_x1 is not None and (cx0 - prev_x1) > max(1.6, fsize * 0.18):
                            if (not pieces or not pieces[-1].endswith(" ")) and not decoded.startswith(" "):
                                pieces.append(" ")
                        pieces.append(decoded)
                        prev_x1 = cx1
                        if decoded.strip():
                            total_chars += 1
                            size_weighted += fsize
                            if is_span_bold:
                                bold_chars += 1
                            if is_span_italic:
                                italic_chars += 1
                txt = "".join(pieces).replace("\xad", "-")
                txt = re.sub(r"[ \t]+", " ", txt).strip()
                if not _is_noise_header_footer(txt, ly0, ly1, page_h):
                    avg_size = (size_weighted / total_chars) if total_chars > 0 else 10.0
                    results.append((
                        lx0, ly0, lx1, ly1, txt,
                        bold_chars > (total_chars / 2),
                        round(avg_size, 2),
                        italic_chars > (total_chars / 2),
                    ))
    else:
        d = page.get_text("dict")
        for block in d.get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                lx0, ly0, lx1, ly1 = line["bbox"]
                pieces = []
                bold_chars = 0
                italic_chars = 0
                size_weighted = 0.0
                total_chars = 0
                for span in line.get("spans", []):
                    st = span.get("text", "")
                    fsize = float(span.get("size", 10.0))
                    fn = span.get("font", "")
                    pieces.append(st)
                    is_span_bold = "bold" in fn.lower() or bool(span.get("flags", 0) & 16)
                    is_span_italic = "italic" in fn.lower() or "oblique" in fn.lower() or bool(span.get("flags", 0) & 2)
                    n_nonspace = len(st.strip())
                    if n_nonspace:
                        total_chars += n_nonspace
                        size_weighted += fsize * n_nonspace
                        if is_span_bold:
                            bold_chars += n_nonspace
                        if is_span_italic:
                            italic_chars += n_nonspace
                txt = re.sub(r"[ \t]+", " ", "".join(pieces)).strip()
                txt = txt.replace("\xad", "")
                if not _is_noise_header_footer(txt, ly0, ly1, page_h):
                    avg_size = (size_weighted / total_chars) if total_chars > 0 else 10.0
                    results.append((
                        lx0, ly0, lx1, ly1, txt,
                        bold_chars > (total_chars / 2),
                        round(avg_size, 2),
                        italic_chars > (total_chars / 2),
                    ))

    return results


def _find_banner_rects(page: pymupdf.Page) -> list[tuple[float, float, float, float]]:
    w = page.rect.width
    banner_rects: list[tuple[float, float, float, float]] = []
    for dr in page.get_drawings():
        r = dr.get("rect")
        fill = dr.get("fill")
        if not r or fill is None:
            continue
        rw = r.x1 - r.x0
        rh = r.y1 - r.y0
        # Gray/shaded horizontal bar spanning >55% of page width
        if rw > 0.55 * w and 8.0 <= rh <= 44.0:
            if isinstance(fill, (tuple, list)) and len(fill) >= 3:
                # Non-white fill
                if min(fill[:3]) < 0.98:
                    banner_rects.append((r.x0, r.y0, r.x1, r.y1))
    return banner_rects


def _is_area_banner_line(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    text: str,
    is_bold: bool,
    page_w: float,
    banner_rects: list[tuple[float, float, float, float]],
) -> bool:
    if len(text) > 130 or len(text) < 5:
        return False
    # Never treat question headers or option lines as area banners
    if re.match(r"^(?:0?\d{1,2}\s*[-–.)]|[A-E]\s*\))", text):
        return False

    up = _strip_accents_upper(text)
    mid = page_w / 2.0
    center_x = (x0 + x1) / 2.0
    is_centered = abs(center_x - mid) < 42.0 and x0 < (mid - 8.0) and x1 > (mid + 8.0)
    in_gray_rect = any(
        (y0 >= br[1] - 6.0 and y1 <= br[3] + 6.0 and x0 >= br[0] - 10.0 and x1 <= br[2] + 10.0)
        for br in banner_rects
    )
    is_wide = (x1 - x0) > 0.65 * page_w

    starts_known = any(up.startswith(pref) for pref in KNOWN_AREA_PREFIXES)
    alpha_chars = [c for c in text if c.isalpha()]
    is_mostly_upper = bool(alpha_chars) and (sum(1 for c in alpha_chars if c.isupper()) / len(alpha_chars) >= 0.85)

    if in_gray_rect and (starts_known or is_mostly_upper):
        return True
    if starts_known and (is_centered or is_wide or is_bold):
        return True
    return False


def _merge_same_baseline_lines(
    col_items: list[tuple[float, float, float, float, str, bool, float, bool]],
) -> list[tuple[float, float, float, float, str, bool, float, bool]]:
    """
    Merge horizontally separated spans/blocks sitting on the same visual baseline
    (e.g. 'A)' in ArialMT at y=442.8 and option text in Verdana at y=442.4) in left-to-right x0 order.
    """
    if not col_items:
        return []
    by_y = sorted(col_items, key=lambda x: ((x[1] + x[3]) / 2.0, x[0]))
    rows: list[list[tuple[float, float, float, float, str, bool, float, bool]]] = [[by_y[0]]]

    for it in by_y[1:]:
        cy = (it[1] + it[3]) / 2.0
        row_cy = sum((r[1] + r[3]) / 2.0 for r in rows[-1]) / len(rows[-1])
        overlaps_x = any(min(it[2], r[2]) - max(it[0], r[0]) > 6.0 for r in rows[-1])
        if abs(cy - row_cy) <= 4.0 and not overlaps_x:
            rows[-1].append(it)
        else:
            rows.append([it])

    merged: list[tuple[float, float, float, float, str, bool, float, bool]] = []
    for row in rows:
        row.sort(key=lambda x: x[0])
        x0 = min(r[0] for r in row)
        y0 = min(r[1] for r in row)
        x1 = max(r[2] for r in row)
        y1 = max(r[3] for r in row)
        txt = re.sub(r"\s+", " ", " ".join(r[4] for r in row)).strip()
        is_bold = row[0][5]
        font_size = max(r[6] for r in row)
        is_italic = all(r[7] for r in row)
        merged.append((x0, y0, x1, y1, txt, is_bold, font_size, is_italic))
    return merged


def read_subbooklet_lines(
    doc: pymupdf.Document,
    start_page: int,
    end_page: int,
    area_map: dict[str, str],
    font_decoders: dict[str, dict[int, str]] | None = None,
) -> list[LayoutLine]:
    """
    Read pages [start_page..end_page] slicing horizontal bands (Y) at area banners first,
    then reading columns left-to-right (X) while propagating area_atual across pages.
    """
    decoders = font_decoders or {}
    ordered_lines: list[LayoutLine] = []
    area_atual = "Conhecimentos Gerais"

    for pno in range(start_page, end_page + 1):
        page = doc[pno]
        page_w = page.rect.width
        mid = page_w / 2.0
        banner_rects = _find_banner_rects(page)
        raw_lines = _extract_page_raw_lines(page, decoders)
        if not raw_lines:
            continue

        # Always skip the booklet cover/instructions page
        if pno == start_page:
            joined_upper = " ".join(it[4] for it in raw_lines).upper()
            if "INSTRUÇÕES" in joined_upper or "AO TERMINAR" in joined_upper or "CARTÃO-RESPOSTA" in joined_upper:
                continue

        # Sort top-to-bottom first to identify horizontal area banners
        raw_lines.sort(key=lambda item: (round(item[1], 1), item[0]))

        # Merge multi-line area banners that sit inside the same gray rectangle or consecutive centered lines
        banners: list[tuple[float, float, str]] = []
        content_lines: list[tuple[float, float, float, float, str, bool, float, bool]] = []

        for lx0, ly0, lx1, ly1, ltxt, lbold, lfsize, litalic in raw_lines:
            if _is_area_banner_line(lx0, ly0, lx1, ly1, ltxt, lbold, page_w, banner_rects):
                if banners and (ly0 - banners[-1][1]) < 14.0:
                    prev_y0, _, prev_txt = banners[-1]
                    banners[-1] = (prev_y0, ly1, f"{prev_txt} {ltxt}")
                else:
                    banners.append((ly0, ly1, ltxt))
            else:
                content_lines.append((lx0, ly0, lx1, ly1, ltxt, lbold, lfsize, litalic))

        # Slice into horizontal Y-bands delimited by banners
        cut_points: list[tuple[float, float, str | None]] = []
        cursor_y = 0.0
        for by0, by1, btxt in banners:
            if by0 > cursor_y:
                cut_points.append((cursor_y, by0, None))
            cut_points.append((by0, by1, btxt))
            cursor_y = by1
        cut_points.append((cursor_y, page.rect.height + 10.0, None))

        for band_y0, band_y1, banner_text in cut_points:
            if banner_text is not None:
                area_atual = normalize_area_name(banner_text, area_map)
                continue

            band_items = [
                it
                for it in content_lines
                if ((it[1] + it[3]) / 2.0) >= band_y0 - 1.5 and ((it[1] + it[3]) / 2.0) < band_y1 + 1.5
            ]
            if not band_items:
                continue

            left_col: list[tuple[float, float, float, float, str, bool, float, bool]] = []
            right_col: list[tuple[float, float, float, float, str, bool, float, bool]] = []
            full_col: list[tuple[float, float, float, float, str, bool, float, bool]] = []

            for it in band_items:
                lx0, ly0, lx1, ly1, ltxt, lbold, lfsize, litalic = it
                if lx0 < (mid - 35.0) and lx1 > (mid + 35.0):
                    full_col.append(it)
                elif ((lx0 + lx1) / 2.0) < mid and lx1 <= (mid + 26.0):
                    left_col.append(it)
                elif ((lx0 + lx1) / 2.0) >= mid and lx0 >= (mid - 26.0):
                    right_col.append(it)
                elif lx0 < mid:
                    left_col.append(it)
                else:
                    right_col.append(it)

            # Single-column layout (e.g. UFMS 2018/2024 exams where full-width lines mix with short wrapped lines on left)
            is_single_column = (
                (bool(full_col) and not right_col)
                or (len(full_col) >= 3 and len(full_col) >= len(right_col) * 2)
            )
            if is_single_column:
                for lx0, ly0, lx1, ly1, ltxt, lbold, lfsize, litalic in _merge_same_baseline_lines(band_items):
                    ordered_lines.append(
                        LayoutLine(
                            page_idx=pno,
                            col="full",
                            x0=lx0,
                            y0=ly0,
                            x1=lx1,
                            y1=ly1,
                            col_x0=28.0,
                            col_x1=page_w - 28.0,
                            text=ltxt,
                            area=area_atual,
                            is_bold=lbold,
                            font_size=lfsize,
                            is_italic=litalic,
                        )
                    )
            else:
                top_two_col_y = min(
                    [x[1] for x in (left_col + right_col)],
                    default=page.rect.height,
                )
                top_full = [x for x in full_col if x[3] <= top_two_col_y + 4.0]
                bottom_full = [x for x in full_col if x[3] > top_two_col_y + 4.0]

                for lx0, ly0, lx1, ly1, ltxt, lbold, lfsize, litalic in _merge_same_baseline_lines(top_full):
                    ordered_lines.append(
                        LayoutLine(
                            page_idx=pno,
                            col="full",
                            x0=lx0,
                            y0=ly0,
                            x1=lx1,
                            y1=ly1,
                            col_x0=28.0,
                            col_x1=page_w - 28.0,
                            text=ltxt,
                            area=area_atual,
                            is_bold=lbold,
                            font_size=lfsize,
                            is_italic=litalic,
                        )
                    )
                for lx0, ly0, lx1, ly1, ltxt, lbold, lfsize, litalic in _merge_same_baseline_lines(left_col):
                    ordered_lines.append(
                        LayoutLine(
                            page_idx=pno,
                            col="left",
                            x0=lx0,
                            y0=ly0,
                            x1=lx1,
                            y1=ly1,
                            col_x0=25.0,
                            col_x1=mid + 4.0,
                            text=ltxt,
                            area=area_atual,
                            is_bold=lbold,
                            font_size=lfsize,
                            is_italic=litalic,
                        )
                    )
                for lx0, ly0, lx1, ly1, ltxt, lbold, lfsize, litalic in _merge_same_baseline_lines(right_col):
                    ordered_lines.append(
                        LayoutLine(
                            page_idx=pno,
                            col="right",
                            x0=lx0,
                            y0=ly0,
                            x1=lx1,
                            y1=ly1,
                            col_x0=mid - 4.0,
                            col_x1=page_w - 25.0,
                            text=ltxt,
                            area=area_atual,
                            is_bold=lbold,
                            font_size=lfsize,
                            is_italic=litalic,
                        )
                    )
                for lx0, ly0, lx1, ly1, ltxt, lbold, lfsize, litalic in _merge_same_baseline_lines(bottom_full):
                    ordered_lines.append(
                        LayoutLine(
                            page_idx=pno,
                            col="full",
                            x0=lx0,
                            y0=ly0,
                            x1=lx1,
                            y1=ly1,
                            col_x0=28.0,
                            col_x1=page_w - 28.0,
                            text=ltxt,
                            area=area_atual,
                            is_bold=lbold,
                            font_size=lfsize,
                            is_italic=litalic,
                        )
                    )

    return ordered_lines
