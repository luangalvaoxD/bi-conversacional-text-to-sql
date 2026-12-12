# BI conversacional com Text-to-SQL

Pergunta em português → SQL → resposta no canal de mensagem. Trabalho de conclusão de curso em Sistemas de
Informação (2026), com **avaliação medida em dataset próprio** — e, diferente de um case study, aqui está o
código do avaliador para você reproduzir os números.

[![ci](https://github.com/luangalvaoxD/bi-conversacional-text-to-sql/actions/workflows/ci.yml/badge.svg)](https://github.com/luangalvaoxD/bi-conversacional-text-to-sql/actions/workflows/ci.yml)

## O problema

Em boa parte das empresas, quem decide depende de quem sabe SQL. Pedido de relatório entra na fila da TI e
volta dias depois, muitas vezes respondendo outra pergunta. A proposta era dar acesso direto ao dado com o
banco protegido: o usuário pergunta, o sistema monta a consulta, executa em modo somente leitura e devolve
o resultado no canal que a pessoa já usa.

## Resultados medidos

| Avaliação | Perguntas | Acertos | Acurácia de execução |
|---|---|---|---|
| Via servidor (`eval/eval_results.json`) | 51 | 49 | **96,1%** |
| Direta no provedor do modelo (`eval/eval_results_varejo.json`) | 50 | 24 | 48,0% |

Por complexidade, na avaliação via servidor:

| Complexidade | Perguntas | Acertos | % |
|---|---|---|---|
| Iniciante | 20 | 20 | 100% |
| Intermediário | 20 | 20 | 100% |
| Avançado | 11 | 9 | 81,8% |
| **Total** | **51** | **49** | **96,1%** |

**Por que dois números.** São procedimentos distintos: prompt diferente, conjunto de perguntas diferente e
execução em pontos diferentes do sistema. A diferença não pode ser atribuída a uma causa específica — está
registrada como limitação no TCC. A leitura honesta é que o resultado é sensível à engenharia de prompt e ao
conjunto de avaliação, e que medir isso faz parte do trabalho.

## Como funciona

```
canal de mensagem (webhook)
        │
        ▼
automação low-code (workflow em n8n/)
        │
        ▼
API Express (/query)  ──►  modelo com temperatura baixa
        │                        │
        ▼                        ▼
base SQLite (sintética)  ◄── consulta gerada
        │
        ▼
resultado formatado ──► volta para a conversa
```

A API monta o contexto de esquema, pede a consulta ao modelo, executa em somente leitura e devolve o
resultado. O workflow do n8n cuida do recebimento da mensagem, da chamada à API e da resposta.

## Estrutura

```
server.js                     API Express: /query, /health, esquema + modelo + SQLite
scripts/create_db.py          Gera a base sintética do zero (25 produtos, 20 clientes, ~6k vendas)
eval/perguntas_varejo.json    51 perguntas com gabarito SQL, por complexidade
eval/run_eval.py              Avaliação via endpoint /query
eval/eval_varejo.py           Avaliação direta no provedor do modelo
eval/eval_results*.json       Resultados salvos de cada execução
tests/test_avaliacao.py       Testes do dataset, da base, da métrica e da higiene do código
n8n/workflow_bi_gerente.json  Workflow importável (sanitizado)
.github/workflows/ci.yml      CI: gera a base, roda os testes e checa a sintaxe do servidor
```

## Rodando

```bash
npm install
cp .env.example .env      # GOOGLE_API_KEY
python scripts/create_db.py
npm start                 # http://localhost:3001
```

Avaliação com o servidor no ar:

```bash
pip install -r requirements-dev.txt
python eval/run_eval.py
```

## Testes

```bash
pip install -r requirements-dev.txt
python scripts/create_db.py
pytest -q
```

O que a suíte cobre, sem precisar de chave de API:

- as 51 perguntas existem, têm gabarito e categoria válida;
- **todo gabarito executa na base** (pega erro de esquema antes de culpar o modelo);
- a métrica registrada é aritmeticamente consistente (49/51 = 96,1%) e as categorias batem com o dataset;
- a normalização de resultado ignora ordem e arredonda;
- nenhuma credencial hardcoded no código.

## Decisões técnicas

- **Temperatura baixa** (0,1) para reduzir variabilidade da consulta gerada.
- **Somente leitura**, com validação antes da execução.
- **Entrega no canal de mensagem** em vez de mais um painel: elimina a curva de adoção.
- **Avaliação reprodutível**: perguntas e gabarito em arquivo, resultado salvo a cada execução — inclusive
  os dois conjuntos que divergem.

## Limitações

- Base **sintética**, com esquema pequeno o suficiente para caber no prompt — não escala para um ERP real
  (aí entraria catálogo de tabelas e recuperação de esquema por similaridade).
- Consulta executada sem `EXPLAIN`/limite de custo; em produção seria necessário parsear (ex.: `sqlglot`) e
  restringir a `SELECT`.
- Não mediu usabilidade nem impacto organizacional — está explícito no TCC.
- Áudio não é tratado.

## Segurança e dados

- Nenhuma credencial versionada: a chave do modelo fica no `.env`.
- A base é **gerada por script**, com dados fictícios — não há dado de cliente neste repositório.
- O workflow do n8n foi sanitizado (chave, tokens e nome de instância substituídos por placeholders).

## Autor

Luan Cardoso Barros Galvão — [portfólio](https://luangalvaoxd.github.io) ·
[LinkedIn](https://linkedin.com/in/dev-luan) · luangalvao.data@gmail.com
