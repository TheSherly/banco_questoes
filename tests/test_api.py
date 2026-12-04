from __future__ import annotations

import shutil
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

import backend.database as db_mod
from backend.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    # Copy real populated DB into tmp_path so tests exercise the 516 extracted questions safely
    real_db = Path(__file__).resolve().parent.parent / "data" / "fapec_estudos.db"
    test_db = tmp_path / "test_fapec.db"
    shutil.copy2(real_db, test_db)
    monkeypatch.setattr(db_mod, "DB_PATH", test_db)
    with db_mod.db_session(test_db) as conn:
        conn.execute("DELETE FROM tentativas;")
        conn.execute("UPDATE questoes SET tem_problema = 0, descricao_problema = NULL;")
    with TestClient(app) as c:
        yield c


def test_health_and_areas(client: TestClient) -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    areas = client.get("/api/areas").json()
    assert len(areas) >= 6
    area_names = {a["area_conhecimento"] for a in areas}
    assert "Língua Inglesa" in area_names
    assert "Raciocínio Lógico e Matemático" in area_names
    rl_count = next(a["total_questoes"] for a in areas if a["area_conhecimento"] == "Raciocínio Lógico e Matemático")
    assert rl_count >= 49
    total = sum(a["total_questoes"] for a in areas)
    assert total >= 696


def test_answering_and_erradas_queue_lifecycle(client: TestClient) -> None:
    qs = client.get("/api/questoes", params={"status": "ineditas", "limit": 5}).json()
    assert qs["total"] >= 515
    q = qs["items"][0]
    qid = q["id"]
    correct = q["gabarito"]
    wrong = next(opt for opt in ("A", "B", "C", "D", "E") if opt != correct)

    # 1. Answer wrongly -> enters 'erradas' queue
    r1 = client.post(f"/api/questoes/{qid}/responder", json={"alternativa_escolhida": wrong})
    assert r1.status_code == 200
    assert r1.json()["acertou"] is False
    assert r1.json()["gabarito_correto"] == correct

    erradas = client.get("/api/questoes", params={"status": "erradas"}).json()
    assert erradas["total"] == 1
    assert erradas["items"][0]["id"] == qid
    assert erradas["items"][0]["ultimo_status"] == "errou"

    desemp = client.get("/api/desempenho").json()
    assert desemp["fila_erradas"] == 1
    assert desemp["total_erros"] == 1

    # 2. Answer rightly on retry -> automatically leaves 'erradas' queue!
    r2 = client.post(f"/api/questoes/{qid}/responder", json={"alternativa_escolhida": correct})
    assert r2.status_code == 200
    assert r2.json()["acertou"] is True
    assert r2.json()["total_tentativas"] == 2

    erradas_after = client.get("/api/questoes", params={"status": "erradas"}).json()
    assert erradas_after["total"] == 0

    acertadas_after = client.get("/api/questoes", params={"status": "acertadas"}).json()
    assert acertadas_after["total"] == 1
    assert acertadas_after["items"][0]["id"] == qid


def test_problem_reporting_and_inline_curation(client: TestClient) -> None:
    q = client.get("/api/questoes", params={"limit": 1}).json()["items"][0]
    qid = q["id"]

    rep = client.patch(
        f"/api/questoes/{qid}/reportar",
        json={"descricao_problema": "Texto cortado na alternativa C"},
    )
    assert rep.status_code == 200
    assert rep.json()["tem_problema"] is True

    probs = client.get("/api/problemas").json()
    assert any(p["id"] == qid for p in probs)

    fixed = client.put(
        f"/api/questoes/{qid}/corrigir",
        json={
            "enunciado": q["enunciado"] + " [Revisado]",
            "resolver_problema": True,
        },
    )
    assert fixed.status_code == 200
    assert fixed.json()["tem_problema"] is False
    assert fixed.json()["descricao_problema"] is None
    assert fixed.json()["enunciado"].endswith("[Revisado]")

    probs_after = client.get("/api/problemas").json()
    assert not any(p["id"] == qid for p in probs_after)


def test_static_pdf_and_asset_serving(client: TestClient) -> None:
    qs = client.get("/api/questoes", params={"limit": 100}).json()["items"]
    sample = qs[0]
    pdf_resp = client.get(f"/pdfs/{sample['pdf_origem_path']}")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"

    assert sample["gabarito_pdf_path"] is not None
    assert sample["pagina_gabarito"] is not None and sample["pagina_gabarito"] >= 1
    gab_resp = client.get(f"/pdfs/{sample['gabarito_pdf_path']}")
    assert gab_resp.status_code == 200
    assert gab_resp.headers["content-type"] == "application/pdf"

    # Multi-page gabarito check: MPMS Q01 is on page 4, Q45 is on page 5; UFMS 2018/2024 Assistente p.2, Técnico/Analista p.3
    mpms_q1 = client.get("/api/questoes/2023_mpms_res_ti_q01").json()
    mpms_q45 = client.get("/api/questoes/2023_mpms_res_ti_q45").json()
    assert mpms_q1["pagina_gabarito"] == 4
    assert mpms_q45["pagina_gabarito"] == 5
    ufms_ass = client.get("/api/questoes/2024_ufms_ass_ti_q01").json()
    ufms_ati = client.get("/api/questoes/2024_ufms_ati_q01").json()
    ufms_tec = client.get("/api/questoes/2024_ufms_tec_ti_q41").json()
    assert ufms_ass["gabarito"] == "D" and ufms_ass["pagina_gabarito"] == 2
    assert ufms_ati["gabarito"] == "A" and ufms_ati["pagina_gabarito"] == 3
    assert ufms_tec["gabarito"] == "C" and ufms_tec["pagina_gabarito"] == 3

    with_img = next((x for x in qs if x["imagem_path"]), None)
    if with_img:
        img_resp = client.get(f"/assets/{with_img['imagem_path']}")
        assert img_resp.status_code == 200
        assert "image/png" in img_resp.headers["content-type"]


def test_shared_support_text_propagates_to_all_questions_in_range(client: TestClient) -> None:
    # UFGD Q01..Q07 share the structured passage with title, author and numbered paragraphs [1]..[8]
    ufgd_ids = [f"2024_ufgd_ati_dados_q{i:02d}" for i in range(1, 8)]
    texts = [client.get(f"/api/questoes/{qid}").json()["texto_apoio"] for qid in ufgd_ids]
    assert all(t and t == texts[0] for t in texts)
    assert "# A inclusão da terceira idade" in texts[0]
    assert "## Gilda Figueiredo Ferraz de Andrade" in texts[0]
    assert "\n\n[4] " in texts[0]
    assert "\n\n[5] " in texts[0]

    # UFMS 2022 English Q26..Q30 all share Text I
    eng_ids = [f"2022_ufms_ati_dev_q{i:02d}" for i in range(26, 31)]
    eng_texts = [client.get(f"/api/questoes/{qid}").json()["texto_apoio"] for qid in eng_ids]
    assert all(t and t == eng_texts[0] for t in eng_texts)
    assert eng_texts[0].startswith("> Read Text I to answer questions 26 to 30.")
