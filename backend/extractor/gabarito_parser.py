from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import unicodedata
import pdfplumber


VALID_LETTERS = {"A", "B", "C", "D", "E"}


@dataclass
class GabaritoResult:
    cargo_header: str
    valid_answers: dict[int, str]
    annulled_questions: set[int]
    raw_entries: dict[int, str]


def _norm(s: str) -> str:
    s = s.replace("\xad", "").replace("\u00a0", " ")
    s = re.sub(r"-\s+", "", s)
    nfkd = unicodedata.normalize("NFKD", s)
    ascii_str = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", ascii_str).strip().upper()


def _clean_page_noise(text: str) -> str:
    lines: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("pcimarkpci ") or "www.pciconcursos.com.br" in line.lower():
            continue
        if re.search(r"Edital\s+DIDEP/PROGEP.*pg\.\s*\d+", line, re.I):
            continue
        if re.search(r"Rua Presidente Manuel Ferraz", line, re.I):
            continue
        if re.search(r"Telefone:\s*\(67\)", line, re.I):
            continue
        if re.match(r"^Procuradoria-Geral de Justi[çc]a$", line, re.I):
            continue
        if re.match(r"^I Processo Seletivo de Estagi[áa]rios", line, re.I):
            continue
        if re.match(r"^Residentes do MPMS$", line, re.I):
            continue
        if re.match(r"^\d+$", line):
            continue
        if re.match(r"^Concurso P[úu]blico para T[ée]cnico-administrativo.*CPTA", line, re.I):
            continue
        if re.match(r"^MINIST[ÉE]RIO DA EDUCA[ÇC][ÃA]O$", line, re.I):
            continue
        if re.match(r"^UNIVERSIDADE FEDERAL DA GRANDE DOURADOS$", line, re.I):
            continue
        if re.match(r"^COMISS[ÃA]O ORGANIZADORA DE CONCURSO P[ÚU]BLICO$", line, re.I):
            continue
        lines.append(line)
    return "\n".join(lines)


_GABARITO_TEXT_CACHE: dict[str, str] = {}


def _load_gabarito_text(gabarito_pdf_path: Path) -> str:
    cache_key = str(gabarito_pdf_path.resolve())
    if cache_key in _GABARITO_TEXT_CACHE:
        return _GABARITO_TEXT_CACHE[cache_key]

    page_texts: list[str] = []
    with pdfplumber.open(str(gabarito_pdf_path)) as pdf:
        for page in pdf.pages:
            txt = page.extract_text(x_tolerance=2, y_tolerance=3) or ""
            tables = page.extract_tables() or []
            table_str = ""
            for tb in tables:
                for row in tb:
                    if row:
                        table_str += " " + " ".join(c.strip() for c in row if c and c.strip()) + "\n"
            combined = _clean_page_noise(txt)
            if table_str and not re.search(r"\b1\s*[-–.]\s*[A-E*]", combined):
                combined += "\n" + _clean_page_noise(table_str)
            page_texts.append(combined)

    full_text = "\n".join(page_texts)
    _GABARITO_TEXT_CACHE[cache_key] = full_text
    return full_text


