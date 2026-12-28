"""
Gera docs/index.html: um painel de uma página só, para o GitHub Pages.

- HTML + CSS + um pouco de JavaScript, tudo num arquivo (sem bibliotecas).
- Pensado primeiro para celular.
- Ordem: destaques do mês -> situação de cada membro -> guerra/Liga/Raide
  -> sugestões para a liderança.
- Botões para copiar o resumo geral ou abrir o WhatsApp já com o texto
  pronto; cada bloco também tem o seu botão "Enviar" com só aquele assunto.
- Eventos ainda rolando (guerra, Liga, Raide, Jogos) têm "Cobrar" ao lado de
  cada nome pendente e "Cobrar todos" no título, com mensagens amigáveis.

Todo texto vindo da API (nomes de membros, clãs) passa por html.escape,
porque nomes de jogadores podem ter qualquer caractere.
"""

import json
from html import escape
from urllib.parse import quote

from .analise import fmt_data
from .relatorio import NOMES_EVENTO, RESULTADO_TXT, STATUS

CSS = """
:root{--bg:#12141c;--card:#1c2030;--line:#2b3046;--txt:#e9ecf5;--sub:#9aa3bd;
--ouro:#f5c242;--verde:#4cc38a;--verm:#f0616d;--lar:#f39c4a;--azul:#6aa7ff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);
font:15px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:760px;margin:0 auto;padding:16px 14px 40px}
header{display:flex;gap:14px;align-items:center;margin:4px 0 14px}
header img{width:64px;height:64px}header h1{margin:0;font-size:22px}
.sub{color:var(--sub);font-size:13px}
.kpis{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:12px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px;text-align:center}
.kpi b{display:block;font-size:18px;color:var(--ouro)}.kpi span{font-size:12px;color:var(--sub)}
.acoes{display:flex;gap:8px;margin-bottom:18px}
.btn{flex:1;border:0;border-radius:12px;padding:12px;font:600 14px system-ui;cursor:pointer;text-align:center;text-decoration:none}
.btn.wa{background:#25d366;color:#08210f}.btn.cp{background:var(--card);color:var(--txt);border:1px solid var(--line)}
h3.grupo{font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:var(--sub);margin:22px 2px 8px}
section{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px;margin-bottom:12px}
section h2{margin:0 0 4px;font-size:16px;display:flex;justify-content:space-between;align-items:center;gap:8px}
.tag{font-size:11px;font-weight:600;padding:3px 8px;border-radius:99px;background:var(--line);color:var(--sub);white-space:nowrap}
.tag.ok{background:#1f3a2e;color:var(--verde)}.tag.ruim{background:#3d1f25;color:var(--verm)}.tag.vivo{background:#3a2f17;color:var(--ouro)}
.placar{font-size:26px;font-weight:700;margin:6px 0}.placar small{font-size:13px;color:var(--sub);font-weight:400}
.barra{height:8px;background:var(--line);border-radius:99px;overflow:hidden;margin:8px 0 4px}
.barra i{display:block;height:100%;background:linear-gradient(90deg,var(--ouro),var(--lar))}
ul{list-style:none;margin:10px 0 0;padding:0}
li{display:flex;justify-content:space-between;gap:10px;padding:8px 0;border-top:1px solid var(--line)}
li .n{font-weight:600;overflow-wrap:anywhere}li .m{color:var(--sub);font-size:13px;text-align:right}
li.x .m{color:var(--verm)}li.w .m{color:var(--lar)}li.g .m{color:var(--ouro);font-weight:600}
.vazio{color:var(--verde);margin:10px 0 0;font-size:14px}.nota{color:var(--sub);font-size:13px;margin:8px 0 0}
.grade{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.grade section{margin:0;padding:12px}.grade h2{font-size:14px}
.grade li{padding:6px 0;font-size:14px}.grade .vazio,.grade .nota{font-size:13px}
@media(max-width:520px){.grade{grid-template-columns:1fr}}
.contagem{display:flex;gap:8px;margin:8px 0 2px}
.contagem span{flex:1;text-align:center;border-radius:10px;padding:8px 4px;font-weight:700;background:var(--line)}
.contagem small{display:block;font-weight:400;font-size:12px;color:var(--sub)}
.st-risco{color:var(--verm)}.st-atencao{color:var(--lar)}.st-em_dia{color:var(--verde)}
.membro{border-top:1px solid var(--line);padding:9px 0}
.membro .topo{display:flex;justify-content:space-between;gap:10px;font-weight:600}
.membro .faltas{color:var(--sub);font-size:13px;margin-top:2px}
.dir{display:flex;gap:6px;align-items:center;flex-wrap:wrap;justify-content:flex-end}
.cobrar{font-size:12px;font-weight:700;padding:3px 9px;border-radius:99px;background:var(--lar);color:#2a1606;text-decoration:none;white-space:nowrap;margin-left:8px}
h2 .cobrar{margin-left:0}
li .m{display:flex;align-items:center;justify-content:flex-end;flex-wrap:wrap;gap:4px}
.wa-mini{font-size:12px;font-weight:700;padding:4px 10px;border-radius:99px;background:#25d366;color:#08210f;text-decoration:none;white-space:nowrap}
h3.grupo{display:flex;justify-content:space-between;align-items:center}
.tl{display:flex;flex-wrap:wrap;gap:4px 12px;margin-top:5px;font-size:12px;color:var(--sub)}
.tl b{font-weight:600;margin-right:3px}
.tl i{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:2px;vertical-align:-1px}
.tl i.ok{background:var(--verde)}.tl i.meio{background:var(--lar)}.tl i.falta{background:var(--verm)}
.tl i.fora{background:var(--line)}.tl i.pendente{border:2px solid var(--ouro);width:6px;height:6px}
details{margin-top:10px}summary{cursor:pointer;color:var(--sub);font-size:14px}
footer{color:var(--sub);font-size:12px;text-align:center;margin-top:18px}
"""

