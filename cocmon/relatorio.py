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
    """Faltas agrupadas: "não participou do Raide 2x (21 e 28/12); guerra sem ataque (24/12)"."""
    return "; ".join(r["linha"] for r in ficha["faltas_resumo"])


ICONES_EVENTO = {"ok": "✓", "meio": "½", "falta": "✗"}
NOMES_EVENTO = {"guerra": "Guerra", "liga": "Liga", "raide": "Raide", "jogos": "Jogos"}


def linha_do_tempo_txt(linhas: dict) -> str:
    """{"raide": [ok, falta, ok]} -> "Raide ✓✗✓" (do mais antigo ao mais novo)."""
    return " · ".join(f"{NOMES_EVENTO[t]} " + "".join(ICONES_EVENTO[e["res"]] for e in evs)
                      for t, evs in linhas.items() if evs)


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
        ["Mais pontos nos Jogos do Clã", ", ".join(f"{m['nome']} ({m['pontos']})" for m in d["jogos"]) or "-"],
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

    li = a.get("liga_inscricao")
    if li:
        texto = f"## Inscrição da Liga ({len(li['inscritos'])} reconhecidos, {li['vagas']} vagas)\n\n"
        texto += _tabela(["Lista", "No jogo", "CV", "Preferência", "No elenco"],
                         [[i["texto"], i["nome"] + (" (reserva)" if i["reserva"] else ""), i["cv"],
                           {"in": "🟢", "out": "🔴"}.get(i["pref"], "?"),
                           {True: "sim", False: "não", None: "-"}[i["no_elenco"]]] for i in li["inscritos"]])
        if li["nao_encontrados"]:
            texto += "\nNão encontrados no clã: " + ", ".join(li["nao_encontrados"]) + "\n"
        partes.append(texto)

    j = a["jogos"]
    texto = "## Jogos do clã\n\n"
    if j:
        texto += (f"{j['nome']} · {'encerrado' if j['encerrado'] else 'termina ' + fmt_data(j['fim'], fuso)} · "
                  f"total do clã {j['total'] or '-'} · {j['bateram_meta']} bateram a meta de {j['meta']} · "
                  f"pontos atualizados à mão em {fmt_data(j['atualizado_em'], fuso)}\n\n")
        texto += _tabela(["Membro", "Pontos"], [[m["nome"], m["pontos"]] for m in j["abaixo_meta"]])
    else:
        texto += "_Sem pontos lançados. A API não informa: preencha manual/jogos_do_cla.json._\n"
    partes.append(texto)

    l = a["lideranca"]
    p = l["promocao"]
    texto = "## Para a liderança\n\n### Sugestão: promover a Ancião\n\n"
    texto += (_tabela(["Membro"], [[f["nome"]] for f in p["membros"]]) if p["historico_ok"]
              else f"_Precisa de {p['dias']} dias de histórico (desde {p['primeiro_registro']})._\n")
    texto += (f"\n### Possíveis rushados (heróis abaixo de {a['regras']['rushado_percentual_herois']}% "
              "da média do mesmo CV)\n\n")
    texto += _tabela(["Membro", "CV", "Soma dos heróis", "Média do CV", "%"],
                     [[r["nome"], r["cv"], r["herois"], r["media_cv"], r["percentual"]] for r in l["rushados"]])
    n = a["regras"]["recorrencia_ultimos_eventos"]
    texto += f"\n### Faltas recorrentes (últimos {n} eventos, sem olhar o mês)\n\n"
    texto += _tabela(["Membro", "Últimos eventos (✓ ok · ½ parcial · ✗ faltou)"],
                     [[r["nome"], linha_do_tempo_txt(r["linhas"])] for r in l["recorrentes"]])
    texto += "\n### Histórico mensal (🟡 atenção · 🔴 conversar)\n\n"
    texto += _tabela(["Membro", "Meses", "Último motivo"],
                     [[r["nome"], " · ".join(f"{m['mes']} {STATUS[m['status']]['emoji']}" for m in r["linha"]),
                       f"{r['ultimo']['mes_txt']}: {r['ultimo']['pontos']} pt — " + "; ".join(r["ultimo"]["motivos"])]
                      for r in l["historico_mensal"]])
    texto += "\n### Entradas e saídas (7 dias)\n\n"
    texto += _tabela(["Data", "Membro", "Movimento"], [[e["data"], e["nome"], e["tipo"]] for e in l["movimentacao"]])
    partes.append(texto)
    return "\n".join(partes)


