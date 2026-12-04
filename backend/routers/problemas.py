from __future__ import annotations

import json
from fastapi import APIRouter, HTTPException

from backend.database import db_session
from backend.routers.questoes import LATEST_ATTEMPT_CTE, fetch_questao_by_id, row_to_questao_out
from backend.schemas import CorrigirQuestaoRequest, QuestaoOut

router = APIRouter(prefix="/api", tags=["problemas"])


@router.get("/problemas", response_model=list[QuestaoOut])
def listar_problemas() -> list[QuestaoOut]:
    with db_session() as conn:
        sql = (
            LATEST_ATTEMPT_CTE
            + """
            SELECT
                q.*,
                rq.ultima_alternativa,
                rq.ultimo_acertou,
                COALESCE(rq.total_tentativas, 0) AS total_tentativas
            FROM questoes q
            LEFT JOIN resumo_questao rq ON rq.questao_id = q.id
            WHERE q.tem_problema = 1
            ORDER BY q.criado_em DESC, q.id ASC
            """
        )
        rows = conn.execute(sql).fetchall()
        return [row_to_questao_out(r) for r in rows]


@router.put("/questoes/{questao_id}/corrigir", response_model=QuestaoOut)
def corrigir_questao(questao_id: str, payload: CorrigirQuestaoRequest) -> QuestaoOut:
    with db_session() as conn:
        existing = conn.execute("SELECT * FROM questoes WHERE id = ?", (questao_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail=f"Questão '{questao_id}' não encontrada.")

        updates: dict[str, object] = {}
        if payload.enunciado is not None:
            updates["enunciado"] = payload.enunciado.strip()
        if payload.texto_apoio is not None:
            cleaned_sup = payload.texto_apoio.strip()
            updates["texto_apoio"] = cleaned_sup if cleaned_sup else None
        if payload.alternativas is not None:
            missing_keys = {"A", "B", "C", "D", "E"} - set(payload.alternativas.keys())
            if missing_keys:
                raise HTTPException(
                    status_code=400,
                    detail=f"As alternativas devem conter A, B, C, D e E. Faltando: {sorted(missing_keys)}",
                )
            updates["alternativas"] = json.dumps(
                {k: payload.alternativas[k].strip() for k in ("A", "B", "C", "D", "E")},
                ensure_ascii=False,
            )
        if payload.gabarito is not None:
            updates["gabarito"] = payload.gabarito
        if payload.area_conhecimento is not None and payload.area_conhecimento.strip():
            updates["area_conhecimento"] = payload.area_conhecimento.strip()
        if payload.topicos is not None:
            updates["topicos"] = json.dumps(
                [t.strip() for t in payload.topicos if t.strip()],
                ensure_ascii=False,
            )
        if "imagem_path" in payload.model_fields_set:
            if payload.imagem_path and payload.imagem_path.strip():
                updates["imagem_path"] = payload.imagem_path.strip().replace("\\", "/").split("/")[-1]
            else:
                updates["imagem_path"] = None

        if payload.resolver_problema:
            updates["tem_problema"] = 0
            updates["descricao_problema"] = None

        if updates:
            set_clause = ", ".join(f"{col} = ?" for col in updates.keys())
            conn.execute(
                f"UPDATE questoes SET {set_clause} WHERE id = ?",
                [*updates.values(), questao_id],
            )

        return fetch_questao_by_id(conn, questao_id)