JS = """
const msg = JSON.parse(document.getElementById('wa-texto').textContent);
document.getElementById('copiar').onclick = async (e) => {
  try { await navigator.clipboard.writeText(msg); e.target.textContent = 'Copiado ✓'; }
  catch { e.target.textContent = 'Não deu para copiar'; }
  setTimeout(() => e.target.textContent = 'Copiar mensagem', 2000);
};
"""


# ---------------------------------------------------------------------------
# Pecinhas reutilizáveis
# ---------------------------------------------------------------------------

def _e(texto) -> str:
    return escape(str(texto))


def _lista(itens: list[tuple], vazio: str = "✓ Nada a apontar") -> str:
    """
    itens = [(nome, detalhe, classe)] ou [(nome, detalhe, classe, texto_cobranca)].
    classe 'x' vermelho, 'w' laranja, 'g' dourado. Com texto_cobranca, aparece
    o botão "Cobrar" ao lado do nome.
    """
    if not itens:
        return f'<p class="vazio">{_e(vazio)}</p>'
    linhas = []
    for item in itens:
        n, d, cls = item[:3]
        cobrar = _botao_cobrar(item[3]) if len(item) > 3 else ""
        linhas.append(f'<li class="{cls}"><span class="n">{_e(n)}</span>'
                      f'<span class="m">{_e(d)}{cobrar}</span></li>')
    return "<ul>" + "".join(linhas) + "</ul>"


def _botao_cobrar(texto: str | None, rotulo: str = "Cobrar") -> str:
    """Botão laranja que abre o WhatsApp com a cobrança (de uma pessoa ou de todos)."""
    if not texto:
        return ""
    return (f'<a class="cobrar" href="{_e(_link_wa(texto))}" target="_blank" rel="noopener" '
            f'title="Cobrar no WhatsApp">{_e(rotulo)}</a>')


def _barra(feito: int, total: int) -> str:
    pct = round(100 * feito / total) if total else 0
    return f'<div class="barra"><i style="width:{pct}%"></i></div>'


def _link_wa(texto: str) -> str:
    return "https://wa.me/?text=" + quote(texto)


def _botao_wa(texto: str | None) -> str:
    """Botãozinho verde "Enviar" que abre o WhatsApp com a mensagem daquele bloco."""
    if not texto:
        return ""
    return (f'<a class="wa-mini" href="{_e(_link_wa(texto))}" target="_blank" rel="noopener" '
            f'title="Enviar este bloco no WhatsApp">Enviar ↗</a>')


