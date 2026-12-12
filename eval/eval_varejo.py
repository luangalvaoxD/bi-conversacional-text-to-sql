import json
import sqlite3
import re
from pathlib import Path
import google.genai as genai
import os
from dotenv import load_dotenv

# =========================
# CONFIG
# =========================


load_dotenv()
MODEL = "gemini-2.5-flash"
GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY")
client = genai.Client(api_key=GOOGLE_API_KEY)

DATA_PATH = Path(__file__).parent / "perguntas_varejo.json"
DB_PATH   = Path(__file__).parent.parent / "varejo.db"

# =========================
# NORMALIZAÇÃO SQL
# =========================

def normalize(sql: str) -> str:
    sql = sql.strip()
    sql = re.sub(r"```(?:sql|sqlite)?\s*", "", sql, flags=re.IGNORECASE)
    sql = sql.strip().lower()
    sql = re.sub(r"\s+", " ", sql)
    sql = sql.rstrip(";").strip()
    match = re.search(r"(select\s.+)", sql, re.DOTALL | re.IGNORECASE)
    return match.group(1).strip().rstrip(";") if match else sql.strip()

# =========================
# SCHEMA
# =========================

def get_schema(db_path: str) -> str:
    conn = sqlite3.connect(db_path)
    cur  = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cur.fetchall()
    schema = []
    for (table,) in tables:
        cur.execute(f"PRAGMA table_info(`{table}`)")
        cols = [col[1] for col in cur.fetchall()]
        schema.append(f"{table}({', '.join(cols)})")
    conn.close()
    return "\n".join(schema)

# =========================
# PROMPT
# =========================

def build_prompt(question: str, schema: str) -> str:
    return f"""Você é um gerador de SQL para SQLite especializado em dados de varejo.

Schema do banco:
{schema}

Regras OBRIGATÓRIAS:
- Use APENAS as tabelas e colunas listadas acima
- Não invente tabelas ou colunas
- Para datas use strftime('%Y-%m', coluna) — sintaxe SQLite
- Responda APENAS com o SQL, sem explicação, sem markdown

Pergunta: {question}

SQL:""".strip()

# =========================
# EXECUÇÃO SQL
# =========================

def run_sql(db_path: str, sql: str):
    try:
        conn = sqlite3.connect(db_path)
        cur  = conn.cursor()
        cur.execute(sql)
        res  = cur.fetchall()
        conn.close()
        return sorted([tuple(r) for r in res]), None
    except Exception as e:
        return None, str(e)

# =========================
# EXECUTION ACCURACY
# =========================

def execution_accuracy(db_path, pred_sql, gold_sql):
    pred_res, pred_err = run_sql(db_path, pred_sql)
    gold_res, gold_err = run_sql(db_path, gold_sql)
    if gold_err:
        return None, f"GOLD SQL erro: {gold_err}"
    if pred_err:
        return 0, f"PRED SQL erro: {pred_err}"
    return int(pred_res == gold_res), None

# =========================
# MODELO
# =========================

def ask_model(prompt: str) -> str:
    try:
        response = client.models.generate_content(
            model=MODEL,
            contents=prompt,
            config=genai.types.GenerateContentConfig(temperature=0)
        )
        raw = response.text
        return raw.strip() if raw else "-- erro: resposta vazia"
    except Exception as e:
        return f"-- erro: {e}"

# =========================
# MAIN
# =========================

with open(DATA_PATH, "r", encoding="utf-8") as f:
    data = json.load(f)

schema = get_schema(DB_PATH)

# contadores por categoria
categorias = ["simples", "media", "avancada"]
contadores = {c: {"total": 0, "exec_ok": 0, "exact_ok": 0, "erros": []} for c in categorias}

print(f"Avaliando {len(data)} exemplos com modelo '{MODEL}'...\n")
print("=" * 70)

for i, item in enumerate(data):
    question  = item["question"]
    gold_sql  = item["query"]
    categoria = item.get("categoria", "simples")

    prompt   = build_prompt(question, schema)
    raw      = ask_model(prompt)
    pred_sql = normalize(raw)
    gold_norm = normalize(gold_sql)

    em         = int(pred_sql == gold_norm)
    exec_score, err = execution_accuracy(DB_PATH, pred_sql, gold_sql)
    if exec_score is None:
        exec_score = 0

    contadores[categoria]["total"]    += 1
    contadores[categoria]["exec_ok"]  += exec_score
    contadores[categoria]["exact_ok"] += em
    if err:
        contadores[categoria]["erros"].append({"i": i+1, "q": question, "err": err})

    status = "✔" if exec_score else "✗"
    label  = f"[{categoria.upper()[:3]}]"
    print(f"[{i+1:03d}] {status} {label} {question}")
    if not exec_score:
        print(f"      PRED: {pred_sql[:100]}")
        print(f"      GOLD: {gold_norm[:100]}")
        if err:
            print(f"      ERR : {err}")
    print()

# =========================
# RESULTADOS POR CATEGORIA
# =========================

print("=" * 70)
print(f"{'CATEGORIA':<12} {'TOTAL':>6} {'EXEC ACC':>10} {'EXACT MATCH':>12} {'ERROS':>6}")
print("-" * 70)

total_g = exec_g = exact_g = erros_g = 0

for cat in categorias:
    c   = contadores[cat]
    t   = c["total"]
    ex  = c["exec_ok"]
    em  = c["exact_ok"]
    er  = len(c["erros"])
    total_g += t; exec_g += ex; exact_g += em; erros_g += er
    ea_pct  = f"{ex}/{t} ({ex/t:.0%})" if t else "-"
    em_pct  = f"{em}/{t} ({em/t:.0%})" if t else "-"
    print(f"{cat.upper():<12} {t:>6} {ea_pct:>10} {em_pct:>12} {er:>6}")

print("-" * 70)
ea_g = f"{exec_g}/{total_g} ({exec_g/total_g:.0%})" if total_g else "-"
em_g = f"{exact_g}/{total_g} ({exact_g/total_g:.0%})" if total_g else "-"
print(f"{'TOTAL':<12} {total_g:>6} {ea_g:>10} {em_g:>12} {erros_g:>6}")
print("=" * 70)

# =========================
# SALVA RESULTADOS
# =========================

result = {
    "model": MODEL,
    "total": total_g,
    "por_categoria": {
        cat: {
            "total": contadores[cat]["total"],
            "exec_accuracy": round(contadores[cat]["exec_ok"] / contadores[cat]["total"], 4) if contadores[cat]["total"] else 0,
            "exact_match":   round(contadores[cat]["exact_ok"] / contadores[cat]["total"], 4) if contadores[cat]["total"] else 0,
            "erros": contadores[cat]["erros"]
        }
        for cat in categorias
    },
    "global": {
        "exec_accuracy": round(exec_g / total_g, 4) if total_g else 0,
        "exact_match":   round(exact_g / total_g, 4) if total_g else 0,
    }
}

with open("eval_results_varejo.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

print("\nResultados salvos em eval_results_varejo.json")