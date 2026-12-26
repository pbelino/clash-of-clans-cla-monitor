"""
Saídas em texto, geradas a partir do dicionário de analise.analisar():

  RELATORIO.md  -> Markdown com tabelas (para ler no GitHub)
  WHATSAPP.txt  -> texto no formato do WhatsApp (*negrito*, _itálico_,
                   emojis, sem tabelas) para copiar e colar no grupo
"""

from .analise import fmt_data

RESULTADO_TXT = {"vitoria": "Vitória", "derrota": "Derrota", "empate": "Empate"}

# Status de cada membro na temporada (ordem = ordem de exibição)
STATUS = {
    "risco": {"emoji": "🔴", "nome": "Conversar"},
    "atencao": {"emoji": "🟡", "nome": "Atenção"},
    "em_dia": {"emoji": "🟢", "nome": "Em dia"},
}


def _faltas_txt(ficha: dict) -> str:
    return "; ".join(f["texto"] for f in ficha["faltas"])


# ---------------------------------------------------------------------------
# Markdown (GitHub)
# ---------------------------------------------------------------------------

def _tabela(cabecalho: list[str], linhas: list[list]) -> str:
    if not linhas:
        return "_Nada a apontar._\n"
    saida = ["| " + " | ".join(cabecalho) + " |", "|" + "---|" * len(cabecalho)]
    saida += ["| " + " | ".join(str(c) for c in linha) + " |" for linha in linhas]
    return "\n".join(saida) + "\n"