# ---------------------------------------------------------------------------
# WhatsApp
# ---------------------------------------------------------------------------

def _nomes(lista: list[str]) -> str:
    return ", ".join(lista)


def _bloco_guerra(a: dict) -> list[str]:
    fuso, g, u = a["fuso"], a["guerra_atual"], a["ultima_guerra"]
    linhas = []
    if g["ativa"] and g["estado"] == "preparation":
        linhas += [f"⚔️ *GUERRA* contra {g['adversario']}", "Preparação: encham o castelo de guerra!"]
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
    elif u:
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
        if not (sem or falta or espelho):
            linhas.append("✅ Todo mundo fez seus ataques")
    return linhas


def _bloco_liga(a: dict) -> list[str]:
    liga = a["liga"]
    if not liga:
        return []
    faltosos = [f"{m['nome']} ({m['faltas']})" for m in liga["membros"] if m["faltas"]]
    return [f"🏅 *LIGA* {liga['temporada']}",
            f"❌ *Faltaram ataque:* {_nomes(faltosos)}" if faltosos else "✅ Ninguém faltou até agora"]


def _bloco_raide(a: dict) -> list[str]:
    fuso, linhas = a["fuso"], []
    r = a["raide_atual"]
    if r:
        linhas += [f"🏰 *RAIDE* em andamento até {fmt_data(r['fim'], fuso, '%d/%m %H:%M')}",
                   f"{r['participantes']} de {r['total_membros']} já atacaram. Bora usar os 6 ataques!"]
    r = a["raide_encerrado"]
    if r and (r["nao_participou"] or r["incompletos"]):
        if linhas:
            linhas.append("")
        linhas.append(f"🏰 *ÚLTIMO RAIDE* ({fmt_data(r['inicio'], fuso, '%d/%m')} a {fmt_data(r['fim'], fuso, '%d/%m')})")
        if r["nao_participou"]:
            linhas.append(f"❌ *Não participou:* {_nomes(r['nao_participou'])}")
        if r["incompletos"]:
            linhas.append("⚠️ *Ataques incompletos:* "
                          + _nomes([f"{i['nome']} ({i['feitos']}/{i['limite']})" for i in r["incompletos"]]))
    return linhas


def _bloco_jogos(a: dict) -> list[str]:
    fuso, j = a["fuso"], a["jogos"]
    if not j:
        return []
    if not j["encerrado"]:
        linhas = [f"🎯 *JOGOS DO CLÃ* até {fmt_data(j['fim'], fuso)} — meta {j['meta']} pts",
                  f"{j['bateram_meta']} de {len(j['membros'])} já bateram a meta"]
        if j["abaixo_meta"]:
            linhas.append("⚠️ *Abaixo da meta:* "
                          + _nomes([f"{m['nome']} ({m['pontos']})" for m in j["abaixo_meta"]]))
        return linhas
    linhas = [f"🎯 *JOGOS DO CLÃ* encerrados — {j['bateram_meta']} bateram a meta de {j['meta']}"]
    if j["abaixo_meta"]:
        linhas.append(f"❌ *Ficaram abaixo:* {_nomes([m['nome'] for m in j['abaixo_meta']])}")
    return linhas


def _bloco_destaques(a: dict) -> list[str]:
    d = a["destaques"]
    linhas = []
    if d["estrelas_guerra"]:
        f = d["estrelas_guerra"][0]
        linhas.append(f"⭐ Mais estrelas: {f['nome']} ({f['estrelas_guerra']})")
    if d["tres_acima"]:
        linhas.append("🎯 3 estrelas acima da posição: " + _nomes([f["nome"] for f in d["tres_acima"]]))
    if d["doadores"]:
        f = d["doadores"][0]
        linhas.append(f"🤝 Maior doador: {f['nome']} ({f['doou']})")
    if d["saque_raide"]:
        linhas.append(f"🏰 Maior saque no Raide: {d['saque_raide'][0]['nome']}")
    if d["jogos"]:
        topo = d["jogos"][0]["pontos"]
        maximo = [m["nome"] for m in a["jogos"]["membros"] if m["pontos"] == topo]
        linhas.append(f"🎮 Jogos do Clã ({topo} pts): {_nomes(maximo)}")
    return [f"🏆 *DESTAQUES DE {a['temporada']['mes'].upper()}*"] + linhas if linhas else []


