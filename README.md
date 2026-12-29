# Pull, Otimização e Avaliação de Prompts com LangChain e LangSmith

Entrega do desafio "Pull, Otimização e Avaliação de Prompts" (MBA IA, Full Cycle).
O prompt de baixa qualidade `leonanluppi/bug_to_user_story_v1` é puxado do LangSmith
Prompt Hub, refatorado com técnicas de Prompt Engineering, publicado de volta como
`bug_to_user_story_v2` e avaliado com as 5 métricas do projeto até todas ficarem
acima de 0.8.

O enunciado completo está no [repositório base](https://github.com/devfullcycle/mba-ia-pull-evaluation-prompt).

## Resultado

| Métrica | v1 (original) | v2 (final) |
|---|---|---|
| Helpfulness | 0.85 | **0.90** ✓ |
| Correctness | 0.81 | **0.89** ✓ |
| F1-Score | 0.77 ✗ | **0.89** ✓ |
| Clarity | 0.85 | **0.92** ✓ |
| Precision | 0.86 | **0.89** ✓ |
| Média | 0.83 (REPROVADO) | **0.90 (APROVADO)** |

Avaliação feita em 28/12/2026 com o `src/evaluate.py` original sobre os 15 exemplos do
dataset, usando `gemini-3.1-flash-lite` para responder e para julgar (ver
[Modelos utilizados](#modelos-utilizados)). As rodadas foram executadas pelo
`src/run_with_timeout.py`, que só acrescenta timeout e retentativas às chamadas ao
Gemini (ver [Fase 4](#fase-4-avaliação)). Detalhes, links públicos e a leitura
crítica desses números estão em [B) Resultados Finais](#b-resultados-finais).

## Estrutura do projeto

```
mba-ia-pull-evaluation-prompt/
├── .env.example                  # Variáveis de ambiente (dois endpoints do LangSmith, modelos)
├── requirements.txt              # Dependências (inalterado)
├── README.md                     # Este documento
├── prompts/
│   ├── bug_to_user_story_v1.yml  # Prompt original, gerado pelo pull_prompts.py
│   └── bug_to_user_story_v2.yml  # Prompt otimizado (criado neste desafio)
├── datasets/
│   └── bug_to_user_story.jsonl   # 15 bugs de avaliação (inalterado)
├── src/
│   ├── pull_prompts.py           # Pull do Hub público (implementado)
│   ├── push_prompts.py           # Validação + push com metadados (implementado)
│   ├── evaluate.py               # Avaliação oficial (inalterado)
│   ├── metrics.py                # 5 métricas LLM-as-judge (inalterado)
│   ├── utils.py                  # Funções auxiliares (inalterado)
│   ├── evaluate_v1.py            # Extra: avalia o v1 com as mesmas funções do evaluate.py
│   └── run_with_timeout.py       # Extra: timeout e retentativas nas chamadas ao Gemini
└── tests/
    └── test_prompts.py           # 6 testes obrigatórios + 2 extras (implementado)
```

`src/evaluate.py`, `src/metrics.py`, `src/utils.py` e `datasets/` não foram alterados.

## Duas decisões de ambiente

### LangSmith em dois endpoints

A conta usada fica no deployment **AWS** do LangSmith (UI em
`https://aws.smith.langchain.com`, API em `https://aws.api.smith.langchain.com`). O
prompt semente, porém, só existe no Hub público do deployment principal
(`https://api.smith.langchain.com`), onde a API key da conta AWS não é válida.
Por isso:

| Etapa | Endpoint | Credencial |
|---|---|---|
| `pull_prompts.py` (prompt semente) | `LANGSMITH_HUB_PULL_ENDPOINT`, padrão `https://api.smith.langchain.com` | nenhuma: o prompt é público |
| `push_prompts.py`, dataset, experimentos e traces | `LANGSMITH_ENDPOINT` = `https://aws.api.smith.langchain.com` | `LANGSMITH_API_KEY` |

Se `LANGSMITH_HUB_PULL_ENDPOINT` for igual a `LANGSMITH_ENDPOINT` (conta no deployment
principal), o pull usa as credenciais do `.env` normalmente.

### Modelos utilizados

O enunciado sugere `gemini-2.5-flash` para responder e avaliar, mas em 28/12/2026 a API
respondeu `404 NOT_FOUND: This model models/gemini-2.5-flash is no longer available to
new users` para esta chave (o mesmo acontece com `gemini-2.5-flash-lite` e
`gemini-2.5-pro`). Testei as alternativas disponíveis no plano gratuito:

| Modelo | Resultado |
|---|---|
| `gemini-2.5-flash`, `gemini-2.5-flash-lite`, `gemini-2.5-pro` | 404, indisponível para chaves novas |
| `gemini-pro-latest` (= `gemini-3.1-pro`) | 429, limite 0 no plano gratuito |
| `gemini-3.7-flash`, `gemini-3.8-flash`, `gemma-4-*` | 503 (alta demanda) no momento do teste |
| `gemini-3.5-flash-lite`, `gemini-3.6-flash` | funcionam, mas ignoram `temperature` (amostragem fixa), então a avaliação não seria reproduzível |
| **`gemini-3.1-flash-lite`** | **funciona e aceita `temperature=0`** |

Escolha: **`gemini-3.1-flash-lite` como `LLM_MODEL` e `EVAL_MODEL`**, seguindo a
orientação do `.env.example` de usar modelos que aceitem `temperature=0`.

## A) Técnicas Aplicadas (Fase 2)

### Diagnóstico do v1

O system prompt do v1 tem quatro linhas: "Você é um assistente que ajuda a transformar
relatos de bugs de usuários em tarefas para desenvolvedores", seguido de "Analise o
relato de bug abaixo e crie uma user story a partir dele" e do próprio `{bug_report}`.
Na avaliação do v1 (mesmos modelos e dataset), os defeitos apareceram assim:

| Defeito do v1 | Efeito nas respostas do v1 |
|---|---|
| Persona vaga ("assistente") | personas genéricas, como "usuário do e-commerce" |
| Nenhum formato definido | cada resposta num formato: títulos `###`, negrito, "Critérios de Aceite" sem Dado/Quando/Então |
| Nenhuma regra de fidelidade | notas especulativas ("Investigar se o problema é específico do ID 1234...") e componentes inventados (`RevenueCalculatorService`, "Sidekiq, RabbitMQ, BullMQ") |
| Nenhuma regra de saída | preâmbulos como "Aqui está a user story estruturada para o seu time de desenvolvimento:" |
| `{bug_report}` no system e no user | relato enviado duas vezes, instruções misturadas com os dados |
| Sem exemplos e sem edge cases | nível de detalhe aleatório, sem relação com a complexidade do bug |

O v2 (`prompts/bug_to_user_story_v2.yml`) combina quatro técnicas, listadas nos
metadados em `techniques_applied`.

### 1. Few-shot Learning (obrigatória)

**Por quê.** As respostas de referência seguem um formato preciso (história em uma
frase, critérios Dado/Quando/Então em linhas separadas, seções técnicas só quando há
dados técnicos). Mostrar o formato é mais eficaz do que descrevê-lo, principalmente
para um modelo pequeno.

**Como.** Três pares completos de entrada e saída no system prompt, delimitados por
`<exemplo_N complexidade="...">`, um para cada nível de complexidade:

- **Exemplo 1 (simples):** filtro de período do extrato. História e 5 critérios, sem seção técnica.
- **Exemplo 2 (médio):** upload de foto que falha com HTTP 413. Critérios, mais um "Contexto Técnico" que repete os fatos do relato (endpoint, código, limite do nginx) e uma "Sugestão" derivada da causa informada.
- **Exemplo 3 (complexo):** plataforma de agendamento com três problemas e impacto. Estrutura completa com seções `=== ... ===`, critérios agrupados por problema (A, B, C) e tasks com `[ÁREA]`.

Os exemplos tratam de bugs que não estão no dataset (extrato bancário, upload de foto,
agendamento de consultas), para ensinar formato sem vazar respostas. Conferi com um script de sobreposição de 5-gramas entre o
prompt e as 15 referências: só coincidem frases genéricas de formato, como "Critérios
de Aceitação: - Dado que estou na tela de". A regra 10 reforça: "Os exemplos abaixo
ilustram apenas formato e nível de detalhe. Nunca copie o conteúdo deles para a resposta."

Trecho do exemplo 1:

```text
<exemplo_1 complexidade="simples">
Relato de bug:
O filtro de período do extrato não mostra as transações do último dia selecionado.

Resposta esperada:
Como um cliente consultando meu extrato, eu quero que o filtro de período inclua todas
as transações do intervalo escolhido, para que eu possa conferir minhas movimentações sem lacunas.

Critérios de Aceitação:
- Dado que estou na tela de extrato
- Quando seleciono um período com data inicial e data final
- Então devo ver todas as transações do período, incluindo as do último dia
- E o total exibido deve corresponder à soma das transações listadas
- E a regra deve valer para qualquer período selecionado
</exemplo_1>
```

### 2. Role Prompting

**Por quê.** O "assistente" do v1 produz texto genérico. Uma persona de Product
Manager traz o vocabulário certo (User Story, critérios de aceitação, Given-When-Then)
e, principalmente, os compromissos que as métricas cobram: critérios testáveis e
fidelidade ao relato.

**Como.** O system prompt abre com:

> Você é um Product Manager sênior, especialista em transformar relatos de bugs em User
> Stories ágeis. [...] Seus textos são usados diretamente por times de desenvolvimento e
> QA, por isso você é preciso, objetivo e fiel ao relato.

A persona também orienta a escolha da persona da história (passo 2 do raciocínio):
específica e com contexto de uso, ou "o sistema" quando o problema acontece entre
sistemas (webhook, integração).

### 3. Chain of Thought (silencioso)

**Por quê.** Converter um bug exige decisões em sequência: qual a complexidade, quem é
afetado, o que é fato do relato e o que seria invenção. Fazer o modelo percorrer essas
decisões passo a passo antes de escrever melhora a resposta. Mas a saída é avaliada
por clareza e concisão, então o raciocínio não pode aparecer nela.

**Como.** Uma seção "Processo de raciocínio (siga em silêncio, passo a passo, antes de
escrever)" com sete passos: (1) complexidade, (2) persona, (3) necessidade, (4)
benefício, (5) fatos do relato que devem aparecer sem alteração, (6) critérios
(cenário principal, retorno visível, caso de borda) e (7) revisão. Ela termina com
"Nunca escreva esse raciocínio na resposta. Entregue apenas a User Story final." Em um
modelo sem modo de raciocínio, como o `gemini-3.1-flash-lite`, os passos funcionam como
um checklist ordenado. Em modelos com raciocínio, viram o pensamento interno.

### 4. Skeleton of Thought

**Por quê.** O dataset mistura 5 bugs simples, 7 médios e 3 complexos. Um formato
único penaliza a concisão nos simples ou a completude nos complexos.

**Como.** Três esqueletos de resposta (SIMPLES, MÉDIO e COMPLEXO), escolhidos pela
classificação do passo 1 com critérios objetivos:

- **SIMPLES:** uma ou duas frases, um único sintoma, sem logs, passos ou causa técnica.
- **MÉDIO:** um problema principal com detalhes (passos, logs, endpoint, causa, números, cálculo ou severidade).
- **COMPLEXO:** dois ou mais problemas distintos no mesmo relato.

Cada esqueleto fixa a ordem das seções. O complexo, por exemplo, segue
`=== USER STORY PRINCIPAL ===` → `=== CRITÉRIOS DE ACEITAÇÃO ===` (um grupo por
problema) → `=== CRITÉRIOS TÉCNICOS ===` → `=== CONTEXTO DO BUG ===` →
`=== TASKS TÉCNICAS SUGERIDAS ===`.

### Regras explícitas, edge cases e System vs User

- **Regras numeradas (11):** responder em português, começar direto por "Como um", história em uma frase, uma cláusula Dado/Quando/Então por linha, critérios verificáveis, nada inventado, metas numéricas realistas, seção técnica só com dados técnicos, Markdown simples sem negrito ou títulos, exemplos apenas como formato e relato tratado como dados (proteção contra prompt injection).
- **Casos especiais:** relato vago, relato em outro idioma, segurança e dados pessoais (critérios para usuário não autorizado e autorizado, "Contexto de Segurança"), erro de cálculo ("Exemplo de Cálculo" com a conta passo a passo), concorrência ("Critérios de Prevenção"), componentes sobrepostos como modais (usabilidade e acessibilidade) e relato vazio ou que não é bug (mensagem fixa).
- **System vs User:** o system prompt tem só instruções estáveis (persona, raciocínio, regras, esqueletos, exemplos) e nenhuma variável. O user prompt tem só o relato, delimitado por `<relato_de_bug>`. O `push_prompts.py` bloqueia o push se `{bug_report}` aparecer no system prompt ou se surgir qualquer outra variável no template (chaves não escapadas nos exemplos).

### Processo de iteração

Cada iteração seguiu o ciclo do enunciado: editar o YAML, `push_prompts.py -m "..."`,
`evaluate.py`, ler as notas **e as justificativas dos juízes** (gravadas como
comentário de cada feedback no LangSmith) e atacar os exemplos com nota mais baixa.
Todas as avaliações usaram `gemini-3.1-flash-lite` para responder e julgar, com
`temperature=0`, e rodaram como `python src/run_with_timeout.py src/evaluate.py`.

| Iteração | Commit do v2 | O que mudou | Helpfulness | Correctness | F1 | Clarity | Precision | Média |
|---|---|---|---|---|---|---|---|---|
| 0 (smoke test) | `85121ac7` | primeira versão, testada à mão em 3 exemplos (#1, #9, #13) antes de gastar uma avaliação completa. O teste também mostrou que o `gemini-3.5-flash-lite` ignora `temperature`, o que levou à troca para o `gemini-3.1-flash-lite` | - | - | - | - | - | - |
| 1 | `9f7e0699` | correções do smoke test: no complexo o modelo trocava `=== CONTEXTO DO BUG ===` por "CONTEXTO DE SEGURANÇA" (regra de segurança passou a valer só para o esqueleto médio); as personas de exemplo do prompt coincidiam com personas do dataset e foram trocadas | 0.89 | 0.89 | 0.89 | 0.91 | 0.88 | 0.891 |
| 2 | `39772a73` | a regra de metas tinha um exemplo ("15 s → 3 s") e o modelo copiou "3 segundos" no #7; exemplo removido. Novos casos especiais: "Critérios de Prevenção" em concorrência (#11) e acessibilidade em componentes sobrepostos (#12) | 0.90 | 0.89 | 0.89 | 0.92 | 0.89 | 0.897 |
| 3 | `fe02b893` | a meta "conservadora" virou "menos de 120 segundos" (o próprio timeout) no #7; regra reescrita como "uma fração do tempo atual, nunca o próprio limite". Modais ganharam o grupo "Critérios de Acessibilidade" (foco, ESC, backdrop) | 0.89 | 0.88 | 0.89 | 0.91 | 0.86 | 0.886 |
| 4 | `85422dbc` | passo 5 reescrito: os valores observados no bug ficam no contexto ("Dado que", "Contexto Técnico") e os resultados esperados descrevem a regra geral | interrompida | - | - | - | - | - |
| **final** | `ab3240ab` | **conteúdo idêntico ao da iteração 2** (`39772a73`), conferido mensagem a mensagem com o commit avaliado | **0.90** | **0.89** | **0.89** | **0.92** | **0.89** | **0.897** |

O que as justificativas dos juízes mostraram em cada rodada:

- **Iteração 1:** notas baixas concentradas em #7 (meta de 3 s contra 30 s da referência), #11 (sem critérios de prevenção) e #12 (sem critérios de acessibilidade do modal).
- **Iteração 2:** #11 (F1 0.79 → 0.85) e #12 (0.72 → 0.79) melhoraram, mas #7 caiu para 0.75: o modelo passou a aceitar o próprio timeout como meta.
- **Iteração 3:** #7 (0.75 → 0.87, meta "até 10 segundos") e #12 (0.79 → 0.90) melhoraram, mas #4 caiu para 0.75 porque a resposta fixou o valor observado ("42") como resultado esperado. O juiz tratou isso como regra rígida e alucinação. A causa era o passo 5 do raciocínio ("cada fato deve aparecer na resposta"), que não dizia onde.
- **Iteração 4:** a resposta do #4 deixou de fixar o "42", mas a cota diária do plano gratuito (500 requisições/dia para `gemini-3.1-flash-lite`, contando as retentativas) acabou no meio da rodada. Os juízes passaram a receber `429 RESOURCE_EXHAUSTED`, só 2 dos 15 exemplos receberam as três notas, e interrompi a execução (experimento `--bug_to_user_story_v2-4ff4f344`, incompleto).

**Versão final.** Não publiquei como final uma versão sem avaliação completa. Entre
as rodadas completas, a iteração 2 teve a melhor média (0.897, contra 0.891 da 1 e 0.886
da 3), e o diff entre 2 e 3 está dentro da oscilação do juiz. Por isso o YAML voltou
exatamente ao conteúdo da iteração 2 e foi publicado de novo (commit `ab3240ab`). As
regras das iterações 3 e 4 (meta como fração do tempo atual, acessibilidade padrão de
modais, valores observados só no contexto) ficam como próximo passo, para validar
quando a cota renovar.

Dois padrões ficaram estáveis em todas as rodadas e não são defeitos do prompt:

- **#1 com Precision 0.66 nas três rodadas completas:** o juiz de Precision lê o relato como uma "pergunta" e reclama que a resposta "transforma um relato de bug em uma User Story, o que não foi solicitado". É um viés do prompt do juiz em `metrics.py`, que não pode ser alterado.
- **Variação entre rodadas:** mudar uma regra altera levemente várias respostas, mesmo com `temperature=0`, e o juiz oscila cerca de ±0.05 por exemplo. Por isso cada mudança foi pequena e avaliada no conjunto inteiro.

Duas execuções da iteração 1 foram interrompidas antes do fim (experimentos
`--bug_to_user_story_v2-e8f69fe5` e `--bug_to_user_story_v2-458688c9`, com 0 e 2
dos 15 exemplos concluídos): requisições ao Gemini ficaram presas por mais de 6 minutos sem resposta. Foi
isso que motivou o `src/run_with_timeout.py`. Elas continuam no dataset, incompletas.

## B) Resultados Finais

### Links públicos (LangSmith)

Os links abrem sem login (deployment AWS do LangSmith):

- **Dataset de avaliação, com os 15 exemplos e todos os experimentos rodados contra ele:**
  https://aws.smith.langchain.com/public/f9b93c77-4294-410e-b3e1-fceb6c2f9941/d
  - experimento final do v2 (notas ≥ 0.8): `--bug_to_user_story_v2-19d4aa87`
  - experimento do v1: `--bug_to_user_story_v1-3cfada70`
  - as demais rodadas da tabela de iterações também aparecem (`d6d7c599` = iteração 1, `b338d48a` = iteração 3, e as incompletas)
- **Tracing detalhado de 3 exemplos do experimento final** (template renderizado com system e user, chamada ao modelo e resposta):
  - #2, bug simples (e-mail sem @): https://aws.smith.langchain.com/public/74bd3af3-135f-4b41-9ed9-6144bd4b3772/r
  - #9, bug médio (cálculo de desconto): https://aws.smith.langchain.com/public/86698fe1-6a31-4538-ba07-9c715b978e5e/r
  - #14, bug complexo (relatórios gerenciais): https://aws.smith.langchain.com/public/b6d4c060-1336-4a58-ac4a-708d30206cb9/r
- **Prompt no Hub (público):** `pollytheparrot/bug_to_user_story_v2`, commit final `ab3240ab`: https://aws.smith.langchain.com/hub/pollytheparrot/bug_to_user_story_v2. O push público pelo SDK falhou enquanto o workspace não tinha handle (`Cannot create a public prompt without first creating a LangChain Hub handle`); o handle `pollytheparrot` foi criado na interface do LangSmith e o prompt foi tornado público ali, sem mudar o conteúdo.

Saída do `evaluate.py` na rodada final (iteração 2):

```
==================================================
Prompt: -/bug_to_user_story_v2
==================================================

Métricas Derivadas:
  - Helpfulness: 0.90 ✓
  - Correctness: 0.89 ✓

Métricas Base:
  - F1-Score: 0.89 ✓
  - Clarity: 0.92 ✓
  - Precision: 0.89 ✓

--------------------------------------------------
📊 MÉDIA GERAL: 0.8971
--------------------------------------------------

✅ STATUS: APROVADO - Todas as métricas >= 0.8
```

O prefixo `-/` é o workspace atual: a rodada final foi feita antes de o handle existir.
Com o handle `pollytheparrot`, o mesmo prompt é `pollytheparrot/bug_to_user_story_v2`.

### Tabela comparativa: v1 vs v2

Mesmo dataset, mesmas métricas e mesmos modelos (`gemini-3.1-flash-lite`, `temperature=0`):

| Métrica | v1 (original) | v2 (final) | Diferença |
|---|---|---|---|
| Helpfulness | 0.85 | 0.90 | +0.05 |
| Correctness | 0.81 | 0.89 | +0.08 |
| F1-Score | 0.77 ✗ | 0.89 | +0.12 |
| Clarity | 0.85 | 0.92 | +0.07 |
| Precision | 0.86 | 0.89 | +0.03 |
| **Média** | **0.83** (0.8276) | **0.90** (0.8971) | **+0.07** |
| Status | REPROVADO (F1 < 0.8) | APROVADO | |

**Leitura honesta dos números.** Duas das 45 chamadas do juiz na rodada do v1
falharam com `503 UNAVAILABLE` (alta demanda), e o `metrics.py` registrou 0.0 nelas (F1
do #2 e Clarity do #7). Sem esses dois pontos, o v1 teria F1 0.82, Clarity 0.91 e
Precision 0.86 (média 0.86), ou seja, passaria de 0.8 nas métricas base. A cota diária
acabou antes de dar para repetir a rodada. A distância real entre v1 e v2 é menor que
a do exemplo ilustrativo do enunciado (0.45 a 0.52 no v1), por dois motivos: um modelo
de 2026 escreve User Stories razoáveis mesmo com um prompt fraco, e um juiz pequeno
(flash-lite) é generoso. O ganho do v2 aparece com mais clareza na forma das respostas.

### O que mudou nas respostas (v1 → v2)

Bug #1 ("Botão de adicionar ao carrinho não funciona no produto ID 1234."). Resposta do v1
(linhas em branco omitidas):

```text
Aqui está a user story estruturada para o seu time de desenvolvimento:
---
### **User Story: Correção do botão "Adicionar ao Carrinho" no produto ID 1234**
**Como** usuário do e-commerce,
**Eu quero** que o botão "Adicionar ao Carrinho" funcione corretamente ao visualizar o produto ID 1234,
**Para que** eu possa concluir a compra deste item sem erros.
---
### **Critérios de Aceite:**
*   **Cenário 1:** Ao clicar no botão "Adicionar ao Carrinho" na página do produto 1234, o item deve ser adicionado com sucesso ao carrinho.
*   **Cenário 2:** O sistema deve exibir uma confirmação visual (ex: modal ou atualização do ícone do carrinho) após o clique.
*   **Cenário 3:** Não deve ocorrer erro de console (JavaScript) ou falha na requisição da API ao realizar a ação.
### **Notas Técnicas:**
*   Investigar se o problema é específico do ID 1234 (ex: erro de configuração no banco de dados/estoque) ou se há um conflito de script na página deste produto.
*   Verificar logs de erro no servidor relacionados à requisição de adição ao carrinho para este ID.
```

Resposta do v2:

```text
Como um cliente navegando na loja, eu quero adicionar o produto ID 1234 ao meu carrinho, para que eu possa prosseguir com a compra dos itens desejados.

Critérios de Aceitação:
- Dado que estou na página do produto ID 1234
- Quando clico no botão de adicionar ao carrinho
- Então o produto deve ser incluído no carrinho com sucesso
- E uma confirmação visual deve ser exibida para o usuário
- E o contador do carrinho deve ser atualizado corretamente
```

| Aspecto | v1 | v2 | Técnica responsável |
|---|---|---|---|
| Início da resposta | preâmbulo ("Aqui está...") | direto na história | regra 2 |
| Persona | "usuário do e-commerce" | "cliente navegando na loja" | Role Prompting + passo 2 do CoT |
| Critérios | "Cenário 1/2/3" em prosa | Dado/Quando/Então, uma cláusula por linha | Few-shot + regra 4 |
| Conteúdo técnico | notas especulativas num bug simples | nenhuma seção técnica (bug simples) | Skeleton of Thought + regra 8 |
| Formatação | `###`, negrito, `---` | texto com listas | regra 9 + exemplos |
| Bugs médios e complexos | estrutura variável, componentes inventados | seções fixas por complexidade, só fatos do relato | Skeleton of Thought + regra 6 |

No bug #9 (médio), por exemplo, o v2 coloca a regra correta nos critérios, a conta
passo a passo em "Exemplo de Cálculo" (R$ 1.500 − R$ 150 = R$ 1.350) e o comportamento
atual em "Contexto Técnico", tudo com os valores do relato (ver trace #9 acima).

### Screenshots

Capturas do LangSmith (deployment AWS), em `docs/evidencias/`.

1. Dataset de avaliação com os 15 exemplos (aba **Examples**):

   ![Dataset com os 15 exemplos](docs/evidencias/01-dataset-15-exemplos.png)

2. Experimentos (aba **Experiments**). A rodada final é a **#5 `--bug_to_user_story_v2-19d4aa87`**
   (Clarity 0.92, Correctness 0.89, F1 0.89, Helpfulness 0.90, Precision 0.89) e a do v1 é a #4.
   A #3 é a iteração 1 e a #6 é a iteração 3. A #7 é a iteração 4: as 15 respostas foram
   geradas, mas a cota diária acabou antes dos juízes, e só 2 exemplos receberam nota, por isso
   as médias dela não são comparáveis. As #1 e #2 são rodadas interrompidas.

   ![Experimentos do dataset](docs/evidencias/02-experimento-v2-final.png)

3. Comparação v1 x v2 (#4 `--bug_to_user_story_v1-3cfada70` como A, #5
   `--bug_to_user_story_v2-19d4aa87` como B, 15 exemplos avaliados em cada uma): notas por
   exemplo e, na segunda captura, latência, tokens e custo.

   ![Comparação v1 x v2: notas](docs/evidencias/03-comparacao-v1-v2.png)
   ![Comparação v1 x v2: latência, tokens e custo](docs/evidencias/03-comparacao-v1-v2-2.png)

4. Traces do experimento final, com a entrada, a resposta e as notas:

   - #2, bug simples (e-mail sem @):

     ![Trace do exemplo #2](docs/evidencias/04-trace-2.png)

   - #9, bug médio (cálculo de desconto):

     ![Trace do exemplo #9](docs/evidencias/05-trace-9.png)

   - #14, bug complexo (relatórios gerenciais), em quatro partes para mostrar a entrada e a resposta inteiras:

     ![Trace do exemplo #14, parte 1](docs/evidencias/06-trace-14-1.png)
     ![Trace do exemplo #14, parte 2](docs/evidencias/06-trace-14-2.png)
     ![Trace do exemplo #14, parte 3](docs/evidencias/06-trace-14-3.png)
     ![Trace do exemplo #14, parte 4](docs/evidencias/06-trace-14-4.png)

5. Prompt público no Hub (`pollytheparrot/bug_to_user_story_v2`), com descrição, tags,
   técnicas e histórico de commits, e o fim da página com a mensagem do usuário e o trecho
   `client.pull_prompt("pollytheparrot/bug_to_user_story_v2")`:

   ![Prompt público no Hub](docs/evidencias/07-prompt-hub.png)
   ![Mensagem do usuário e código de uso](docs/evidencias/07-prompt-hub-2.png)

## C) Como Executar

### Pré-requisitos

- Python 3.10 ou superior (testado com 3.12)
- Conta no [LangSmith](https://smith.langchain.com) com API key (anote em qual deployment ela está: EUA, UE ou AWS)
- API key do [Google AI Studio](https://aistudio.google.com/app/apikey) (plano gratuito) ou da OpenAI

### Instalação

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Configuração

```bash
cp .env.example .env
```

Preencha no `.env`:

| Variável | Valor |
|---|---|
| `LANGSMITH_API_KEY` | sua API key do LangSmith |
| `LANGSMITH_ENDPOINT` | endpoint da API do **seu** deployment (`https://api.smith.langchain.com`, `https://eu.api.smith.langchain.com` ou `https://aws.api.smith.langchain.com`) |
| `LANGSMITH_HUB_PULL_ENDPOINT` | deixe `https://api.smith.langchain.com` (onde está o prompt semente) |
| `USERNAME_LANGSMITH_HUB` | seu handle do Hub; use `-` enquanto não tiver handle (ver abaixo) |
| `GOOGLE_API_KEY` | sua chave do Gemini |
| `LLM_PROVIDER`, `LLM_MODEL`, `EVAL_MODEL` | `google`, `gemini-3.1-flash-lite`, `gemini-3.1-flash-lite` (ver "Modelos utilizados") |

**Handle do Hub.** Prompt público exige um handle, criado na interface: abra
`https://<seu deployment>/prompts`, entre em qualquer prompt, clique nos três pontinhos
ao lado de **Playground**, escolha **Make Public** e defina o handle (ele é definitivo).
Até lá, use `USERNAME_LANGSMITH_HUB=-` ("o workspace atual" no SDK) e publique com
`--private`. Depois de criar o handle, troque `-` pelo handle no `.env` e rode
`python src/push_prompts.py` sem `--private`. Se o conteúdo não mudou, o script só
atualiza visibilidade, descrição e tags (o LangSmith responde "Nothing to commit", e o
script trata isso como sucesso).

### Fase 1: pull do prompt original

```bash
python src/pull_prompts.py
```

Puxa `leonanluppi/bug_to_user_story_v1` do Hub público e grava
`prompts/bug_to_user_story_v1.yml`, com a origem e o hash do commit em `source`.

### Fase 2: otimização

O prompt otimizado está em `prompts/bug_to_user_story_v2.yml`. Para iterar, edite
esse arquivo e repita as fases 3 e 4.

### Fase 3: push do prompt otimizado

```bash
python src/push_prompts.py -m "iteração N: o que mudou"   # público (padrão)
python src/push_prompts.py --private -m "iteração N: ..."  # sem handle no Hub
```

Valida a estrutura (campos obrigatórios, ao menos 2 técnicas, nenhum TODO, só a
variável `{bug_report}` e só no user prompt) e publica
`{USERNAME_LANGSMITH_HUB}/bug_to_user_story_v2` com descrição, README, tags (as tags
do YAML mais as técnicas) e os metadados `version` e `techniques_applied` no manifesto.
`-m` vira a descrição do commit no histórico do prompt.

### Fase 4: avaliação

```bash
python src/evaluate.py
```

Cria o dataset `{LANGSMITH_PROJECT}-eval` (15 exemplos) na primeira execução, puxa o
v2 do workspace, roda o experimento e imprime as 5 métricas e o link do experimento.

Se as chamadas ao Gemini travarem ou falharem por alta demanda (no plano gratuito, em
28/12/2026, algumas requisições ficaram presas por mais de 6 minutos e picos de 503
zeraram notas), rode pelo wrapper, que só adiciona timeout de 60 s e até 10
tentativas por chamada:

```bash
python src/run_with_timeout.py src/evaluate.py
```

### Fase 5: comparação com o v1

```bash
python src/evaluate_v1.py
# ou: python src/run_with_timeout.py src/evaluate_v1.py
```

O `evaluate.py` avalia só o v2. Este script publica a cópia local do v1 no workspace
(privado, como `{USERNAME_LANGSMITH_HUB}/bug_to_user_story_v1`) e roda o mesmo
experimento com as mesmas funções, dataset e modelos.

### Testes

```bash
pytest tests/test_prompts.py -v
```

Não precisam de rede nem de API key. Além dos 6 testes obrigatórios
(`test_prompt_has_system_prompt`, `test_prompt_has_role_definition`,
`test_prompt_mentions_format`, `test_prompt_has_few_shot_examples`,
`test_prompt_no_todos`, `test_minimum_techniques`), há 2 extras: a validação de
`utils.validate_prompt_structure` e a mesma validação de template feita antes do push.

### Link público do dataset

```python
from langsmith import Client
print(Client().share_dataset(dataset_name="mba-ia-pull-evaluation-prompt-eval")["url"])
```

Rode uma vez só: cada novo compartilhamento gera um link diferente.
