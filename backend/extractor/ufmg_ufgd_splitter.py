from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import pymupdf
import yaml


@dataclass
class ExamSubBooklet:
    exam_sub_id: str
    cargo: str
    code: str | None
    start_page: int  # 0-based inclusive
    end_page: int    # 0-based inclusive


def load_splitter_config(config_path: Path) -> dict:
    if not config_path.exists():
        return {}
    with config_path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _slugify(text: str) -> str:
    s = text.lower()
    s = re.sub(r"[áàâã]", "a", s)
    s = re.sub(r"[éê]", "e", s)
    s = re.sub(r"[í]", "i", s)
    s = re.sub(r"[óôõ]", "o", s)
    s = re.sub(r"[úü]", "u", s)
    s = re.sub(r"[ç]", "c", s)
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return s[:48]


def split_exam_pdf(
    doc: pymupdf.Document,
    exam_id: str,
    default_cargo: str,
    config: dict,
) -> list[ExamSubBooklet]:
    """
    Detect sub-booklet boundaries inside consolidated FAPEC PDFs (such as UFGD CPTA)
    or return a single ExamSubBooklet for standard single-cargo exam PDFs.
    """
    consolidated_cfg = (config.get("consolidated_exams") or {}).get(exam_id)
    single_cfg = (config.get("single_exam_overrides") or {}).get(exam_id, {})

    cover_pages: list[tuple[int, str | None, str]] = []
    for pno in range(len(doc)):
        page = doc[pno]
        txt = page.get_text("text")
        is_cover = (
            ("INSTRUÇÕES" in txt and ("Cargo:" in txt or "Cód:" in txt or "CARTÃO-RESPOSTA" in txt.upper()))
            or ("AO TERMINAR A PROVA" in txt.upper() and ("Cargo:" in txt or "Cód:" in txt))
        )
        if not is_cover:
            continue

        m_cod = re.search(r"C[oó]d:\s*(\d+)", txt, re.I)
        code = m_cod.group(1) if m_cod else None

        # Extract Cargo from the left sidebar column of the cover page
        blocks = sorted(page.get_text("blocks"), key=lambda b: (b[1], b[0]))
        left_lines: list[str] = []
        capture = False
        for b in blocks:
            if b[6] != 0 or b[0] > 195:
                continue
            btxt = re.sub(r"\s+", " ", b[4]).strip()
            if re.search(r"\bCargo\s*:", btxt, re.I):
                capture = True
                after = re.sub(r"^.*?\bCargo\s*:\s*", "", btxt, flags=re.I).strip()
                if after:
                    left_lines.append(after)
                continue
            if capture:
                if "AO TERMINAR" in btxt.upper() or "NOME:" in btxt.upper():
                    break
                left_lines.append(btxt)

        detected_cargo = " ".join(left_lines).strip() or default_cargo
        cover_pages.append((pno, code, detected_cargo))

    # Standard single-cargo PDF
    if len(cover_pages) <= 1 and not consolidated_cfg:
        code = cover_pages[0][1] if cover_pages else single_cfg.get("gabarito_code")
        if single_cfg.get("gabarito_code"):
            code = str(single_cfg["gabarito_code"])
        id_prefix = single_cfg.get("id_prefix") or exam_id
        cargo_clean = single_cfg.get("cargo_clean") or default_cargo
        return [
            ExamSubBooklet(
                exam_sub_id=id_prefix,
                cargo=cargo_clean,
                code=code,
                start_page=0,
                end_page=len(doc) - 1,
            )
        ]

    # Consolidated multi-cargo PDF (e.g., UFGD)
    allowed_codes: dict[str, dict] = (consolidated_cfg or {}).get("allowed_codes") or {}
    sub_booklets: list[ExamSubBooklet] = []

    for idx, (start_pg, code, detected_cargo) in enumerate(cover_pages):
        end_pg = (cover_pages[idx + 1][0] - 1) if (idx + 1 < len(cover_pages)) else (len(doc) - 1)
        if allowed_codes:
            if not code or str(code) not in allowed_codes:
                continue
            mapped = allowed_codes[str(code)]
            sub_id = mapped["sub_id"]
            cargo_title = mapped["cargo"]
        else:
            sub_id = f"{exam_id[:9]}_{_slugify(detected_cargo)}"
            cargo_title = detected_cargo

        sub_booklets.append(
            ExamSubBooklet(
                exam_sub_id=sub_id,
                cargo=cargo_title,
                code=code,
                start_page=start_pg,
                end_page=end_pg,
            )
        )

    return sub_booklets