def _bloco_situacao(a: dict) -> list[str]:
    linhas = []
    risco = [f["nome"] for f in a["situacao"] if f["status"] == "risco"]
    atencao = [f["nome"] for f in a["situacao"] if f["status"] == "atencao"]
    if risco:
        linhas.append(f"🔴 *{STATUS['risco']['nome']}:* {_nomes(risco)}")
    if atencao:
        linhas.append(f"🟡 *{STATUS['atencao']['nome']}:* {_nomes(atencao)}")
    if a["doacoes"]:
        linhas.append("🤝 *Só recebendo tropas:* "
                      + _nomes([f"{d['nome']} (doou {d['doou']}, recebeu {d['recebeu']})" for d in a["doacoes"]]))
    i = a["inatividade"]
    if i["suficiente"] and i["membros"]:
        linhas.append(f"💤 *Sem atividade há {i['dias']}+ dias:* {_nomes([m['nome'] for m in i['membros']])}")
    if not linhas:
        return []
    return [f"📋 *SITUAÇÃO DE {a['temporada']['mes'].upper()}*"] + linhas


def _bloco_liga_inscricao(a: dict) -> list[str]:
    """Lista da Liga atualizada (nomes como estão no jogo), pronta para reenviar no grupo."""
    li = a.get("liga_inscricao")
    if not li or li["em_liga"] or not (li["inscritos"] or li["nao_encontrados"]):
        return []
    titulares = [i for i in li["inscritos"] if not i["reserva"]]
    reservas = [i for i in li["inscritos"] if i["reserva"]]
    linhas = [f"🏅 *INSCRIÇÃO DA LIGA* — {len(titulares)}/{li['vagas']}"]
    linhas += [f"{n} - {i['nome']}" for n, i in enumerate(titulares, 1)]
    linhas += [f"{n} - " for n in range(len(titulares) + 1, li["vagas"] + 1)]
    if reservas:
        linhas += ["", "*Reservas*"] + [f"{n} - {i['nome']}" for n, i in enumerate(reservas, 1)]
    return linhas


def gerar_blocos_whatsapp(a: dict) -> dict[str, str]:
    """
    Uma mensagem por assunto, cada uma com o cabeçalho do clã, para os
    botões "Enviar" de cada bloco do painel. Blocos vazios ficam de fora.
    """
    cabecalho = f"🛡️ *{a['cla']['nome'].upper()}* — {fmt_data(a['agora'], a['fuso'], '%d/%m %H:%M')}"
    partes = {
        "guerra": _bloco_guerra(a), "liga": _bloco_liga(a), "liga_inscricao": _bloco_liga_inscricao(a),
        "raide": _bloco_raide(a),
        "jogos": _bloco_jogos(a), "destaques": _bloco_destaques(a), "situacao": _bloco_situacao(a),
    }
    return {nome: "\n".join([cabecalho, ""] + linhas) + "\n" for nome, linhas in partes.items() if linhas}


def gerar_whatsapp(a: dict) -> str:
    """
    Resumo geral para o grupo. Regras do WhatsApp: *negrito*, _itálico_,
    sem tabelas. Junta os blocos; a situação dos membros só entra se
    config.json -> regras.whatsapp_mostrar_situacao for true.
    """
    linhas = [f"🛡️ *{a['cla']['nome'].upper()}* — resumo de {fmt_data(a['agora'], a['fuso'], '%d/%m %H:%M')}"]
    blocos = [_bloco_guerra(a), _bloco_liga(a), _bloco_raide(a), _bloco_jogos(a), _bloco_destaques(a)]
    if a["regras"]["whatsapp_mostrar_situacao"]:
        blocos.append(_bloco_situacao(a))
    for bloco in blocos:
        if bloco:
            linhas += [""] + bloco
    if not a["jogos"]:
        linhas += ["", "_Jogos do Clã: confiram os pontos no jogo._"]
    return "\n".join(linhas) + "\n"


