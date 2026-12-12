import sqlite3
from pathlib import Path
DB_PATH = Path(__file__).parent.parent / "varejo.db"
conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()
cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
tables = cur.fetchall()
print('=== TABELAS ===')
for (t,) in tables:
    print(f'\n-- {t} --')
    cur.execute(f'PRAGMA table_info("{t}")')
    cols = cur.fetchall()
    for c in cols:
        print(f'  {c[1]} ({c[2]})')
    cur.execute(f'SELECT COUNT(*) FROM "{t}"')
    print(f'  -> {cur.fetchone()[0]} registros')

# Amostras de dados para entender valores reais
print('\n\n=== AMOSTRAS ===')
for (t,) in tables:
    cur.execute(f'SELECT * FROM "{t}" LIMIT 2')
    rows = cur.fetchall()
    print(f'\n{t}: {rows}')

conn.close()
