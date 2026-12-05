from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
import re
import unicodedata
import pymupdf

from backend.database import ASSETS_IMAGES_DIR, DATA_DIR, PROJECT_ROOT, db_session, init_db
from backend.extractor.font_decoder import CorpusFontDecoder
from backend.extractor.gabarito_parser import parse_gabarito_for_cargo
from backend.extractor.image_cropper import crop_question_image
from backend.extractor.layout_reader import read_subbooklet_lines
from backend.extractor.parser import load_topics_config, parse_questions_from_lines
from backend.extractor.ufmg_ufgd_splitter import load_splitter_config, split_exam_pdf


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("fapec.extractor")


def resolve_manifest_pdf(rel_str: str, exam_id: str, kind: str) -> Path | None:
    """Resolve PDF paths across data/<exam_id>/, data/downloads/<exam_id>/, and data/raw_pdfs/<exam_id>/."""
    candidates = [
        PROJECT_ROOT / rel_str,
        DATA_DIR / exam_id / f"{kind}.pdf",
        DATA_DIR / "raw_pdfs" / exam_id / f"{kind}.pdf",
        DATA_DIR / "downloads" / exam_id / f"{kind}.pdf",
    ]
    for c in candidates:
        if c.exists():
            return c
    return None


def run_extraction(reset_questions: bool = False) -> dict[str, int]:
    init_db()
    manifest_path = DATA_DIR / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifesto não encontrado em {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    topics_cfg_path = PROJECT_ROOT / "config" / "topicos.yaml"
    splitter_cfg_path = PROJECT_ROOT / "config" / "ufmg_ufgd_map.yaml"

    area_map, compiled_topics = load_topics_config(topics_cfg_path)
    splitter_cfg = load_splitter_config(splitter_cfg_path)
    single_overrides = splitter_cfg.get("single_exam_overrides") or {}

    # Gather all local PDFs to initialize the deterministic TrueType font decoder
    all_pdfs = sorted(DATA_DIR.glob("*/*.pdf"))
    logger.info("Inicializando decodificador determinístico de fontes sobre %d PDFs locais...", len(all_pdfs))
    font_decoder = CorpusFontDecoder(all_pdfs)

    stats = {
        "cadernos_processados": 0,
        "cadernos_ignorados_sem_gabarito": 0,
        "questoes_inseridas": 0,
        "questoes_anuladas_descartadas": 0,
        "questoes_duplicadas_descartadas": 0,
        "imagens_recortadas": 0,
    }

    def _norm_dedup(text: str) -> str:
        nfkd = unicodedata.normalize("NFKD", text or "")
        ascii_s = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
        return re.sub(r"[^a-z0-9]+", " ", ascii_s.lower()).strip()

    seen_content_keys: set[tuple[str, str, str]] = set()

    with db_session() as conn:
        if reset_questions:
            conn.execute("DELETE FROM questoes;")

        for entry in manifest:
            if entry.get("status") != "COMPLETED":
                continue

            exam_id = entry["exam_id"]
            banca = entry.get("banca", "FAPEC")
            orgao = entry["orgao"]
            ano = int(entry["ano"])
            default_cargo = entry["cargo"]
            arquivos = entry.get("arquivos") or {}

            prova_path = resolve_manifest_pdf(arquivos.get("prova", ""), exam_id, "prova")
            gab_path = resolve_manifest_pdf(arquivos.get("gabarito", ""), exam_id, "gabarito")

            if not prova_path or not gab_path:
                logger.warning("[ALERTA] Arquivos ausentes para %s. Pulando.", exam_id)
                stats["cadernos_ignorados_sem_gabarito"] += 1
                continue

            rel_pdf_path = str(prova_path.relative_to(DATA_DIR)).replace("\\", "/")
            rel_gab_path = str(gab_path.relative_to(DATA_DIR)).replace("\\", "/")
            doc = pymupdf.open(str(prova_path))
            doc_decoders = font_decoder.build_doc_font_decoders(doc)

            sub_booklets = split_exam_pdf(doc, exam_id, default_cargo, splitter_cfg)
            override = single_overrides.get(exam_id) or {}

            for sub in sub_booklets:
                gab_hint = override.get("gabarito_match") or sub.cargo
                gab_res = parse_gabarito_for_cargo(
                    gab_path,
                    target_cargo=sub.cargo,
                    target_code=sub.code,
                    gabarito_match_hint=gab_hint,
                )

                if gab_res is None:
                    logger.warning(
                        "[ALERTA] Cargo '%s' (cód=%s) NÃO localizado em %s! "
                        "Descartando caderno '%s' para evitar gabarito incorreto.",
                        sub.cargo,
                        sub.code,
                        gab_path.relative_to(PROJECT_ROOT),
                        sub.exam_sub_id,
                    )
                    stats["cadernos_ignorados_sem_gabarito"] += 1
                    continue

                lines = read_subbooklet_lines(
                    doc,
                    start_page=sub.start_page,
                    end_page=sub.end_page,
                    area_map=area_map,
                    font_decoders=doc_decoders,
                )
                parsed_qs = parse_questions_from_lines(lines, compiled_topics)

                valid_inserted_this_sub = 0
                annulled_skipped_this_sub = 0

                for pq in parsed_qs:
                    if pq.numero in gab_res.annulled_questions:
                        annulled_skipped_this_sub += 1
                        stats["questoes_anuladas_descartadas"] += 1
                        continue

                    letter = gab_res.valid_answers.get(pq.numero)
                    if letter not in {"A", "B", "C", "D", "E"}:
                        annulled_skipped_this_sub += 1
                        stats["questoes_anuladas_descartadas"] += 1
                        continue

                    alt_sig = "|".join(
                        f"{k}:{_norm_dedup(str(v))}" for k, v in sorted(pq.alternativas.items())
                    )
                    content_key = (_norm_dedup(pq.enunciado), alt_sig, letter)
                    if content_key in seen_content_keys:
                        stats["questoes_duplicadas_descartadas"] += 1
                        continue
                    seen_content_keys.add(content_key)

                    qid = f"{sub.exam_sub_id}_q{pq.numero:02d}"
                    img_filename = crop_question_image(
                        doc=doc,
                        questao_id=qid,
                        regions=pq.spatial_spans,
                        output_dir=ASSETS_IMAGES_DIR,
                    )
                    if img_filename:
                        stats["imagens_recortadas"] += 1

                    # Preserve user problem flags/edits if re-running without reset
                    existing = conn.execute(
                        "SELECT tem_problema, descricao_problema FROM questoes WHERE id = ?",
                        (qid,),
                    ).fetchone()
                    tem_prob = int(existing["tem_problema"]) if existing else 0
                    desc_prob = existing["descricao_problema"] if existing else None

                    gab_page = (
                        (gab_res.question_pages or {}).get(pq.numero, gab_res.cargo_page)
                    )

                    conn.execute(
                        """
                        INSERT INTO questoes (
                            id, banca, orgao, ano, cargo, numero_questao,
                            area_conhecimento, topicos, texto_apoio, enunciado,
                            imagem_path, alternativas, gabarito,
                            pdf_origem_path, pagina_pdf, gabarito_pdf_path, pagina_gabarito,
                            tem_problema, descricao_problema
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(id) DO UPDATE SET
                            banca = excluded.banca,
                            orgao = excluded.orgao,
                            ano = excluded.ano,
                            cargo = excluded.cargo,
                            numero_questao = excluded.numero_questao,
                            area_conhecimento = excluded.area_conhecimento,
                            topicos = excluded.topicos,
                            texto_apoio = excluded.texto_apoio,
                            enunciado = excluded.enunciado,
                            imagem_path = excluded.imagem_path,
                            alternativas = excluded.alternativas,
                            gabarito = excluded.gabarito,
                            pdf_origem_path = excluded.pdf_origem_path,
                            pagina_pdf = excluded.pagina_pdf,
                            gabarito_pdf_path = excluded.gabarito_pdf_path,
                            pagina_gabarito = excluded.pagina_gabarito
                        """,
                        (
                            qid,
                            banca,
                            orgao,
                            ano,
                            sub.cargo,
                            pq.numero,
                            pq.area_conhecimento,
                            json.dumps(pq.topicos, ensure_ascii=False),
                            pq.texto_apoio,
                            pq.enunciado,
                            img_filename,
                            json.dumps(pq.alternativas, ensure_ascii=False),
                            letter,
                            rel_pdf_path,
                            pq.pagina_pdf,
                            rel_gab_path,
                            gab_page,
                            tem_prob,
                            desc_prob,
                        ),
                    )
                    valid_inserted_this_sub += 1
                    stats["questoes_inseridas"] += 1

                expected_valid = len(gab_res.valid_answers)
                if valid_inserted_this_sub != expected_valid:
                    missing_nums = sorted(set(gab_res.valid_answers.keys()) - {q.numero for q in parsed_qs})
                    logger.warning(
                        "[ALERTA CONTAGEM] %s: inseridas=%d vs esperadas_no_gabarito=%d (anuladas=%d, faltantes=%s)",
                        sub.exam_sub_id,
                        valid_inserted_this_sub,
                        expected_valid,
                        len(gab_res.annulled_questions),
                        missing_nums,
                    )
                else:
                    logger.info(
                        "[OK] %-26s | inseridas=%2d/%2d válidas | anuladas_descartadas=%d",
                        sub.exam_sub_id,
                        valid_inserted_this_sub,
                        expected_valid,
                        annulled_skipped_this_sub,
                    )

                stats["cadernos_processados"] += 1

            doc.close()

    logger.info("Resumo final da extração: %s", json.dumps(stats, ensure_ascii=False))
    return stats


def main() -> None:
    ap = argparse.ArgumentParser(description="Extrator determinístico offline FAPEC Questões")
    ap.add_argument("--reset", action="store_true", help="Recria os registros da tabela questoes do zero")
    args = ap.parse_args()
    run_extraction(reset_questions=args.reset)


if __name__ == "__main__":
    main()
