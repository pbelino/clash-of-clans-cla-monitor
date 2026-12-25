# Instruções para agentes de IA

Este arquivo vale para qualquer assistente (Claude, Codex, Copilot, Cursor, Gemini etc.).
O projeto **não depende de IA para funcionar**: tudo roda com `python monitor.py`.

## O que é

Monitor de um clã do Clash of Clans usando a API oficial da Supercell
(`https://api.clashofclans.com/v1`). Coleta dados, guarda histórico em JSON e gera
`RELATORIO.md` apontando quem descumpriu as regras do clã.

## Regras de ouro

- **Só biblioteca padrão do Python (3.10+).** Não adicione dependências (`requests`,
  `coc.py` etc.) nem `requirements.txt` sem o dono pedir.
- **Nada específico de clã no código.** Tag do clã, fuso e limites das regras ficam em
  `config.json`. Trocar de clã = trocar `clan_tag`.
- **Credenciais nunca no repositório.** Só via variáveis de ambiente / `.env` (ignorado)
  / Secrets do GitHub. Nunca imprima chave, e-mail ou senha em logs.
- **Não edite à mão** `dados/` nem `RELATORIO.md`: são gerados pela automação.
- Código e comentários em **português**, bem comentados (o dono está aprendendo Python
  e vem de C#/.NET).

## Estrutura

| Caminho | Papel |
|---|---|
| `monitor.py` | CLI: `tudo` (padrão), `coletar`, `relatorio`, `testar` |
| `cocmon/config.py` | Lê `config.json`, `.env` e variáveis de ambiente |
| `cocmon/api.py` | HTTP com `urllib`; login no portal e criação automática de chave por IP |
| `cocmon/coleta.py` | Busca na API e grava `dados/atual/` e `dados/historico/` |
| `cocmon/relatorio.py` | Lê `dados/` (offline) e gera `RELATORIO.md`, uma seção por regra |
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
| Inscrito na guerra sem atacar / só 1 ataque | Sim | `_secao_guerra_atual`, `_secao_ultima_guerra` |
| 1º ataque no espelho (mesma posição no mapa) | Sim | `_analisar_guerra` |
| Prazo do 1º ataque (12h) | Aproximado (checado a cada coleta; a API não dá hora do ataque) | `_secao_guerra_atual` |
| Ataques na Liga | Sim | `_secao_liga` |
| Raide: participar e usar todos os ataques | Sim | `_secao_raide` |
| Doações | Sim (por temporada) | `_secao_doacoes` |
| Inatividade | Aproximado (sem mudança em troféus/doações; a API não dá último login) | `_secao_inatividade` |
| Pontos dos Jogos do Clã | **Não** (a API não expõe) | — |
| 2º ataque conforme direcionamento | **Não** (direcionamento é combinado no chat) | — |
| Rushado | Ainda não (dá para fazer com `/players/{tag}`: heróis × CV) | — |

## Como adicionar uma regra nova

1. Se precisar de dado novo, busque e salve em `cocmon/coleta.py` (em `dados/atual/` ou
   `dados/historico/`).
2. Crie uma função `_secao_<nome>` em `cocmon/relatorio.py` que leia `dados/` e devolva Markdown.
3. Ponha o limite configurável em `config.json` → `regras` e o valor padrão em `REGRAS_PADRAO`.
4. Inclua a seção em `gerar_relatorio` e atualize a tabela acima.
5. Teste offline: `python monitor.py relatorio`.

## Formato das datas da API

`20261225T141500.000Z` (UTC). Use `_data_api()` para converter e `_fmt()` para exibir no fuso
do `config.json`. Tags levam `#`, que vira `%23` na URL (`ClienteCoc.tag_url`).
