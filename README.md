# BI conversacional com Text-to-SQL

> Estudo de caso. O código, o conjunto de perguntas e os dados não são publicados.

Pergunta em português → SQL → resposta no canal que o gestor já usa. Trabalho de conclusão de curso em
Sistemas de Informação (2026), com avaliação medida em dataset próprio — não em impressão.

## O problema

Em boa parte das empresas, quem decide depende de quem sabe SQL. Pedido de relatório entra na fila da TI e volta dias
depois, muitas vezes respondendo outra pergunta. A proposta era dar acesso direto ao dado, com o banco
protegido: o usuário pergunta, o sistema monta a consulta, executa e devolve o resultado.

## Como funciona

```
canal de mensagem ──► orquestrador (automação low-code)
                            │
                            ▼
                    API de consulta ──► modelo de linguagem (temperatura baixa)
                            │                        │
                            ▼                        ▼
                    banco relacional ◄──── consulta gerada
                            │
                            ▼
                    resultado formatado ──► mesma conversa
```

O orquestrador recebe a mensagem, chama a API com a pergunta, a API monta o contexto de esquema, pede a
consulta ao modelo, executa em modo somente leitura e devolve o resultado já formatado.

## Resultados medidos

| Avaliação | Perguntas | Acertos | Acurácia de execução |
|---|---|---|---|
| Via servidor | 51 | 49 | **96,1%** |
| Direta no provedor do modelo | 50 | 24 | 48,0% |

Por complexidade, na avaliação via servidor:

| Complexidade | Perguntas | Acertos | % |
|---|---|---|---|
| Iniciante | 20 | 20 | 100% |
| Intermediário | 20 | 20 | 100% |
| Avançado | 11 | 9 | 81,8% |

**Por que dois números.** São dois procedimentos distintos — prompt diferente, conjunto de perguntas
diferente, execução em pontos diferentes do sistema. A diferença não pode ser atribuída a uma causa
específica, e está registrada como limitação do trabalho. A leitura honesta: o resultado é sensível à
engenharia de prompt e ao conjunto de avaliação, e medir isso é parte do trabalho.

## Decisões técnicas

- **Temperatura baixa** para reduzir variabilidade na consulta gerada.
- **Consultas somente leitura**, com validação antes da execução.
- **Entrega no canal de mensagem** em vez de mais um painel: elimina a curva de adoção.
- **Avaliação reprodutível**: perguntas e gabarito em arquivo, resultado salvo a cada execução — inclusive
  os dois conjuntos que divergem.

## Limitações

- Base de demonstração, com esquema pequeno o suficiente para caber no prompt — não escala para um ERP real.
- Não houve medição de usabilidade nem de impacto organizacional.
- Áudio não é tratado.

## Próximos passos que eu faria

1. Validar a consulta com parser (bloquear DDL e consulta cara) antes de executar.
2. Transformar as perguntas de avaliação em suíte de regressão rodando em CI.
3. Recuperação de esquema por similaridade em vez de despejar o esquema inteiro no prompt.
4. Trace por pergunta para comparar prompts com evidência, não com opinião.

## Autor

Luan Cardoso Barros Galvão — [portfólio](https://luangalvaoxd.github.io) · luangalvao.data@gmail.com