def _secao(titulo: str, etiqueta: str, classe: str, corpo: str, wa: str | None = None,
           cobranca: dict | None = None) -> str:
    """Card com título, etiqueta, botão "Enviar" (relatório) e "Cobrar todos" (se houver pendentes)."""
    tag = f'<span class="tag {classe}">{_e(etiqueta)}</span>' if etiqueta else ""
    todos = _botao_cobrar(cobranca["todos"], "Cobrar todos") if cobranca else ""
    return (f'<section><h2><span>{_e(titulo)}</span><span class="dir">{tag}{todos}{_botao_wa(wa)}</span></h2>'
            f'{corpo}</section>')


def _pendencias_guerra(pendencias: list[dict], cobranca: dict | None = None) -> list[tuple]:
    por_nome = (cobranca or {}).get("por_nome", {})
    return [(f"#{p['posicao']} {p['nome']}", "; ".join(p["motivos"]), "x" if p["feitos"] == 0 else "w",
             por_nome.get(p["nome"])) for p in pendencias]


def _linha_do_tempo(linhas: dict) -> str:
    """
    Bolinhas dos últimos eventos de cada tipo, da mais antiga para a mais nova:
    verde = cumpriu, laranja = parcial, vermelho = faltou. A data aparece ao tocar/passar o mouse.
    """
    partes = []
    for tipo, eventos in linhas.items():
        if eventos:
            bolas = "".join(f'<i class="{e["res"]}" title="{_e(e["data"])}"></i>' for e in eventos)
            partes.append(f"<span><b>{NOMES_EVENTO[tipo]}</b>{bolas}</span>")
    return f'<div class="tl">{"".join(partes)}</div>' if partes else ""


def _milhar(n: int) -> str:
    return f"{n:,}".replace(",", ".")


# ---------------------------------------------------------------------------
# Blocos
# ---------------------------------------------------------------------------

def _bloco_destaques(a: dict, wa: dict) -> str:
    d = a["destaques"]
    cards = [
        _secao("⭐ Mais estrelas", "guerra", "",
               _lista([(f["nome"], f"{f['estrelas_guerra']} ⭐", "g") for f in d["estrelas_guerra"]], "Sem guerras no mês ainda")),
        _secao("🎯 3 estrelas acima", "", "",
               _lista([(f["nome"], f"{f['tres_acima']}x", "g") for f in d["tres_acima"]], "Ninguém ainda")),
        _secao("🤝 Maiores doadores", "", "",
               _lista([(f["nome"], f"{_milhar(f['doou'])} tropas", "g") for f in d["doadores"]], "Sem doações ainda")),
        _secao("🏰 Maior saque", "raide", "",
               _lista([(r["nome"], _milhar(r["saque"]), "g") for r in d["saque_raide"]], "Sem dados de Raide")),
    ]
    if d["jogos"]:
        cards.append(_secao("🎯 Jogos do clã", "", "",
                            _lista([(m["nome"], _milhar(m["pontos"]), "g") for m in d["jogos"]])))
    if a["liga"]:
        cards.append(_secao("🏅 Medalhas bônus", "sugestão", "vivo",
                            _lista([(f["nome"], f"{f['estrelas_liga']} ⭐", "g") for f in d["liga_bonus"]],
                                   "Ninguém com todos os ataques ainda")
                            + '<p class="nota">Quem fez todos os ataques da Liga, por estrelas.</p>'))
    fieis = d["fieis"]
    corpo_fieis = (f'<p class="placar" style="font-size:22px">{len(fieis)}</p>'
                   '<p class="nota">participaram e cumpriram tudo no mês</p>')
    if fieis:
        corpo_fieis += ("<details><summary>Ver nomes</summary>"
                        + _lista([(f["nome"], "", "g") for f in fieis]) + "</details>")
    cards.append(_secao("💎 Fiéis", "", "ok", corpo_fieis))
    return (f'<h3 class="grupo"><span>Destaques de {_e(a["temporada"]["mes"])}</span>{_botao_wa(wa.get("destaques"))}</h3>'
            f'<div class="grade">{"".join(cards)}</div>')


