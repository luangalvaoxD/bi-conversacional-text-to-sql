require('dotenv').config();
const express = require('express');
const { GoogleGenerativeAI } = require('@google/generative-ai');
const initSqlJs = require('sql.js');
const fs = require('fs');
const path = require('path');

const app = express();
app.use(express.json());

const GEMINI_API_KEY = process.env.GOOGLE_API_KEY;
const genai = new GoogleGenerativeAI(GEMINI_API_KEY);
const model = genai.getGenerativeModel({ model: 'gemini-2.5-flash' });

const DB_PATH = process.env.DB_PATH || './varejo.db';
const PORT = process.env.PORT || 3001;

async function getDB() {
  const SQL = await initSqlJs();
  const fileBuffer = fs.readFileSync(DB_PATH);
  return new SQL.Database(fileBuffer);
}

async function saveDB(db) {
  const data = db.export();
  fs.writeFileSync(DB_PATH, Buffer.from(data));
}

function getSchema(db) {
  const res = db.exec("SELECT name FROM sqlite_master WHERE type='table'");
  if (!res.length) return '';

  const tables = res[0].values.map(r => r[0]);

  return tables.map(name => {
    const info = db.exec(`PRAGMA table_info(\`${name}\`)`);
    const cols = info[0]?.values.map(r => r[1]).join(', ') || '';
    return `${name}(${cols})`;
  }).join('\n');
}

function queryDB(db, sql) {
  const res = db.exec(sql);
  if (!res.length) return [];
  const { columns, values } = res[0];
  return values.map(row =>
    Object.fromEntries(columns.map((col, i) => [col, row[i]]))
  );
}

// =========================
// TEXT-TO-SQL (Gemini)
// =========================

async function textToSQL(question, context = '', schema = '') {
  const prompt = `
Você é um gerador de SQL para SQLite especializado em dados de varejo.

Schema do banco de dados:
${schema}

Informações Importantes sobre Data e Tempo:
- A data de referência atual do sistema (hoje) é 31 de dezembro de 2024 (2024-12-31).
- Toda consulta relativa a tempo (como "hoje", "ontem", "este mês", "últimos 30 dias", "este ano") deve ser calculada tendo "2024-12-31" como data de referência.
- Exemplo: se perguntado por "vendas de ontem", filtre por data_venda = '2024-12-30'.
- Para extrair o ano e o mês de datas em agrupamentos ou filtros no SQLite, use strftime('%Y-%m', coluna).

Diretrizes de Negócio e Convenções de Colunas:
1. Nomes de Filiais e Clientes:
   - Sempre que a pergunta se referir a "filial" ou "loja" (ex: "vendas por filial", "qual filial"), faça JOIN com a tabela 'filiais' e projete/agrupe pelo nome da loja ('f.nome_loja') em vez de usar 'id_filial', a menos que seja pedido apenas o ID.
   - Sempre que a pergunta se referir a "cliente" (ex: "faturamento por cliente", "qual cliente gastou mais"), faça JOIN com a tabela 'clientes' e projete/agrupe pelo nome do cliente ('c.nome') em vez do ID.
2. Métricas Monetárias e Arredondamento:
   - Sempre que calcular valores monetários (faturamento, receita, gasto total, desconto total, preço médio, margem, etc.), utilize ROUND(..., 2) para arredondar para duas casas decimais.
3. Projeção de Métricas de Ordenação/Rankings:
   - Se a pergunta pedir um ranking, o maior, o menor ou o mais/menos de algo (ex: "produto mais caro", "cliente que mais gastou", "produto mais vendido", "dia com mais vendas"), inclua no SELECT tanto o nome/identificação do registro quanto o valor calculado da métrica que determinou a ordenação (ex: SELECT nome_produto, preco_venda; ou SELECT nome_produto, SUM(quantidade) AS total).
4. Margem de Lucro:
   - A margem de lucro de um produto é calculada como (preco_venda - preco_custo).
5. Desconto Praticado:
   - O total de desconto de itens vendidos é calculado comparando o preço cadastrado do produto com o preço praticado: SUM(quantidade * (preco_venda - preco_venda_praticado)), onde preco_venda vem da tabela 'produtos' e preco_venda_praticado e quantidade vêm de 'itens_venda'.
6. Total de Vendas (Quantidade vs Faturamento):
   - Se a pergunta pedir "total de vendas" ou "quantidade de vendas" em sentido de transações, utilize COUNT(id) da tabela 'vendas'. Se pedir "faturamento", utilize a soma do valor praticado (quantidade * preco_venda_praticado).
7. Evite Window Functions complexas se puder:
   - Para obter o maior/menor valor ou primeiro colocado, prefira usar ORDER BY com LIMIT 1.
8. Filtro de Sexo dos Clientes:
   - Na tabela 'clientes', a coluna 'sexo' utiliza os caracteres 'F' para Feminino e 'M' para Masculino. Use sempre 'F' ou 'M' nos filtros de sexo, nunca 'Feminino' ou 'Masculino'.

${context ? `Contexto adicional sobre a consulta: ${context}` : ''}

Regras OBRIGATÓRIAS:
- Use APENAS as tabelas e colunas listadas no schema acima.
- Não invente tabelas ou colunas.
- Sintaxe SQLite (use LIMIT, não FETCH FIRST).
- Responda APENAS com o SQL puro, sem explicações, sem markdown, sem formatar com \`\`\` (backticks).

Pergunta: ${question}

SQL:`.trim();

  const result = await model.generateContent(prompt);
  let sql = result.response.text().trim();
  sql = sql.replace(/```sql|```/gi, '').trim();

  return sql;
}

