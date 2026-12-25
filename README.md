# Monitor de clã — Clash of Clans

Acompanha um clã pela [API oficial da Supercell](https://developer.clashofclans.com) e gera o
[`RELATORIO.md`](RELATORIO.md) com quem está devendo ataque na guerra, na Liga, no Raide,
doações e possível inatividade.

- **Sem dependências:** só Python 3.10+ (biblioteca padrão).
- **Sem trocar chave:** o script cria a chave da API sozinho para o IP de onde está rodando.
- **Genérico:** trocar de clã é mudar uma linha no `config.json`. Não depende de nenhuma IA.

## Configuração (GitHub Actions)

1. Crie uma conta em [developer.clashofclans.com](https://developer.clashofclans.com).
   Não precisa criar chave.
2. No repositório: **Settings → Secrets and variables → Actions → New repository secret**
   - `COC_EMAIL`: e-mail da conta de desenvolvedor
   - `COC_PASSWORD`: senha dela
3. Ajuste `clan_tag` e as regras no [`config.json`](config.json).
4. Em **Actions → Monitor do clã → Run workflow**, rode a primeira vez.
   Depois ele roda sozinho de hora em hora e salva tudo no próprio repositório.

## Rodando no seu PC

```bash
cp .env.example .env      # preencha COC_EMAIL e COC_PASSWORD
python monitor.py testar  # confere login e clã
python monitor.py         # coleta + relatório
```

Comandos: `coletar` (só API), `relatorio` (só gera o Markdown com os dados salvos), `testar`.

## Configuração do clã (`config.json`)

| Campo | O que é |
|---|---|
| `clan_tag` | Tag do clã (pode ser sobrescrita pela variável `CLAN_TAG`) |
| `fuso_horario_utc` | Fuso para exibir horários (Brasília = `-3`) |
| `nome_chave` | Nome das chaves que o script cria no portal |
| `regras.guerra_prazo_primeiro_ataque_horas` | Prazo para o 1º ataque na guerra |
| `regras.doacao_alerta_recebeu_acima` / `doacao_alerta_doou_abaixo` | Quando alertar quem só recebe |
| `regras.dias_inatividade` | Dias sem mudança para marcar como possível inativo |

O registro de guerra do clã precisa estar **público** (configurações do clã no jogo).

## Limitações da API

- Não informa **pontos dos Jogos do Clã** nem **último login** (inatividade é estimada).
- Não informa a **hora** de cada ataque: o prazo de 12h é checado a cada coleta.
- É só leitura: não envia mensagens nem altera nada no jogo.

## Estrutura

```
monitor.py            CLI
cocmon/               código (config, api, coleta, relatório)
config.json           tag do clã e regras
dados/                gerado: foto atual + histórico em JSON
RELATORIO.md          gerado
AGENTS.md             instruções para qualquer IA que for mexer no projeto
```