def _bloco_situacao(a: dict, wa: dict) -> str:
    sit = a["situacao"]
    pen = a["regras"]["penalidades"]
    cont = {s: sum(1 for f in sit if f["status"] == s) for s in STATUS}
    corpo = ('<div class="contagem">'
             + "".join(f'<span class="st-{s}">{cont[s]}<small>{STATUS[s]["nome"]}</small></span>' for s in STATUS)
             + "</div>")

    def membro(f):
        faltas = "; ".join(r["linha"] for r in f["faltas_resumo"])
        return (f'<div class="membro"><div class="topo"><span>{_e(f["nome"])}</span>'
                f'<span class="st-{f["status"]}">{STATUS[f["status"]]["emoji"]} {f["pontos"]} pt</span></div>'
                f'<div class="faltas">{_e(faltas)}</div>{_linha_do_tempo(f["linhas"])}</div>')

    com_falta = [f for f in sit if f["status"] != "em_dia"]
    corpo += "".join(membro(f) for f in com_falta) if com_falta else '<p class="vazio">✓ Todo mundo em dia</p>'
    em_dia = [f for f in sit if f["status"] == "em_dia"]
    if em_dia:
        corpo += (f"<details><summary>Em dia ({len(em_dia)})</summary>"
                  + _lista([(f["nome"], "", "") for f in em_dia]) + "</details>")
    regra = (f'Atenção a partir de {pen["atencao_a_partir_de"]} pt, conversar a partir de '
             f'{pen["risco_a_partir_de"]} pt. Faltas do mês, zeram no dia 1. '
             'Faltas com peso 0 aparecem só como aviso.')
    if pen.get("provisorio"):
        regra += " Critério provisório, ainda em definição pela liderança."
    if not a["inatividade"]["suficiente"]:
        regra += f' Inatividade passa a contar após {a["inatividade"]["dias"]} dias de histórico.'
    corpo += f'<p class="nota">{_e(regra)}</p>'
    return '<h3 class="grupo">Situação dos membros</h3>' + _secao("Faltas do mês", a["temporada"]["mes"], "", corpo, wa.get("situacao"))


