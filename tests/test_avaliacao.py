"""Testes do avaliador de Text-to-SQL.

Não chamam LLM: verificam o que pode ser verificado sem chave —
o dataset, a base sintética, a aritmética das métricas e a higiene do código.
"""
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PERGUNTAS = ROOT / "eval" / "perguntas_varejo.json"
RESULTADOS = ROOT / "eval" / "eval_results.json"


@pytest.fixture(scope="session")
def db_path(tmp_path_factory):
    subprocess.run([sys.executable, str(ROOT / "scripts" / "create_db.py")], check=True)
    caminho = ROOT / "varejo.db"
    assert caminho.exists(), "create_db.py não gerou varejo.db"
    return caminho


@pytest.fixture(scope="session")
def perguntas():
    return json.loads(PERGUNTAS.read_text(encoding="utf-8"))


def test_dataset_tem_51_perguntas_com_gabarito(perguntas):
    assert len(perguntas) == 51
    assert {p["categoria"] for p in perguntas} == {"iniciante", "intermediario", "avancado"}
    for p in perguntas:
        assert p["question"].strip()
        assert p["query"].strip().lower().startswith("select")


def test_todo_gabarito_executa_na_base(perguntas, db_path):
    con = sqlite3.connect(db_path)
    falhas = []
    for i, p in enumerate(perguntas, 1):
        try:
            con.execute(p["query"]).fetchall()
        except Exception as e:  # noqa: BLE001
            falhas.append((i, p["question"][:60], str(e)))
    con.close()
    assert not falhas, f"gabarito inválido em {len(falhas)} pergunta(s): {falhas[:3]}"


def test_metrica_registrada_e_aritmeticamente_consistente():
    r = json.loads(RESULTADOS.read_text(encoding="utf-8"))
    assert r["total"] == 51
    assert r["exec_accuracy"] == pytest.approx(49 / 51)
    assert round(r["exec_accuracy"] * 100, 1) == 96.1

    acertos = sum(c["acertos"] for c in r["por_categoria"].values())
    total = sum(c["total"] for c in r["por_categoria"].values())
    assert (acertos, total) == (49, 51)
    assert r["sql_errors"] == 1


def test_categorias_do_resultado_batem_com_o_dataset(perguntas):
    r = json.loads(RESULTADOS.read_text(encoding="utf-8"))
    do_dataset = {}
    for p in perguntas:
        do_dataset[p["categoria"]] = do_dataset.get(p["categoria"], 0) + 1
    do_resultado = {k: v["total"] for k, v in r["por_categoria"].items()}
    assert do_resultado == do_dataset


def test_normalizacao_ignora_ordem_e_arredonda():
    import types
    sys.modules.setdefault("requests", types.ModuleType("requests"))  # run_eval importa requests

    sys.path.insert(0, str(ROOT / "eval"))
    from run_eval import normalize_rows

    a = [[2, 10.333], [1, 5.0]]
    b = [(1, 5.004), (2, 10.33)]
    assert normalize_rows(a) == normalize_rows(b)


def test_fonte_nao_tem_segredo_hardcoded():
    import re

    padrao = re.compile(r"AIza[0-9A-Za-z_-]{25,}|sk-[A-Za-z0-9]{25,}|AKIA[0-9A-Z]{16}")
    for arquivo in ROOT.rglob("*"):
        if not arquivo.is_file() or ".git" in arquivo.parts:
            continue
        if arquivo.suffix.lower() not in {".js", ".py", ".json", ".md", ".yml", ".yaml"}:
            continue
        texto = arquivo.read_text(encoding="utf-8", errors="ignore")
        assert not padrao.search(texto), f"credencial em {arquivo.relative_to(ROOT)}"