def parse_gabarito_for_cargo(
    gabarito_pdf_path: Path,
    target_cargo: str,
    target_code: str | None = None,
    gabarito_match_hint: str | None = None,
) -> GabaritoResult | None:
    """
    Extract the definitive answer key for a specific cargo/code using pdfplumber.
    Strictly anchors on the target cargo header inside Anexo I (Gabarito Definitivo)
    and classifies any '*', 'ANULADA', 'NULA' or non A-E value as annulled.
    """
    if not gabarito_pdf_path.exists():
        return None

    full_text = _load_gabarito_text(gabarito_pdf_path)

    # Restrict to Anexo I heading line (ignoring "encontra-se no Anexo I/II" in cover text)
    anexo1_match = re.search(r"(?:^|\n)\s*ANEXO\s+I(?:\b|\s)(?!.*deste\s+Edital)", full_text, re.I)
    work_text = full_text[anexo1_match.start() :] if anexo1_match else full_text
    anexo2_match = re.search(r"(?:^|\n)\s*ANEXO\s+II(?:\b|\s)(?!.*deste\s+Edital)", work_text, re.I)
    if anexo2_match:
        work_text = work_text[: anexo2_match.start()]

    # Split into cargo sections starting with "CARGO:" or standalone uppercase cargo headers
    cargo_pattern = re.compile(
        r"(?:^|\n)\s*(CARGO\s*:\s*[^\n]+(?:\n(?!(?:\s*\d{1,2}\s*[-–.]\s*(?:[A-E*]|\bANULAD|\bNULA)))[^\n]+)*)",
        re.I,
    )
    matches = list(cargo_pattern.finditer(work_text))

    sections: list[tuple[str, str]] = []
    if matches:
        for i, m in enumerate(matches):
            hdr = re.sub(r"\s+", " ", m.group(1)).strip()
            body_start = m.end()
            body_end = matches[i + 1].start() if (i + 1 < len(matches)) else len(work_text)
            sections.append((hdr, work_text[body_start:body_end]))
    else:
        # Fallback for editais without "CARGO:" prefix (e.g., standalone cargo line above "1. A")
        alt_pattern = re.compile(r"(?:^|\n)\s*([A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-ZÁÉÍÓÚÂÊÔÃÕÇ\s/\-]{6,})\n(?=\s*1\s*[-–.])")
        alt_matches = list(alt_pattern.finditer(work_text))
        for i, m in enumerate(alt_matches):
            hdr = re.sub(r"\s+", " ", m.group(1)).strip()
            body_start = m.end()
            body_end = alt_matches[i + 1].start() if (i + 1 < len(alt_matches)) else len(work_text)
            sections.append((hdr, work_text[body_start:body_end]))

    norm_target = _norm(gabarito_match_hint or target_cargo)
    code_str = str(target_code).strip() if target_code else None

    chosen: tuple[str, str] | None = None
    for hdr, body in sections:
        norm_hdr = _norm(hdr)
        if code_str and re.search(rf"\b{re.escape(code_str)}\b", norm_hdr):
            chosen = (hdr, body)
            break
        if not code_str and norm_target and norm_target in norm_hdr:
            chosen = (hdr, body)
            break

    # Relaxed token match only when no numeric code was specified and all significant TI tokens match
    if chosen is None and not code_str:
        target_tokens = [t for t in re.split(r"[^A-Z0-9]+", norm_target) if len(t) >= 4 and t not in {"PARA", "AREA"}]
        for hdr, body in sections:
            norm_hdr = _norm(hdr)
            if target_tokens and all(tok in norm_hdr for tok in target_tokens):
                chosen = (hdr, body)
                break

    if chosen is None:
        return None

    chosen_hdr, chosen_body = chosen
    pair_re = re.compile(
        r"(?<!\d)(\d{1,3})\s*[-–.]\s*(ANULADA|NULA|\*|[A-Z])(?![A-Za-z0-9])",
        re.I,
    )

    raw_entries: dict[int, str] = {}
    valid_answers: dict[int, str] = {}
    annulled: set[int] = set()

    for pm in pair_re.finditer(chosen_body):
        qnum = int(pm.group(1))
        val = pm.group(2).strip().upper()
        if qnum < 1 or qnum > 120:
            continue
        # Stop if sequence restarted or hit unrelated numbers after full table
        if qnum in raw_entries:
            continue
        raw_entries[qnum] = val
        if val in VALID_LETTERS:
            valid_answers[qnum] = val
        else:
            annulled.add(qnum)

    if not raw_entries:
        return None

    return GabaritoResult(
        cargo_header=chosen_hdr,
        valid_answers=valid_answers,
        annulled_questions=annulled,
        raw_entries=raw_entries,
    )
