# Instruções para agentes de IA

Este arquivo vale para qualquer assistente (Claude, Codex, Copilot, Cursor, Gemini etc.).
O projeto **não depende de IA para funcionar**: tudo roda com `python monitor.py`.

## O que é

Monitor de um clã do Clash of Clans usando a API oficial da Supercell
(`https://api.clashofclans.com/v1`). Coleta dados, guarda histórico em JSON e gera três
saídas apontando quem descumpriu as regras do clã:

- `RELATORIO.md`: tabelas, para ler no GitHub
- `WHATSAPP.txt`: texto no formato do WhatsApp (sem tabelas), para colar no grupo
- `docs/index.html`: painel publicado no GitHub Pages, com botão "Enviar" por bloco e "Cobrar"
  (por nome e "Cobrar todos") nos eventos ainda em andamento (`relatorio.gerar_cobrancas`)

## Regras de ouro

- **Só biblioteca padrão do Python (3.10+).** Não adicione dependências (`requests`,
  `coc.py` etc.) nem `requirements.txt` sem o dono pedir.
- **Nada específico de clã no código.** Tag do clã, fuso e limites das regras ficam em
  `config.json`. Trocar de clã = trocar `clan_tag`.
- **Credenciais nunca no repositório.** Só via variáveis de ambiente / `.env` (ignorado)
  / Secrets do GitHub. Nunca imprima chave, e-mail ou senha em logs.
- **Não edite à mão** `dados/`, `RELATORIO.md`, `WHATSAPP.txt` nem `docs/`: são gerados pela automação.
  O que a API não fornece fica em `manual/` e **é** editado à mão (ex.: `manual/jogos_do_cla.json`,
  preenchido a partir da tela do jogo; casar os nomes com as tags de `dados/atual/cla.json`).
- Código e comentários em **português**, bem comentados (o dono está aprendendo Python
  e vem de C#/.NET).

## Estrutura

| Caminho | Papel |
|---|---|
| `monitor.py` | CLI: `tudo` (padrão), `coletar`, `relatorio`, `testar` |
| `cocmon/config.py` | Lê `config.json`, `.env` e variáveis de ambiente |
| `cocmon/api.py` | HTTP com `urllib`; login no portal e criação automática de chave por IP |
| `cocmon/coleta.py` | Busca na API e grava `dados/atual/` e `dados/historico/` |
| `cocmon/analise.py` | Lê `dados/` (offline) e aplica as regras; devolve um dict usado por todas as saídas |
| `cocmon/relatorio.py` | Gera `RELATORIO.md` e `WHATSAPP.txt` a partir do dict da análise |
| `cocmon/painel.py` | Gera `docs/index.html` (HTML/CSS/JS num arquivo, sem bibliotecas) |
| `manual/` | Dados digitados à mão: pontos dos Jogos do Clã, lista da Liga colada do WhatsApp (`liga_inscritos.txt`) |
| `.github/workflows/monitor.yml` | Roda de hora em hora e comita os dados |

## Autenticação

1. `COC_API_TOKEN` definido → usa a chave direto (precisa bater com o IP da máquina).
2. Senão, `COC_EMAIL` + `COC_PASSWORD` → `cocmon/api.py::obter_chave_pelo_portal` entra em
   `developer.clashofclans.com`, descobre o IP pelo JWT temporário do login e
   reaproveita/cria uma chave chamada `nome_chave` (padrão `cla-monitor`) para esse IP,
   apagando as antigas com o mesmo nome. Chaves com outros nomes não são tocadas.

## O que a API cobre e o que não cobre

| Regra do clã | Automático? | Onde |
|---|---|---|
| Inscrito na guerra sem atacar / só 1 ataque | Sim | `_guerra_atual`, `_ultima_guerra` |
| 1º ataque no espelho (mesma posição no mapa) | Sim | `_membros_da_guerra` |
| Prazo do 1º ataque (12h) | Aproximado (checado a cada coleta; a API não dá hora do ataque) | `_guerra_atual` |
| Ataques na Liga | Sim | `_liga` |
| Inscrição da Liga × elenco, rodadas e sugestão de troca | Sim (lista manual + API) | `_liga_inscricao` |
| Raide: participar e usar todos os ataques | Sim, cobrado no último encerrado (*) | `_raides` |
| Doações | Sim (por temporada) | `_doacoes` |
| Inatividade | Aproximado (sem mudança em troféus/doações; a API não dá último login) | `_inatividade` |
| Pontos dos Jogos do Clã | Manual: `manual/jogos_do_cla.json` (a API não expõe) | `_jogos` |
| 2º ataque conforme direcionamento | **Não** (direcionamento é combinado no chat) | — |
| Rushado | Ainda não (dá para fazer com `/players/{tag}`: heróis × CV) | — |

Além das pendências por evento, `analise.py` monta uma **ficha por membro** da temporada
(mês atual no fuso do clã): faltas com peso (`regras.penalidades.pesos`), pontos e status
(`em_dia` / `atencao` / `risco`). Daí saem os **destaques** (estrelas, 3 estrelas acima da
posição, doadores, saque no Raide, medalhas bônus da Liga, fiéis) e as **sugestões para a
liderança** (promoção a Ancião, possíveis rushados via `/players/{tag}` coletado 1x por dia,
entradas e saídas). Como as faltas zeram todo mês, `registrar_situacao` grava em
`dados/historico/situacao/AAAA-MM.json` quem não estava em dia; `_historico_mensal` mostra quem
repete mês a mês. `_linhas_do_tempo` monta os últimos N eventos de cada tipo por membro (bolinhas
no painel) e `_recorrentes` lista quem faltou em vários deles, sem olhar o mês. Faltas repetidas
no mês são agrupadas por `_resumir_faltas` ("não participou do Raide 3x (07, 14 e 28/12)").
`registrar_jogos` arquiva os Jogos do Clã encerrados em `dados/historico/jogos/`. Critérios marcados com `penalidades.provisorio: true` aparecem como
provisórios no painel.

(*) Depois que o Raide acaba, a API deixa de mandar a lista `members`. A coleta guarda a
última lista vista com o Raide em andamento (`coleta.py`), e a análise só cobra um Raide
encerrado se essa lista existir.

## Como adicionar uma regra nova

1. Se precisar de dado novo, busque e salve em `cocmon/coleta.py` (em `dados/atual/` ou
   `dados/historico/`).
2. Crie uma função `_<nome>` em `cocmon/analise.py` que leia `dados/` e devolva dados (não texto),
   e inclua o resultado no dict de `analisar`.
3. Ponha o limite configurável em `config.json` → `regras` e o valor padrão em `REGRAS_PADRAO`.
4. Mostre o resultado nas três saídas: `gerar_markdown`, `gerar_whatsapp` (só se houver
   pendência) e `gerar_html`. Atualize a tabela acima.
5. Teste offline: `python monitor.py relatorio`.

## Formato das datas da API

`20261225T141500.000Z` (UTC). Use `data_api()` para converter e `fmt_data()` para exibir no fuso
do `config.json`. Tags levam `#`, que vira `%23` na URL (`ClienteCoc.tag_url`).