def gerar_markdown(a: dict) -> str:
    fuso, c = a["fuso"], a["cla"]
    partes = [
        f"# Relatório do clã\n\n_Atualizado em {fmt_data(a['agora'], fuso)} (UTC{fuso:+d})_\n",
        f"## {c['nome']} ({c['tag']})\n\n"
        f"- Nível {c['nivel']} · {c['membros']}/50 membros\n"
        f"- Liga de guerra: {c['liga_guerra']} · Liga da capital: {c['liga_capital']}\n"
        f"- Guerras: {c['vitorias']} vitórias, sequência atual {c['sequencia']}\n",
    ]

    d, mes = a["destaques"], a["temporada"]["mes"]
    texto = f"## Destaques de {mes}\n\n"
    texto += _tabela(["Destaque", "Quem"], [
        ["Mais estrelas na guerra", ", ".join(f"{f['nome']} ({f['estrelas_guerra']})" for f in d["estrelas_guerra"]) or "-"],
        ["3 estrelas acima da posição", ", ".join(f"{f['nome']} ({f['tres_acima']}x)" for f in d["tres_acima"]) or "-"],
        ["Maiores doadores", ", ".join(f"{f['nome']} ({f['doou']})" for f in d["doadores"]) or "-"],
        ["Maior saque no Raide", ", ".join(f"{r['nome']} ({r['saque']})" for r in d["saque_raide"]) or "-"],
        ["Fiéis (em dia e participaram)", ", ".join(f["nome"] for f in d["fieis"]) or "-"],
    ] + ([["Medalhas bônus da Liga (sugestão)",
           ", ".join(f"{f['nome']} ({f['estrelas_liga']})" for f in d["liga_bonus"]) or "-"]] if a["liga"] else []))
    partes.append(texto)

    pen = a["regras"]["penalidades"]
    texto = (f"## Situação dos membros ({mes})\n\n"
             f"Atenção a partir de {pen['atencao_a_partir_de']} pt · conversar a partir de {pen['risco_a_partir_de']} pt"
             + (" · _critério provisório_" if pen.get("provisorio") else "") + "\n\n")
    texto += _tabela(["Status", "Membro", "Pontos", "Faltas"],
                     [[f"{STATUS[f['status']]['emoji']} {STATUS[f['status']]['nome']}", f["nome"], f["pontos"], _faltas_txt(f)]
                      for f in a["situacao"] if f["status"] != "em_dia"])
    em_dia = sum(1 for f in a["situacao"] if f["status"] == "em_dia")
    texto += f"\n{em_dia} membro(s) em dia.\n"
    partes.append(texto)

    g = a["guerra_atual"]
    texto = f"## Guerra atual — {g['estado_txt']}\n\n"
    if g["ativa"]:
        texto += (f"Contra **{g['adversario']}** · {g['estrelas_nos']} x {g['estrelas_eles']} estrelas · "
                  f"ataques {g['ataques_feitos']}/{g['ataques_total']} · termina {fmt_data(g['fim'], fuso)}\n\n")
        texto += (_tabela(["#", "Membro", "Ataques", "Pendência"],
                          [[p["posicao"], p["nome"], f"{p['feitos']}/{p['esperados']}", "; ".join(p["motivos"])]
                           for p in g["pendencias"]])
                  if g["estado"] == "inWar" else "_Preparação: confira o castelo de guerra._\n")
    else:
        texto += "_Sem guerra em andamento._\n"
    partes.append(texto)

    u = a["ultima_guerra"]
    texto = "## Última guerra encerrada\n\n"
    if u:
        texto += (f"{RESULTADO_TXT[u['resultado']]} contra **{u['adversario']}** · "
                  f"{u['estrelas_nos']} x {u['estrelas_eles']} estrelas · {fmt_data(u['fim'], fuso)}\n\n")
        texto += _tabela(["#", "Membro", "Ataques", "Falta"],
                         [[p["posicao"], p["nome"], f"{p['feitos']}/{p['esperados']}", "; ".join(p["motivos"])]
                          for p in u["pendencias"]])
    else:
        texto += "_Nenhuma guerra encerrada no histórico ainda._\n"
    partes.append(texto)

    liga = a["liga"]
    texto = "## Liga de Guerra de Clãs\n\n"
    if liga:
        texto += f"Temporada {liga['temporada']} · situação: {liga['estado']}\n\n"
        texto += _tabela(["Membro", "Escalado", "Ataques", "Estrelas", "Faltas"],
                         [[m["nome"], m["escalado"], m["feitos"], m["estrelas"], m["faltas"] or ""] for m in liga["membros"]])
    else:
        texto += "_O clã não está numa Liga agora._\n"
    partes.append(texto)

    texto = "## Capital do clã / Raide\n\n"
    r = a["raide_atual"]
    if r:
        texto += (f"**Em andamento** até {fmt_data(r['fim'], fuso)}: {r['participantes']} de "
                  f"{r['total_membros']} já atacaram · {r['saque']:,} de ouro da capital\n\n".replace(",", "."))
    r = a["raide_encerrado"]
    if r:
        texto += (f"**Último encerrado** ({fmt_data(r['inicio'], fuso, '%d/%m')} a {fmt_data(r['fim'], fuso, '%d/%m')}): "
                  f"{r['participantes']} participantes · {r['saque']:,} de ouro\n\n".replace(",", "."))
        linhas = [[n, "0", "não participou"] for n in r["nao_participou"]]
        linhas += [[i["nome"], f"{i['feitos']}/{i['limite']}", "não usou todos os ataques"] for i in r["incompletos"]]
        texto += _tabela(["Membro", "Ataques", "Pendência"], linhas)
    elif not a["raide_atual"]:
        texto += "_Sem dados de Raide._\n"
    partes.append(texto)

    reg = a["regras"]
    partes.append(f"## Doações da temporada\n\nRecebeu mais de {reg['doacao_alerta_recebeu_acima']} e doou menos "
                  f"de {reg['doacao_alerta_doou_abaixo']}:\n\n"
                  + _tabela(["Membro", "Doou", "Recebeu"], [[d["nome"], d["doou"], d["recebeu"]] for d in a["doacoes"]]))

    i = a["inatividade"]
    texto = f"## Possível inatividade ({i['dias']}+ dias sem mudança)\n\n"
    if i["suficiente"]:
        texto += _tabela(["Membro", "Cargo", "Sem mudança desde"], [[m["nome"], m["cargo"], i["desde"]] for m in i["membros"]])
    else:
        texto += f"_Histórico insuficiente (primeiro registro: {i['primeiro']})._\n"
    partes.append(texto)

    partes.append("## Jogos do clã\n\n_A API oficial não informa pontos dos Jogos do Clã: "
                  "essa cobrança continua manual._\n")

    l = a["lideranca"]
    p = l["promocao"]
    texto = "## Para a liderança\n\n### Sugestão: promover a Ancião\n\n"
    texto += (_tabela(["Membro"], [[f["nome"]] for f in p["membros"]]) if p["historico_ok"]
              else f"_Precisa de {p['dias']} dias de histórico (desde {p['primeiro_registro']})._\n")
    texto += (f"\n### Possíveis rushados (heróis abaixo de {a['regras']['rushado_percentual_herois']}% "
              "da média do mesmo CV)\n\n")
    texto += _tabela(["Membro", "CV", "Soma dos heróis", "Média do CV", "%"],
                     [[r["nome"], r["cv"], r["herois"], r["media_cv"], r["percentual"]] for r in l["rushados"]])
    texto += "\n### Entradas e saídas (7 dias)\n\n"
    texto += _tabela(["Data", "Membro", "Movimento"], [[e["data"], e["nome"], e["tipo"]] for e in l["movimentacao"]])
    partes.append(texto)
    return "\n".join(partes)