# ---------------------------------------------------------------------------
# Cobranças (botões "Cobrar" do painel)
# ---------------------------------------------------------------------------

def _cobranca(titulo: str, itens: list[tuple[str, str, str]]) -> dict | None:
    """
    itens = [(nome, situação curta p/ a lista geral, mensagem individual)].
    Devolve {"todos": texto com todos os nomes, "por_nome": {nome: texto individual}}.
    """
    if not itens:
        return None
    todos = [titulo] + [f"• *{nome}* — {situacao}" for nome, situacao, _ in itens]
    return {"todos": "\n".join(todos) + "\n", "por_nome": {nome: texto + "\n" for nome, _, texto in itens}}


def gerar_cobrancas(a: dict) -> dict[str, dict]:
    """
    Mensagens curtas e amigáveis para cobrar no grupo quem está devendo
    em eventos que AINDA estão rolando (dá tempo de resolver):
    guerra em batalha, Liga do dia, Raide em andamento e Jogos do Clã.
    """
    fuso, cob = a["fuso"], {}

    g = a["guerra_atual"]
    if g["ativa"] and g["estado"] == "inWar":
        fim = fmt_data(g["fim"], fuso)
        itens = []
        for p in g["pendencias"]:
            faltam = p["esperados"] - p["feitos"]
            if faltam <= 0:
                continue
            o_que = "seus 2 ataques" if faltam == 2 else "seu ataque" if p["esperados"] == 1 else "seu 2º ataque"
            itens.append((p["nome"], f"{p['feitos']}/{p['esperados']} ataques",
                          f"⚔️ *{p['nome']}*, falta {o_que} na guerra contra {g['adversario']}. "
                          f"Termina {fim}. Conto com você! 💪"))
        cob["guerra"] = _cobranca(f"⚔️ *GUERRA contra {g['adversario']}* — termina {fim}", itens)

    liga = a["liga"]
    if liga and liga.get("hoje") and liga["hoje"]["pendentes"]:
        h = liga["hoje"]
        fim = fmt_data(h["fim"], fuso)
        itens = [(n, "ainda não atacou",
                  f"🏅 *{n}*, falta seu ataque de hoje na Liga contra {h['adversario']}. Termina {fim}. "
                  "Cada estrela conta! 💪") for n in h["pendentes"]]
        cob["liga"] = _cobranca(f"🏅 *LIGA* — ataque de hoje contra {h['adversario']}, termina {fim}", itens)

    r = a["raide_atual"]
    if r:
        fim = fmt_data(r["fim"], fuso)
        itens = [(n, "ainda não atacou",
                  f"🏰 *{n}*, o Raide termina {fim} e você ainda não atacou. São 6 ataques, ajuda o clã! 💪")
                 for n in r["nao_participou"]]
        itens += [(i["nome"], f"{i['feitos']}/{i['limite']} ataques",
                   f"🏰 *{i['nome']}*, você usou {i['feitos']} de {i['limite']} ataques no Raide. "
                   f"Termina {fim}, dá tempo de usar o resto! 💪") for i in r["incompletos"]]
        cob["raide"] = _cobranca(f"🏰 *RAIDE* — termina {fim}", itens)

    j = a["jogos"]
    if j and not j["encerrado"]:
        fim = fmt_data(j["fim"], fuso)
        itens = [(m["nome"], f"{m['pontos']} pts",
                  f"🎯 *{m['nome']}*, você está com {m['pontos']} pts nos Jogos do Clã. A meta é {j['meta']} "
                  f"e termina {fim}. Dá tempo! 💪") for m in j["abaixo_meta"]]
        cob["jogos"] = _cobranca(f"🎯 *JOGOS DO CLÃ* — meta {j['meta']} pts, termina {fim}", itens)

    return {k: v for k, v in cob.items() if v}