// =========================
// DATABASE (Coca-Cola)
// =========================

function seedDatabase(db) {
  // Verificar se existe o produto Coca-Cola
  const rows = queryDB(db, "SELECT id FROM produtos WHERE nome_produto = 'Coca-Cola 350ml'");
  if (rows.length === 0) {
    console.log("Semeando produtos de Coca-Cola no banco...");
    db.run("INSERT INTO produtos (id, nome_produto, categoria, subcategoria, unidade_medida, preco_custo, preco_venda, estoque) VALUES (26, 'Coca-Cola 350ml', 'Bebidas', 'Refrigerantes', 'UN', 2.00, 4.00, 150)");
    db.run("INSERT INTO produtos (id, nome_produto, categoria, subcategoria, unidade_medida, preco_custo, preco_venda, estoque) VALUES (27, 'Coca-Cola Zero 350ml', 'Bebidas', 'Refrigerantes', 'UN', 2.00, 4.00, 120)");

    // Inserir itens na tabela
    db.run("INSERT INTO estoque (id_filial, id_produto, quantidade_disponivel, data_atualizacao) VALUES (1, 26, 150, '2024-12-31')");
    db.run("INSERT INTO estoque (id_filial, id_produto, quantidade_disponivel, data_atualizacao) VALUES (2, 26, 80, '2024-12-31')");
    db.run("INSERT INTO estoque (id_filial, id_produto, quantidade_disponivel, data_atualizacao) VALUES (3, 26, 95, '2024-12-31')");
    db.run("INSERT INTO estoque (id_filial, id_produto, quantidade_disponivel, data_atualizacao) VALUES (4, 26, 110, '2024-12-31')");
    db.run("INSERT INTO estoque (id_filial, id_produto, quantidade_disponivel, data_atualizacao) VALUES (1, 27, 120, '2024-12-31')");
    db.run("INSERT INTO estoque (id_filial, id_produto, quantidade_disponivel, data_atualizacao) VALUES (2, 27, 60, '2024-12-31')");
    db.run("INSERT INTO estoque (id_filial, id_produto, quantidade_disponivel, data_atualizacao) VALUES (3, 27, 75, '2024-12-31')");
    db.run("INSERT INTO estoque (id_filial, id_produto, quantidade_disponivel, data_atualizacao) VALUES (4, 27, 90, '2024-12-31')");

    db.run("INSERT INTO vendas (id, data_venda, id_filial, id_cliente, canal_venda) VALUES (10001, '2024-12-28', 1, 1, 'Loja Física')");
    db.run("INSERT INTO vendas (id, data_venda, id_filial, id_cliente, canal_venda) VALUES (10002, '2024-12-29', 1, 2, 'WhatsApp')");
    db.run("INSERT INTO vendas (id, data_venda, id_filial, id_cliente, canal_venda) VALUES (10003, '2024-12-30', 2, 3, 'Loja Física')");
    db.run("INSERT INTO vendas (id, data_venda, id_filial, id_cliente, canal_venda) VALUES (10004, '2024-12-31', 1, 4, 'App')");

    db.run("INSERT INTO itens_venda (id_venda, id_produto, quantidade, preco_venda_praticado) VALUES (10001, 26, 2, 4.00)");
    db.run("INSERT INTO itens_venda (id_venda, id_produto, quantidade, preco_venda_praticado) VALUES (10001, 27, 1, 4.00)");
    db.run("INSERT INTO itens_venda (id_venda, id_produto, quantidade, preco_venda_praticado) VALUES (10002, 26, 5, 4.00)");
    db.run("INSERT INTO itens_venda (id_venda, id_produto, quantidade, preco_venda_praticado) VALUES (10002, 27, 3, 4.00)");
    db.run("INSERT INTO itens_venda (id_venda, id_produto, quantidade, preco_venda_praticado) VALUES (10003, 26, 1, 4.00)");
    db.run("INSERT INTO itens_venda (id_venda, id_produto, quantidade, preco_venda_praticado) VALUES (10003, 27, 2, 4.00)");
    db.run("INSERT INTO itens_venda (id_venda, id_produto, quantidade, preco_venda_praticado) VALUES (10004, 26, 3, 4.00)");
    db.run("INSERT INTO itens_venda (id_venda, id_produto, quantidade, preco_venda_praticado) VALUES (10004, 27, 4, 4.00)");
  }
}

// =========================
// ROTAS DE BI E TEXT-TO-SQL
// =========================

app.get('/health', (req, res) => {
  res.json({ status: 'ok', model: 'gemini-2.5-flash', db: DB_PATH });
});