def _bloco_eventos(a: dict, wa: dict, cob: dict) -> str:
    fuso = a["fuso"]
    blocos = []

    g = a["guerra_atual"]
    if g["ativa"]:
        corpo = (f'<div class="placar">{g["estrelas_nos"]} x {g["estrelas_eles"]} ⭐ '
                 f'<small>contra {_e(g["adversario"])}</small></div>'
                 f'<div class="sub">Ataques {g["ataques_feitos"]}/{g["ataques_total"]} · termina {fmt_data(g["fim"], fuso)}</div>'
                 + _barra(g["ataques_feitos"], g["ataques_total"]))
        corpo += (_lista(_pendencias_guerra(g["pendencias"], cob.get("guerra"))) if g["estado"] == "inWar"
                  else '<p class="nota">Preparação: encham o castelo de guerra.</p>')
        blocos.append(_secao("Guerra", g["estado_txt"], "vivo", corpo, wa.get("guerra"), cob.get("guerra")))

    u = a["ultima_guerra"]
    if u:
        corpo = (f'<div class="placar">{u["estrelas_nos"]} x {u["estrelas_eles"]} ⭐ '
                 f'<small>contra {_e(u["adversario"])} · {fmt_data(u["fim"], fuso, "%d/%m")}</small></div>'
                 + _lista(_pendencias_guerra(u["pendencias"])))
        classe = {"vitoria": "ok", "derrota": "ruim", "empate": ""}[u["resultado"]]
        # O bloco "guerra" do WhatsApp fala da última guerra só quando não há guerra ativa
        blocos.append(_secao("Última guerra", RESULTADO_TXT[u["resultado"]], classe, corpo,
                             None if g["ativa"] else wa.get("guerra")))

    liga = a["liga"]
    if liga:
        corpo = ""
        c = cob.get("liga")
        if c:
            h = liga["hoje"]
            corpo += (f'<div class="sub">Hoje contra {_e(h["adversario"])} · termina {fmt_data(h["fim"], fuso)}</div>'
                      + _lista([(n, "não atacou hoje", "w", c["por_nome"].get(n)) for n in h["pendentes"]]))
        itens = [(m["nome"], f"{m['faltas']} falta(s) · {m['estrelas']} ⭐", "x") for m in liga["membros"] if m["faltas"]]
        corpo += _lista(itens, "✓ Ninguém faltou na temporada")
        blocos.append(_secao(f"Liga {liga['temporada']}", liga["estado"], "vivo", corpo, wa.get("liga"), c))

    li = a.get("liga_inscricao")
    if li:
        blocos.append(_secao_liga_inscricao(li, wa.get("liga_inscricao")))

    r = a["raide_atual"]
    if r:
        c = cob.get("raide")
        corpo = (f'<div class="sub">{r["participantes"]} de {r["total_membros"]} já atacaram · '
                 f'{_milhar(r["saque"])} de ouro · até {fmt_data(r["fim"], fuso)}</div>'
                 + _barra(r["participantes"], r["total_membros"]))
        if c:
            pend = [(n, "não atacou", "x", c["por_nome"].get(n)) for n in r["nao_participou"]]
            pend += [(i["nome"], f"{i['feitos']}/{i['limite']}", "w", c["por_nome"].get(i["nome"]))
                     for i in r["incompletos"]]
            corpo += f"<details><summary>Quem falta ({len(pend)})</summary>{_lista(pend)}</details>"
        blocos.append(_secao("Raide", "Em andamento", "vivo", corpo, wa.get("raide"), c))

    r = a["raide_encerrado"]
    if r:
        itens = [(n, "não participou", "x") for n in r["nao_participou"]]
        itens += [(i["nome"], f"{i['feitos']}/{i['limite']} ataques", "w") for i in r["incompletos"]]
        corpo = (f'<div class="sub">{fmt_data(r["inicio"], fuso, "%d/%m")} a {fmt_data(r["fim"], fuso, "%d/%m")} · '
                 f'{r["participantes"]} participantes · {_milhar(r["saque"])} de ouro</div>' + _lista(itens))
        blocos.append(_secao("Último raide", "Encerrado", "", corpo, None if a["raide_atual"] else wa.get("raide")))

    j = a["jogos"]
    if j:
        n = len(j["membros"])
        corpo = (f'<div class="sub">{j["bateram_meta"]} de {n} bateram a meta de {_milhar(j["meta"])} pts'
                 + (f' · total do clã {_milhar(j["total"])}' if j["total"] else "")
                 + (f' · termina {fmt_data(j["fim"], fuso)}' if not j["encerrado"] else "") + "</div>"
                 + _barra(j["bateram_meta"], n)
                 + _lista([(m["nome"], f'{_milhar(m["pontos"])} pts', "x" if m["pontos"] == 0 else "w",
                            (cob.get("jogos") or {}).get("por_nome", {}).get(m["nome"]))
                           for m in j["abaixo_meta"]], "✓ Todos bateram a meta")
                 + f'<p class="nota">Pontos lançados à mão (a API não informa), atualizados em '
                 f'{fmt_data(j["atualizado_em"], fuso)}.</p>')
        blocos.append(_secao("Jogos do clã", "Encerrado" if j["encerrado"] else "Em andamento",
                             "" if j["encerrado"] else "vivo", corpo, wa.get("jogos"), cob.get("jogos")))
    else:
        blocos.append(_secao("Jogos do clã", "Manual", "",
                             '<p class="nota">A API oficial não informa os pontos. Confiram no jogo.</p>'))
    return '<h3 class="grupo">Guerra, Liga e Raide</h3>' + "".join(blocos)


def _pref(p: str | None) -> str:
    return {"in": "🟢", "out": "🔴"}.get(p, "")


