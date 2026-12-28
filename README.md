# Monitor de clã — Clash of Clans

Acompanha um clã pela [API oficial da Supercell](https://developer.clashofclans.com) e mostra
quem está devendo ataque na guerra, na Liga, no Raide, doações e possível inatividade em:

- **[Painel](https://pbelino.github.io/clash-of-clans-cla-monitor/)** (GitHub Pages), com botão para enviar no WhatsApp o resumo geral ou cada bloco separado
- [`WHATSAPP.txt`](WHATSAPP.txt): a mesma mensagem, para copiar e colar no grupo
- [`RELATORIO.md`](RELATORIO.md): versão com tabelas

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
5. Painel: **Settings → Pages → Build and deployment → Source: Deploy from a branch**,
   branch `main`, pasta `/docs`. No plano gratuito o repositório precisa ser público.

## Rodando no seu PC

```bash
cp .env.example .env      # preencha COC_EMAIL e COC_PASSWORD
python monitor.py testar  # confere login e clã
python monitor.py         # coleta + relatório
```

Comandos: `coletar` (só API), `relatorio` (só gera as saídas com os dados salvos), `testar`.

## Configuração do clã (`config.json`)

| Campo | O que é |
|---|---|
| `clan_tag` | Tag do clã (pode ser sobrescrita pela variável `CLAN_TAG`) |
| `fuso_horario_utc` | Fuso para exibir horários (Brasília = `-3`) |
| `nome_chave` | Nome das chaves que o script cria no portal |
| `url_atualizar` | Link do botão "Atualizar dados agora" (página do workflow) |
| `regras.jogos_meta_pontos` | Meta de pontos nos Jogos do Clã |
| `regras.guerra_prazo_primeiro_ataque_horas` | Prazo para o 1º ataque na guerra |
| `regras.doacao_alerta_recebeu_acima` / `doacao_alerta_doou_abaixo` | Quando alertar quem só recebe |
| `regras.dias_inatividade` | Dias sem mudança para marcar como possível inativo |
| `regras.destaques_quantidade` | Quantos nomes em cada destaque |
| `regras.promocao_dias_minimos_no_cla` | Dias no clã para sugerir promoção a Ancião |
| `regras.rushado_percentual_herois` | % da média de heróis do mesmo CV abaixo do qual sugere "possível rushado" |
| `regras.penalidades` | Peso de cada tipo de falta (0 = só aviso) e a partir de quantos pontos vira "Atenção" e "Conversar". `provisorio: true` mostra o aviso de critério provisório |
| `regras.whatsapp_mostrar_situacao` | `false` = a lista de Atenção/Conversar fica só no painel, fora da mensagem do grupo |

O registro de guerra do clã precisa estar **público** (configurações do clã no jogo).

## Jogos do Clã (manual)

A API não informa os pontos. Durante os jogos, edite [`manual/jogos_do_cla.json`](manual/jogos_do_cla.json)
pelo próprio GitHub (ícone de lápis) com os pontos da tela **Jogos do Clã → Clã**. Quem não estiver
na lista conta como 0. Ao final, mude `"encerrado"` para `true` (ou deixe a data `fim` passar):
só então quem ficou abaixo de `regras.jogos_meta_pontos` leva falta.

## Liga de Guerra (lista do WhatsApp)

Cole a lista de inscrição do WhatsApp em [`manual/liga_inscritos.txt`](manual/liga_inscritos.txt),
do jeito que ela está ("1 - só que sei", "6 - rodrigues"...). O painel reconhece os nomes, mostra a
preferência de guerra de cada um (🟢/🔴) e quem não foi achado no clã. Durante a Liga, mostra o
elenco com o resultado de cada rodada, quem está no elenco sem ter se inscrito e sugere trocas
(sai quem faltou, entra reserva sem falta, inscritos primeiro).

## Atualizar na hora

O painel tem o link **🔄 Atualizar dados agora**, que abre a página do workflow: clique em
**Run workflow**. Só funciona para quem administra o repositório. O agendamento de hora em hora
do GitHub não é pontual e às vezes atrasa algumas horas.

## Limitações da API

- Não informa **pontos dos Jogos do Clã** (ver acima) nem **último login** (inatividade é estimada).
- Não informa a **hora** de cada ataque: o prazo de 12h é checado a cada coleta.
- É só leitura: não envia mensagens nem altera nada no jogo.

## Estrutura

```
monitor.py            CLI
cocmon/               código (config, api, coleta, análise, relatório, painel)
config.json           tag do clã e regras
dados/                gerado: foto atual + histórico em JSON
RELATORIO.md          gerado: tabelas
WHATSAPP.txt          gerado: mensagem para o grupo
docs/index.html       gerado: painel do GitHub Pages
AGENTS.md             instruções para qualquer IA que for mexer no projeto
```