app.get('/filiais', async (req, res) => {
  try {
    const db = await getDB();
    const data = queryDB(db, "SELECT id, nome_loja, cidade, estado FROM filiais");
    db.close();
    res.json(data);
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.post('/query', async (req, res) => {
  const { question, numero } = req.body;

  if (!question) {
    return res.status(400).json({ error: 'Campo "question" obrigatório' });
  }

  try {
    const db = await getDB();
    const schema = getSchema(db);

    // Buscar contexto adicional se o número for enviado
    let context = '';
    if (numero) {
      const stateRows = queryDB(db, `SELECT filial_id FROM bot_estado_gerente WHERE numero = '${numero.replace(/'/g, "''")}'`);
      if (stateRows.length > 0 && stateRows[0].filial_id) {
        context = `O gerente está filtrando especificamente a filial com id = ${stateRows[0].filial_id}. Filtre as tabelas de vendas ou estoque por id_filial = ${stateRows[0].filial_id} onde for apropriado.`;
      }
    }

    const sql = await textToSQL(question, context, schema);
    console.log(`[Text-To-SQL] Questão: "${question}" -> SQL: ${sql}`);

    const data = queryDB(db, sql);
    db.close();
    res.json({ question, sql, data });
  } catch (err) {
    res.status(500).json({ error: err.message, question });
  }
});

// ===================================
// ROTAS DE ESTADO E DUPLICIDADE (n8n)
// ===================================

app.get('/cliente/estado/:numero', async (req, res) => {
  const { numero } = req.params;
  try {
    const db = await getDB();
    let rows = queryDB(db, `SELECT estado, filial_id, contexto_adicional FROM bot_estado_gerente WHERE numero = '${numero.replace(/'/g, "''")}'`);

    if (rows.length === 0) {
      db.run(`INSERT INTO bot_estado_gerente (numero, estado, filial_id, contexto_adicional) VALUES (?, 'LIVRE', NULL, '')`, [numero]);
      await saveDB(db);
      rows = [{ estado: 'LIVRE', filial_id: null, contexto_adicional: '' }];
    }

    db.close();
    res.json({
      estado: rows[0].estado,
      filial_id: rows[0].filial_id,
      contexto_adicional: rows[0].contexto_adicional,
      carrinho: [], // Compatibilidade com o nó Montar Contexto
      dados_checkout: {} // Compatibilidade com o nó Montar Contexto
    });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.post('/cliente/definir-contexto', async (req, res) => {
  const { numero, filial_id } = req.body;
  if (!numero) {
    return res.status(400).json({ error: 'Campo "numero" é obrigatório' });
  }
  try {
    const db = await getDB();
    const parsedFilialId = filial_id === 'null' || filial_id === null ? null : parseInt(filial_id);
    db.run(`UPDATE bot_estado_gerente SET filial_id = ? WHERE numero = ?`, [parsedFilialId, numero]);
    await saveDB(db);
    db.close();
    res.json({ success: true, filial_id: parsedFilialId });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.post('/mensagens/verificar', async (req, res) => {
  const { messageId } = req.body;
  if (!messageId) {
    // Se não tiver ID (ex: evento de presença), não é duplicada.
    // Sempre devolvemos um objeto único (nunca um array cru), para o n8n
    // não interpretar "vazio" como zero itens de saída e travar o fluxo.
    return res.json({ duplicada: false });
  }
  try {
    const db = await getDB();
    const rows = queryDB(db, `SELECT id FROM mensagens_processadas WHERE id = '${messageId.replace(/'/g, "''")}'`);
    db.close();
    res.json({ duplicada: rows.length > 0 });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

app.post('/mensagens/marcar', async (req, res) => {
  const { messageId } = req.body;
  if (!messageId) {
    return res.json({ success: true, ignored: true }); // Ignora mensagens sem ID sem quebrar a execução
  }
  try {
    const db = await getDB();
    db.run(`INSERT OR IGNORE INTO mensagens_processadas (id) VALUES (?)`, [messageId]);
    await saveDB(db);
    db.close();
    res.json({ success: true });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// =========================
// START
// =========================

app.listen(PORT, async () => {
  console.log(`Servidor rodando na porta ${PORT}`);
  console.log(`Banco: ${DB_PATH}`);

  // Inicialização de tabelas e sementes
  try {
    const db = await getDB();

    db.run(`CREATE TABLE IF NOT EXISTS bot_estado_gerente (
      numero TEXT PRIMARY KEY,
      estado TEXT DEFAULT 'LIVRE',
      filial_id INTEGER DEFAULT NULL,
      contexto_adicional TEXT DEFAULT ''
    )`);

    db.run(`CREATE TABLE IF NOT EXISTS mensagens_processadas (
      id TEXT PRIMARY KEY,
      processado_em DATETIME DEFAULT CURRENT_TIMESTAMP
    )`);

    // Seed dos refrigerantes Coca-Cola
    seedDatabase(db);

    await saveDB(db);
    db.close();
    console.log('Banco de dados local SQLite inicializado com sucesso.');
  } catch (err) {
    console.error('Erro na inicialização do banco:', err.message);
  }
});