# ---------------------------------------------------------------------------
# WhatsApp
# ---------------------------------------------------------------------------

def _nomes(lista: list[str]) -> str:
    return ", ".join(lista)


def gerar_whatsapp(a: dict, url_painel: str | None = None) -> str:
    """
    Texto curto para o grupo. Regras do WhatsApp: *negrito*, _itálico_,
    sem tabelas. Seções sem pendência são omitidas para não poluir.
    """
    fuso, c = a["fuso"], a["cla"]
    linhas = [f"🛡️ *{c['nome'].upper()}* — resumo de {fmt_data(a['agora'], fuso, '%d/%m %H:%M')}", ""]

    g = a["guerra_atual"]
    if g["ativa"] and g["estado"] == "preparation":
        linhas += [f"⚔️ *GUERRA* contra {g['adversario']}", "Preparação: encham o castelo de guerra!", ""]
    elif g["ativa"]:
        linhas.append(f"⚔️ *GUERRA* contra {g['adversario']} — {g['estrelas_nos']} x {g['estrelas_eles']} ⭐")
        linhas.append(f"Termina {fmt_data(g['fim'], fuso)} · ataques {g['ataques_feitos']}/{g['ataques_total']}")
        sem = [p["nome"] for p in g["pendencias"] if p["feitos"] == 0]
        falta = [p["nome"] for p in g["pendencias"] if 0 < p["feitos"] < p["esperados"]]
        espelho = [p["nome"] for p in g["pendencias"] if p["fora_espelho"]]
        if sem:
            linhas.append(f"❌ *Sem ataque:* {_nomes(sem)}")
        if falta:
            linhas.append(f"⚠️ *Falta 1 ataque:* {_nomes(falta)}")
        if espelho:
            linhas.append(f"🎯 *1º fora do espelho:* {_nomes(espelho)}")
        linhas.append("")

    u = a["ultima_guerra"]
    if u and not g["ativa"]:
        emoji = {"vitoria": "🏆", "derrota": "💀", "empate": "🤝"}[u["resultado"]]
        linhas.append(f"{emoji} *ÚLTIMA GUERRA:* {RESULTADO_TXT[u['resultado']]} contra {u['adversario']} "
                      f"— {u['estrelas_nos']} x {u['estrelas_eles']} ⭐")
        sem = [p["nome"] for p in u["pendencias"] if p["feitos"] == 0]
        falta = [p["nome"] for p in u["pendencias"] if 0 < p["feitos"] < p["esperados"]]
        espelho = [p["nome"] for p in u["pendencias"] if p["fora_espelho"]]
        if sem:
            linhas.append(f"❌ *Não atacaram:* {_nomes(sem)}")
        if falta:
            linhas.append(f"⚠️ *Só 1 ataque:* {_nomes(falta)}")
        if espelho:
            linhas.append(f"🎯 *1º fora do espelho:* {_nomes(espelho)}")
        linhas.append("")

    liga = a["liga"]
    if liga:
        faltosos = [f"{m['nome']} ({m['faltas']})" for m in liga["membros"] if m["faltas"]]
        linhas.append(f"🏅 *LIGA* {liga['temporada']}")
        linhas.append(f"❌ *Faltaram ataque:* {_nomes(faltosos)}" if faltosos else "✅ Ninguém faltou até agora")
        linhas.append("")

    r = a["raide_atual"]
    if r:
        linhas += [f"🏰 *RAIDE* em andamento até {fmt_data(r['fim'], fuso, '%d/%m %H:%M')}",
                   f"{r['participantes']} de {r['total_membros']} já atacaram. Bora usar os 6 ataques!", ""]
    r = a["raide_encerrado"]
    if r and (r["nao_participou"] or r["incompletos"]):
        linhas.append(f"🏰 *ÚLTIMO RAIDE* ({fmt_data(r['inicio'], fuso, '%d/%m')} a {fmt_data(r['fim'], fuso, '%d/%m')})")
        if r["nao_participou"]:
            linhas.append(f"❌ *Não participou:* {_nomes(r['nao_participou'])}")
        if r["incompletos"]:
            linhas.append("⚠️ *Ataques incompletos:* "
                          + _nomes([f"{i['nome']} ({i['feitos']}/{i['limite']})" for i in r["incompletos"]]))
        linhas.append("")

    if a["doacoes"]:
        linhas.append("🤝 *DOAÇÕES:* " + _nomes([f"{d['nome']} (doou {d['doou']}, recebeu {d['recebeu']})" for d in a["doacoes"]]))
        linhas.append("")

    i = a["inatividade"]
    if i["suficiente"] and i["membros"]:
        linhas.append(f"💤 *Sem atividade há {i['dias']}+ dias:* {_nomes([m['nome'] for m in i['membros']])}")
        linhas.append("")

    d = a["destaques"]
    destaques = []
    if d["estrelas_guerra"]:
        f = d["estrelas_guerra"][0]
        destaques.append(f"⭐ Mais estrelas: {f['nome']} ({f['estrelas_guerra']})")
    if d["doadores"]:
        f = d["doadores"][0]
        destaques.append(f"🤝 Maior doador: {f['nome']} ({f['doou']})")
    if d["saque_raide"]:
        r = d["saque_raide"][0]
        destaques.append(f"🏰 Maior saque: {r['nome']}")
    if destaques:
        linhas += [f"🏆 *DESTAQUES DE {a['temporada']['mes'].upper()}*"] + destaques + [""]

    # A lista de status pode ficar só no painel (config: whatsapp_mostrar_situacao)
    if a["regras"]["whatsapp_mostrar_situacao"]:
        risco = [f["nome"] for f in a["situacao"] if f["status"] == "risco"]
        atencao = [f["nome"] for f in a["situacao"] if f["status"] == "atencao"]
        if risco:
            linhas.append(f"🔴 *{STATUS['risco']['nome']}:* {_nomes(risco)}")
        if atencao:
            linhas.append(f"🟡 *{STATUS['atencao']['nome']}:* {_nomes(atencao)}")
        if risco or atencao:
            linhas.append("")

    linhas.append("_Jogos do Clã: confiram os pontos no jogo._")
    if url_painel:
        linhas.append(f"📊 Painel completo: {url_painel}")
    return "\n".join(linhas) + "\n"