def _secao_liga_inscricao(li: dict, wa: str | None) -> str:
    """
    Antes da Liga: confere a lista do WhatsApp (nome reconhecido, preferência de guerra).
    Durante a Liga: elenco com o resultado de cada rodada e sugestão de troca.
    """
    corpo = ""
    if not li["em_liga"]:
        titulares = [i for i in li["inscritos"] if not i["reserva"]]
        corpo += (f'<div class="sub">{len(titulares)} de {li["vagas"]} vagas · lista de '
                  f'<code>manual/liga_inscritos.txt</code></div>' + _barra(len(titulares), li["vagas"]))
        itens = []
        for i in li["inscritos"]:
            avisos = []
            if i["pref"] == "out":
                avisos.append("preferência de guerra 🔴")
            if i["ambiguo"]:
                avisos.append(f'confira: "{i["texto"]}"')
            itens.append((f'{_pref(i["pref"])} {i["nome"]}'.strip(),
                          f'CV{i["cv"]}' + (" · reserva" if i["reserva"] else "") + ("" if not avisos else " · " + "; ".join(avisos)),
                          "x" if i["pref"] == "out" else "w" if avisos else ""))
        corpo += _lista(itens, "Lista vazia")
        if li["nao_encontrados"]:
            corpo += ('<p class="nota" style="color:var(--verm)">Não achei no clã: '
                      + _e(", ".join(li["nao_encontrados"])) + " (saiu ou nome diferente?)</p>")
        corpo += '<p class="nota">🟢/🔴 = preferência de guerra marcada no perfil do jogador.</p>'
        return _secao("🏅 Inscrição da Liga", "Próxima Liga", "vivo", corpo, wa)

    # Durante a Liga
    sug = li["sugestao"]
    if sug and (sug["tirar"] or sug["colocar"]):
        corpo += '<div class="sub"><b>Sugestão para a próxima escalação</b></div>'
        corpo += _lista([(e["nome"], f'CV{e["cv"]} · {e["faltas"]} falta(s) · tirar', "x") for e in sug["tirar"]]
                        + [(f'{_pref(e["pref"])} {e["nome"]}'.strip(), f'CV{e["cv"]} · reserva sem falta · colocar', "g")
                           for e in sug["colocar"]])
    linhas = "".join(
        f'<div class="membro"><div class="topo"><span>{_pref(e["pref"])} {_e(e["nome"])}</span>'
        f'<span class="{"st-risco" if e["faltas"] else "st-em_dia"}">CV{e["cv"]} · {e["estrelas"]} ⭐</span></div>'
        f'<div class="tl"><span><b>Rodadas</b>{"".join(f"<i class={chr(34)}{r}{chr(34)}></i>" for r in e["rodadas"])}</span></div></div>'
        for e in li["elenco"]
    )
    corpo += f'<details><summary>Elenco por rodada ({len(li["elenco"])})</summary>{linhas}</details>'
    avisos = []
    nao_elenco = [i["nome"] for i in li["inscritos"] if i["no_elenco"] is False]
    if nao_elenco:
        avisos.append("Inscritos fora do elenco: " + ", ".join(nao_elenco))
    if li["fora_da_lista"]:
        avisos.append("No elenco sem se inscrever: " + ", ".join(f["nome"] for f in li["fora_da_lista"]))
    if li["nao_encontrados"]:
        avisos.append("Não achei no clã: " + ", ".join(li["nao_encontrados"]))
    corpo += "".join(f'<p class="nota">{_e(x)}</p>' for x in avisos)
    corpo += ('<p class="nota">🟢 atacou · 🔴 faltou · ⚪ fora da escalação · 🟡 rodada de hoje sem ataque.</p>')
    return _secao("🏅 Elenco da Liga", f"{li['n_rodadas']} rodada(s)", "vivo", corpo)


def _bloco_lideranca(a: dict) -> str:
    l = a["lideranca"]
    p = l["promocao"]
    if p["historico_ok"]:
        corpo = _lista([(f["nome"], "em dia e participou", "g") for f in p["membros"]], "Ninguém no critério agora")
    else:
        corpo = (f'<p class="nota">Precisa de {p["dias"]} dias de histórico '
                 f'(registros desde {_e(p["primeiro_registro"])}).</p>')
    blocos = [_secao("⬆️ Sugestão: promover a Ancião", "", "", corpo)]

    corpo = _lista([(r["nome"], f"CV{r['cv']} · heróis {r['percentual']}% da média do CV", "w") for r in l["rushados"]],
                   "Ninguém abaixo do critério")
    corpo += (f'<p class="nota">Soma dos níveis dos heróis abaixo de {a["regras"]["rushado_percentual_herois"]}% '
              'da média dos outros membros do mesmo CV. Critério provisório.</p>')
    blocos.append(_secao("🧱 Possíveis rushados", "", "", corpo))

    reg = a["regras"]
    rec = l["recorrentes"]
    corpo = "".join(
        f'<div class="membro"><div class="topo"><span>{_e(r["nome"])}</span>'
        f'<span class="st-atencao">{r["total"]} falta(s)</span></div>{_linha_do_tempo(r["linhas"])}</div>'
        for r in rec
    ) if rec else '<p class="vazio">✓ Ninguém faltando com frequência</p>'
    corpo += (f'<p class="nota">Quem faltou em {reg["recorrencia_minimo_faltas"]}+ dos últimos '
              f'{reg["recorrencia_ultimos_eventos"]} eventos de algum tipo, mesmo virando o mês. '
              '🟢 cumpriu · 🟠 parcial · 🔴 faltou (toque na bolinha para ver a data).</p>')
    blocos.append(_secao("🔁 Faltas recorrentes", f"últimos {reg['recorrencia_ultimos_eventos']}", "", corpo))

    hist = l["historico_mensal"]
    corpo = "".join(
        f'<div class="membro"><div class="topo"><span>{_e(r["nome"])}</span>'
        f'<span>{" ".join(_e(m["mes"]) + " " + STATUS[m["status"]]["emoji"] for m in r["linha"])}</span></div>'
        f'<div class="faltas">Último ({_e(r["ultimo"]["mes_txt"])}, {r["ultimo"]["pontos"]} pt): '
        f'{_e("; ".join(r["ultimo"]["motivos"]))}</div></div>'
        for r in hist
    ) if hist else '<p class="vazio">✓ Ninguém repetindo mês a mês</p>'
    corpo += ('<p class="nota">Meses em que a pessoa não ficou em dia (🟡 atenção, 🔴 conversar). Aparece quem '
              'já chegou em "conversar" ou ficou fora do em dia em 2+ meses. Fica guardado mesmo depois '
              'que as faltas zeram no dia 1.</p>')
    blocos.append(_secao("📒 Histórico mensal", "", "", corpo))

    mov = l["movimentacao"]
    corpo = _lista([(e["nome"], f"{e['tipo']} em {e['data'][8:10]}/{e['data'][5:7]}", "g" if e["tipo"] == "entrou" else "x")
                    for e in mov], "Sem movimentação nos últimos 7 dias")
    blocos.append(_secao("🔁 Entradas e saídas", "7 dias", "", corpo))
    return '<h3 class="grupo">Para a liderança</h3>' + "".join(blocos)


