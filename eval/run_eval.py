import json
import sqlite3
import re
import requests
from pathlib import Path

# =========================
# CONFIG
# =========================

SERVER_URL = "http://localhost:3001"
DATA_PATH = Path(__file__).parent / "perguntas_varejo.json"
DB_PATH = Path(__file__).parent.parent / "varejo.db"

# =========================
# NORMALIZAÇÃO DE RESULTADOS
# =========================

def normalize_rows(rows):
    """Normaliza lista de resultados para comparação independente de tipo/ordem e formato de dados."""
    normalized = []
    for row in rows:
        if isinstance(row, dict):
            # Se for dicionário (retorno do server), extrai apenas os valores
            normalized.append(tuple(round(v, 2) if isinstance(v, float) else v for v in row.values()))
        elif isinstance(row, (list, tuple)):
            normalized.append(tuple(round(v, 2) if isinstance(v, float) else v for v in row))
        else:
            normalized.append((round(row, 2) if isinstance(row, float) else row,))
    return sorted(normalized)

# =========================
# EXECUÇÃO GOLD SQL (local)
# =========================

def run_gold_sql(db_path: Path, sql: str):
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute(sql)
        rows = cur.fetchall()
        conn.close()
        return rows, None
    except Exception as e:
        return None, str(e)

# =========================
# CHAMADA AO ENDPOINT /query
# =========================

def query_server(question: str):
    try:
        resp = requests.post(
            f"{SERVER_URL}/query",
            json={"question": question},
            timeout=30
        )
        if resp.status_code != 200:
            return None, None, f"HTTP {resp.status_code}: {resp.text[:200]}"

        body = resp.json()
        if "error" in body:
            return None, body.get("sql"), f"Erro no server: {body['error']}"

        sql_gerado = body.get("sql", "")
        data = body.get("data", [])
        return data, sql_gerado, None

    except requests.exceptions.Timeout:
        return None, None, "Timeout (>30s)"
    except Exception as e:
        return None, None, str(e)

# =========================
# MAIN
# =========================

def main():
    if not DATA_PATH.exists():
        print(f"Erro: Arquivo {DATA_PATH} não encontrado.")
        return

    with open(DATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    total = 0
    exec_correct = 0
    errors = []
    fails = []
    por_categoria = {}

    print(f"Avaliando {len(data)} perguntas contra o servidor rodando em {SERVER_URL} ...\n")
    print("=" * 60)

    for i, item in enumerate(data):
        question = item["question"]
        gold_sql = item["query"]
        categoria = item.get("categoria", "geral")

        # Executa GOLD SQL localmente para termos o gabarito
        gold_res, gold_err = run_gold_sql(DB_PATH, gold_sql)
        if gold_err:
            print(f"[{i+1:03d}] [{categoria.upper()[:5]}] SKIP (GOLD SQL inválido: {gold_err})")
            continue

        gold_norm = normalize_rows(gold_res)

        # Envia pergunta ao server
        pred_res, pred_sql, pred_err = query_server(question)

        total += 1
        por_categoria.setdefault(categoria, {"total": 0, "ok": 0})
        por_categoria[categoria]["total"] += 1

        if pred_err:
            status = "ERRO"
            exec_score = 0
            errors.append({
                "i": i + 1,
                "categoria": categoria,
                "question": question,
                "err": pred_err,
                "sql": pred_sql
            })
        else:
            pred_norm = normalize_rows(pred_res)
            exec_score = int(pred_norm == gold_norm)
            status = "OK" if exec_score else "FAIL"

        if exec_score:
            exec_correct += 1
            por_categoria[categoria]["ok"] += 1
        else:
            fails.append({
                "i": i + 1,
                "categoria": categoria,
                "question": question,
                "pred_sql": pred_sql,
                "gold_sql": gold_sql,
                "pred_res_sample": str(pred_res[:3]) if pred_res else "Nenhum resultado",
                "gold_res_sample": str(gold_res[:3]) if gold_res else "Nenhum resultado"
            })

        print(f"[{i+1:03d}] [{categoria.upper()[:5]:5s}] {status}")
        print(f"  Q:    {question}")
        if pred_sql:
            print(f"  SQL:  {pred_sql}")
        if pred_err:
            print(f"  ERR:  {pred_err}")
        print()

    # =========================
    # RELATÓRIO DE RESULTADOS
    # =========================
    print("=" * 60)
    print(f"{'RESULTADO FINAL':^60}")
    print("=" * 60)
    print(f"TOTAL        : {total}")
    print(f"EXEC ACC     : {exec_correct}/{total} = {exec_correct/total:.1%}" if total else "EXEC ACC     : 0.0%")
    print(f"ERROS SQL    : {len(errors)}")
    print()
    print("Por categoria:")
    for cat, stats in sorted(por_categoria.items()):
        acc = (stats['ok'] / stats['total'] * 100) if stats['total'] else 0.0
        bar = "#" * int(acc / 5)
        print(f"  {cat:<15} {stats['ok']:>2}/{stats['total']:>2} = {acc:5.1f}%  [{bar:<20}]")
    print("=" * 60)

    if fails:
        print(f"\n{len(fails)} perguntas com FAIL:\n")
        for f in fails:
            print(f"  [{f['i']:03d}] [{f['categoria']}] {f['question']}")
            print(f"    PRED SQL: {f['pred_sql']}")
            print(f"    GOLD SQL: {f['gold_sql']}")
            print(f"    PRED RES: {f['pred_res_sample']}")
            print(f"    GOLD RES: {f['gold_res_sample']}")
            print()

    result = {
        "server": SERVER_URL,
        "total": total,
        "exec_accuracy": exec_correct / total if total else 0.0,
        "sql_errors": len(errors),
        "por_categoria": {
            cat: {
                "acertos": s["ok"],
                "total": s["total"],
                "pct": round((s["ok"]/s["total"]*100), 1) if s["total"] else 0.0
            } for cat, s in por_categoria.items()
        },
        "fails": fails,
        "errors": errors
    }

    with open("eval_results.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print("\nResultados detalhados salvos em eval_results.json")

if __name__ == "__main__":
    main()