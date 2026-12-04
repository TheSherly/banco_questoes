from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, field_validator


ValidOption = Literal["A", "B", "C", "D", "E"]
UltimoStatus = Literal["inedita", "acertou", "errou"]


class AreaCountOut(BaseModel):
    area_conhecimento: str
    total_questoes: int


class QuestaoOut(BaseModel):
    id: str
    banca: str
    orgao: str
    ano: int
    cargo: str
    numero_questao: int
    area_conhecimento: str
    topicos: list[str]
    texto_apoio: str | None = None
    enunciado: str
    imagem_path: str | None = None
    alternativas: dict[str, str]
    gabarito: str
    pdf_origem_path: str
    pagina_pdf: int
    gabarito_pdf_path: str | None = None
    pagina_gabarito: int | None = None
    tem_problema: bool
    descricao_problema: str | None = None
    ultimo_status: UltimoStatus = "inedita"
    ultima_alternativa: str | None = None
    total_tentativas: int = 0


class QuestoesListResponse(BaseModel):
    total: int
    items: list[QuestaoOut]


class ResponderRequest(BaseModel):
    alternativa_escolhida: str = Field(..., min_length=1, max_length=1)

    @field_validator("alternativa_escolhida")
    @classmethod
    def normalize_option(cls, v: str) -> str:
        up = v.strip().upper()
        if up not in {"A", "B", "C", "D", "E"}:
            raise ValueError("A alternativa deve ser A, B, C, D ou E.")
        return up


class ResponderResponse(BaseModel):
    questao_id: str
    alternativa_escolhida: str
    acertou: bool
    gabarito_correto: str
    total_tentativas: int
    ultimo_status: UltimoStatus


class ReportarProblemaRequest(BaseModel):
    descricao_problema: str = Field(..., min_length=3, max_length=1000)


class CorrigirQuestaoRequest(BaseModel):
    enunciado: str | None = None
    texto_apoio: str | None = None
    alternativas: dict[str, str] | None = None
    gabarito: str | None = None
    area_conhecimento: str | None = None
    topicos: list[str] | None = None
    imagem_path: str | None = None
    resolver_problema: bool = True

    @field_validator("gabarito")
    @classmethod
    def validate_gabarito(cls, v: str | None) -> str | None:
        if v is None:
            return None
        up = v.strip().upper()
        if up not in {"A", "B", "C", "D", "E"}:
            raise ValueError("O gabarito deve ser A, B, C, D ou E.")
        return up


class DesempenhoDia(BaseModel):
    data: str
    acertos: int
    erros: int
    total: int
    taxa_acerto: float


class DesempenhoArea(BaseModel):
    area_conhecimento: str
    total_banco: int
    respondidas: int
    acertos: int
    erros: int
    taxa_acerto: float


class DesempenhoResponse(BaseModel):
    total_questoes_banco: int
    questoes_unicas_respondidas: int
    total_respondidas: int
    total_acertos: int
    total_erros: int
    taxa_acerto: float
    fila_erradas: int
    problemas_pendentes: int
    evolucao_temporal: list[DesempenhoDia]
    por_area: list[DesempenhoArea]