def _botao_atualizar(a: dict) -> str:
    """
    Uma página estática não consegue disparar o GitHub Actions sozinha (precisaria
    de um token, que ficaria exposto). O botão leva à página do workflow, onde
    quem administra o repositório clica em "Run workflow".
    """
    if not a.get("url_atualizar"):
        return ""
    return (f'<p class="nota" style="text-align:center;margin:-8px 0 14px">'
            f'<a href="{_e(a["url_atualizar"])}" target="_blank" rel="noopener" style="color:var(--azul)">'
            f'🔄 Atualizar dados agora</a> (só administradores do repositório)</p>')


# ---------------------------------------------------------------------------
# Página
# ---------------------------------------------------------------------------

def gerar_html(a: dict, texto_whatsapp: str, blocos_whatsapp: dict[str, str],
               cobrancas: dict[str, dict] | None = None) -> str:
    cobrancas = cobrancas or {}
    fuso, c = a["fuso"], a["cla"]
    escudo = f'<img src="{_e(c["escudo"])}" alt="" onerror="this.remove()">' if c["escudo"] else ""
    link_wa = _link_wa(texto_whatsapp)
    # JSON dentro de <script> precisa escapar "</" para não fechar a tag
    texto_json = json.dumps(texto_whatsapp, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>{_e(c['nome'])} · Painel do clã</title>
<style>{CSS}</style></head><body><main>
<header>{escudo}<div><h1>{_e(c['nome'])}</h1>
<div class="sub">{_e(c['tag'])} · nível {c['nivel']} · dados de {fmt_data(a['coletado_em'], fuso)}</div></div></header>
<div class="kpis">
<div class="kpi"><b>{c['membros']}/50</b><span>membros</span></div>
<div class="kpi"><b>{_e(c['liga_guerra'])}</b><span>liga de guerra</span></div>
<div class="kpi"><b>{c['sequencia']}</b><span>vitórias seguidas</span></div>
</div>
<div class="acoes"><a class="btn wa" href="{_e(link_wa)}" target="_blank" rel="noopener">Enviar resumo geral</a>
<button class="btn cp" id="copiar">Copiar mensagem</button></div>
{_botao_atualizar(a)}
{_bloco_destaques(a, blocos_whatsapp)}
{_bloco_situacao(a, blocos_whatsapp)}
{_bloco_eventos(a, blocos_whatsapp, cobrancas)}
{_bloco_lideranca(a)}
<footer>Dados da API oficial do Clash of Clans · atualiza de hora em hora</footer>
</main>
<script type="application/json" id="wa-texto">{texto_json}</script>
<script>{JS}</script>
</body></html>
"""
