import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "varejo.db"

if DB_PATH.exists():
    DB_PATH.unlink()

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# =========================
# SCHEMA
# =========================

cur.executescript("""
CREATE TABLE filiais (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome_loja TEXT NOT NULL,
    cidade TEXT NOT NULL,
    estado TEXT NOT NULL,
    data_inauguracao TEXT
);

CREATE TABLE produtos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome_produto TEXT NOT NULL,
    categoria TEXT NOT NULL,
    subcategoria TEXT,
    unidade_medida TEXT,
    preco_custo REAL NOT NULL,
    preco_venda REAL NOT NULL,
    estoque INTEGER DEFAULT 0
);

CREATE TABLE clientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL,
    cpf TEXT,
    cidade TEXT,
    estado TEXT,
    data_cadastro TEXT,
    segmento TEXT,
    sexo TEXT
);

CREATE TABLE vendas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    data_venda TEXT NOT NULL,
    id_filial INTEGER NOT NULL,
    id_cliente INTEGER,
    canal_venda TEXT,
    FOREIGN KEY (id_filial) REFERENCES filiais(id),
    FOREIGN KEY (id_cliente) REFERENCES clientes(id)
);

CREATE TABLE itens_venda (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    id_venda INTEGER NOT NULL,
    id_produto INTEGER NOT NULL,
    quantidade INTEGER NOT NULL,
    preco_venda_praticado REAL NOT NULL,
    FOREIGN KEY (id_venda) REFERENCES vendas(id),
    FOREIGN KEY (id_produto) REFERENCES produtos(id)
);

CREATE TABLE estoque (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    id_filial INTEGER NOT NULL,
    id_produto INTEGER NOT NULL,
    quantidade_disponivel INTEGER NOT NULL DEFAULT 0,
    data_atualizacao TEXT,
    FOREIGN KEY (id_filial) REFERENCES filiais(id),
    FOREIGN KEY (id_produto) REFERENCES produtos(id)
);
""")

# =========================
# FILIAIS
# =========================

filiais = [
    ("Filial Centro",    "Maceió",    "AL", "2015-03-10"),
    ("Filial Norte",     "Arapiraca", "AL", "2017-06-22"),
    ("Filial Sul",       "Penedo",    "AL", "2019-01-15"),
    ("Filial Leste",     "Palmeira",  "AL", "2020-08-01"),
]
cur.executemany("INSERT INTO filiais (nome_loja, cidade, estado, data_inauguracao) VALUES (?,?,?,?)", filiais)

# =========================
# PRODUTOS
# =========================

produtos = [
    ("Arroz 5kg",          "Alimentos",  "Grãos",     "UN",  8.50,  14.90, 120),
    ("Feijão 1kg",         "Alimentos",  "Grãos",     "UN",  4.20,   7.50,  90),
    ("Açúcar 2kg",         "Alimentos",  "Grãos",     "UN",  5.00,   8.90,  80),
    ("Óleo de Soja 900ml", "Alimentos",  "Óleos",     "UN",  6.30,  10.50,  70),
    ("Macarrão 500g",      "Alimentos",  "Massas",    "UN",  2.80,   4.90,  150),
    ("Café 500g",          "Bebidas",    "Café",      "UN",  9.00,  15.90,  60),
    ("Leite Integral 1L",  "Bebidas",    "Laticínios","UN",  3.50,   5.90,  200),
    ("Refrigerante 2L",    "Bebidas",    "Refrigerantes","UN",4.50,   7.90,  180),
    ("Água Mineral 1,5L",  "Bebidas",    "Água",      "UN",  1.20,   2.50,  250),
    ("Cerveja 350ml",      "Bebidas",    "Cerveja",   "UN",  2.00,   3.90,  300),
    ("Sabão em Pó 1kg",    "Limpeza",    "Lavanderia","UN",  6.00,  11.90,  75),
    ("Detergente 500ml",   "Limpeza",    "Cozinha",   "UN",  1.50,   2.90,  100),
    ("Amaciante 2L",       "Limpeza",    "Lavanderia","UN",  7.00,  12.90,  50),
    ("Desinfetante 1L",    "Limpeza",    "Limpeza Geral","UN",3.00,  5.90,  0),
    ("Papel Higiênico 12un","Higiene",   "Papel",     "UN",  8.00,  14.90,  90),
    ("Shampoo 400ml",      "Higiene",    "Cabelo",    "UN", 10.00,  18.90,  55),
    ("Creme Dental 90g",   "Higiene",    "Dental",    "UN",  3.50,   6.90,  80),
    ("Sabonete 90g",       "Higiene",    "Banho",     "UN",  1.00,   2.50,  120),
    ("Frango Inteiro kg",  "Carnes",     "Aves",      "KG",  9.00,  15.90,  40),
    ("Carne Bovina kg",    "Carnes",     "Bovina",    "KG", 28.00,  45.90,  30),
    ("Pão Francês kg",     "Padaria",    "Pão",       "KG",  5.00,   9.90,  20),
    ("Biscoito 200g",      "Alimentos",  "Biscoitos", "UN",  2.00,   4.50,  110),
    ("Iogurte 170g",       "Bebidas",    "Laticínios","UN",  2.50,   4.90,  85),
    ("Queijo Mussarela kg","Laticínios", "Queijo",    "KG", 22.00,  38.90,  25),
    ("Manteiga 200g",      "Laticínios", "Manteiga",  "UN",  7.50,  13.90,  45),
]
cur.executemany(
    "INSERT INTO produtos (nome_produto, categoria, subcategoria, unidade_medida, preco_custo, preco_venda, estoque) VALUES (?,?,?,?,?,?,?)",
    produtos
)

# =========================
# CLIENTES
# =========================

import random
random.seed(42)

nomes_m = ["Carlos Silva","João Souza","Pedro Alves","Lucas Ferreira","Rafael Costa",
           "Marcos Lima","André Nunes","Gustavo Rocha","Felipe Mendes","Bruno Carvalho"]
nomes_f = ["Ana Oliveira","Maria Santos","Julia Pereira","Fernanda Gomes","Camila Martins",
           "Patrícia Araújo","Larissa Ribeiro","Beatriz Nascimento","Letícia Moura","Sandra Xavier"]
cidades = ["Maceió","Arapiraca","Penedo","Palmeira","União","Delmiro","Piaçabuçu"]

clientes = []
for i, nome in enumerate(nomes_m + nomes_f):
    sexo = "M" if i < 10 else "F"
    cidade = random.choice(cidades)
    data = f"202{random.randint(0,4)}-{random.randint(1,12):02d}-{random.randint(1,28):02d}"
    clientes.append((nome, cidade, "AL", data, "Varejo", sexo))

cur.executemany(
    "INSERT INTO clientes (nome, cidade, estado, data_cadastro, segmento, sexo) VALUES (?,?,?,?,?,?)",
    clientes
)

# =========================
# VENDAS E ITENS
# =========================

import datetime

vendas_data = []
itens_data = []

venda_id = 1
datas = []
start = datetime.date(2024, 1, 1)
for d in range(365):
    datas.append((start + datetime.timedelta(days=d)).strftime("%Y-%m-%d"))

for filial_id in range(1, 5):
    for data in datas:
        n_vendas = random.randint(2, 6)
        for _ in range(n_vendas):
            cliente_id = random.randint(1, 20)
            canal = random.choice(["Loja Física", "App", "WhatsApp"])
            vendas_data.append((data, filial_id, cliente_id, canal))
            n_itens = random.randint(1, 5)
            produtos_escolhidos = random.sample(range(1, 26), n_itens)
            for pid in produtos_escolhidos:
                qtd = random.randint(1, 8)
                # busca preco do produto (índice 0-based, produto id = pid)
                preco_base = produtos[pid-1][6]  # preco_venda está no índice 6... 
                # correto: produtos[pid-1] = (nome, cat, subcat, un, custo, venda, estoque)
                preco_venda_p = produtos[pid-1][5]
                desconto = random.choice([0, 0, 0, 0.05, 0.10])
                preco_praticado = round(preco_venda_p * (1 - desconto), 2)
                itens_data.append((venda_id, pid, qtd, preco_praticado))
            venda_id += 1

cur.executemany(
    "INSERT INTO vendas (data_venda, id_filial, id_cliente, canal_venda) VALUES (?,?,?,?)",
    vendas_data
)
cur.executemany(
    "INSERT INTO itens_venda (id_venda, id_produto, quantidade, preco_venda_praticado) VALUES (?,?,?,?)",
    itens_data
)

# =========================
# ESTOQUE
# =========================

estoque_data = []
for filial_id in range(1, 5):
    for pid in range(1, 26):
        qtd = random.randint(0, 200)
        if pid == 14:  # Desinfetante zerado
            qtd = 0
        estoque_data.append((filial_id, pid, qtd, "2024-12-31"))

cur.executemany(
    "INSERT INTO estoque (id_filial, id_produto, quantidade_disponivel, data_atualizacao) VALUES (?,?,?,?)",
    estoque_data
)

conn.commit()
conn.close()
print(f"Banco criado: {DB_PATH}")
print(f"  Filiais  : 4")
print(f"  Produtos : 25")
print(f"  Clientes : 20")
print(f"  Vendas   : {len(vendas_data)}")
print(f"  Itens    : {len(itens_data)}")