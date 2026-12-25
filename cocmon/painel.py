"""
Gera docs/index.html: um painel de uma página só, para o GitHub Pages.

- HTML + CSS + um pouco de JavaScript, tudo num arquivo (sem bibliotecas).
- Pensado primeiro para celular.
- Tem botões para copiar a mensagem do WhatsApp ou abrir o WhatsApp já
  com o texto pronto para escolher o grupo.

Todo texto vindo da API (nomes de membros, clãs) passa por html.escape,
porque nomes de jogadores podem ter qualquer caractere.
"""

import json
from html import escape
from urllib.parse import quote

from .analise import fmt_data
from .relatorio import RESULTADO_TXT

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
.acoes{display:flex;gap:8px;margin-bottom:14px}
.btn{flex:1;border:0;border-radius:12px;padding:12px;font:600 14px system-ui;cursor:pointer;text-align:center;text-decoration:none}
.btn.wa{background:#25d366;color:#08210f}.btn.cp{background:var(--card);color:var(--txt);border:1px solid var(--line)}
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
li.x .m{color:var(--verm)}li.w .m{color:var(--lar)}
.vazio{color:var(--verde);margin:10px 0 0;font-size:14px}.nota{color:var(--sub);font-size:13px;margin:8px 0 0}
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


def _e(texto) -> str:
    return escape(str(texto))


def _lista(itens: list[tuple[str, str, str]]) -> str:
    """itens = [(nome, detalhe, classe)], classe 'x' (vermelho) ou 'w' (laranja)."""
    if not itens:
        return '<p class="vazio">✓ Nada a apontar</p>'
    return "<ul>" + "".join(
        f'<li class="{cls}"><span class="n">{_e(n)}</span><span class="m">{_e(d)}</span></li>'
        for n, d, cls in itens
    ) + "</ul>"


def _barra(feito: int, total: int) -> str:
    pct = round(100 * feito / total) if total else 0
    return f'<div class="barra"><i style="width:{pct}%"></i></div>'


def _secao(titulo: str, etiqueta: str, classe: str, corpo: str) -> str:
    return f'<section><h2>{_e(titulo)} <span class="tag {classe}">{_e(etiqueta)}</span></h2>{corpo}</section>'


def _pendencias_guerra(pendencias: list[dict]) -> list[tuple[str, str, str]]:
    return [(f"#{p['posicao']} {p['nome']}", "; ".join(p["motivos"]), "x" if p["feitos"] == 0 else "w")
            for p in pendencias]


def gerar_html(a: dict, texto_whatsapp: str) -> str:
    fuso, c = a["fuso"], a["cla"]
    blocos = []

    # Guerra em andamento
    g = a["guerra_atual"]
    if g["ativa"]:
        corpo = (f'<div class="placar">{g["estrelas_nos"]} x {g["estrelas_eles"]} ⭐ '
                 f'<small>contra {_e(g["adversario"])}</small></div>'
                 f'<div class="sub">Ataques {g["ataques_feitos"]}/{g["ataques_total"]} · termina {fmt_data(g["fim"], fuso)}</div>'
                 + _barra(g["ataques_feitos"], g["ataques_total"]))
        corpo += (_lista(_pendencias_guerra(g["pendencias"])) if g["estado"] == "inWar"
                  else '<p class="nota">Preparação: encham o castelo de guerra.</p>')
        blocos.append(_secao("Guerra", g["estado_txt"], "vivo", corpo))

    # Última guerra encerrada
    u = a["ultima_guerra"]
    if u:
        corpo = (f'<div class="placar">{u["estrelas_nos"]} x {u["estrelas_eles"]} ⭐ '
                 f'<small>contra {_e(u["adversario"])} · {fmt_data(u["fim"], fuso, "%d/%m")}</small></div>'
                 + _lista(_pendencias_guerra(u["pendencias"])))
        classe = {"vitoria": "ok", "derrota": "ruim", "empate": ""}[u["resultado"]]
        blocos.append(_secao("Última guerra", RESULTADO_TXT[u["resultado"]], classe, corpo))

    # Liga
    liga = a["liga"]
    if liga:
        itens = [(m["nome"], f"{m['faltas']} falta(s) · {m['estrelas']} ⭐", "x") for m in liga["membros"] if m["faltas"]]
        blocos.append(_secao(f"Liga {liga['temporada']}", liga["estado"], "vivo", _lista(itens)))

    # Raide em andamento
    r = a["raide_atual"]
    if r:
        corpo = (f'<div class="sub">{r["participantes"]} de {r["total_membros"]} já atacaram · '
                 f'{r["saque"]:,} de ouro · até {fmt_data(r["fim"], fuso)}</div>'.replace(",", ".")
                 + _barra(r["participantes"], r["total_membros"]))
        blocos.append(_secao("Raide", "Em andamento", "vivo", corpo))

    # Último raide encerrado
    r = a["raide_encerrado"]
    if r:
        itens = [(n, "não participou", "x") for n in r["nao_participou"]]
        itens += [(i["nome"], f"{i['feitos']}/{i['limite']} ataques", "w") for i in r["incompletos"]]
        corpo = (f'<div class="sub">{fmt_data(r["inicio"], fuso, "%d/%m")} a {fmt_data(r["fim"], fuso, "%d/%m")} · '
                 f'{r["participantes"]} participantes · {r["saque"]:,} de ouro</div>'.replace(",", ".") + _lista(itens))
        blocos.append(_secao("Último raide", "Encerrado", "", corpo))

    # Doações
    reg = a["regras"]
    itens = [(d["nome"], f"doou {d['doou']} · recebeu {d['recebeu']}", "w") for d in a["doacoes"]]
    blocos.append(_secao("Doações", "Temporada", "",
                         f'<div class="sub">Recebeu mais de {reg["doacao_alerta_recebeu_acima"]} e doou menos de '
                         f'{reg["doacao_alerta_doou_abaixo"]}</div>' + _lista(itens)))

    # Inatividade
    i = a["inatividade"]
    corpo = (_lista([(m["nome"], f"sem mudança desde {i['desde']}", "x") for m in i["membros"]]) if i["suficiente"]
             else f'<p class="nota">Histórico ainda curto (desde {_e(i["primeiro"])}). Precisa de {i["dias"]} dias.</p>')
    blocos.append(_secao("Possível inatividade", f"{i['dias']}+ dias", "", corpo))

    blocos.append(_secao("Jogos do clã", "Manual", "",
                         '<p class="nota">A API oficial não informa os pontos. Confiram no jogo.</p>'))

    escudo = f'<img src="{_e(c["escudo"])}" alt="" onerror="this.remove()">' if c["escudo"] else ""
    link_wa = "https://wa.me/?text=" + quote(texto_whatsapp)
    # JSON dentro de <script> precisa escapar "</" para não fechar a tag
    texto_json = json.dumps(texto_whatsapp, ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>{_e(c['nome'])} · Painel do clã</title>
<style>{CSS}</style></head><body><main>
<header>{escudo}<div><h1>{_e(c['nome'])}</h1>
<div class="sub">{_e(c['tag'])} · nível {c['nivel']} · atualizado {fmt_data(a['agora'], fuso)}</div></div></header>
<div class="kpis">
<div class="kpi"><b>{c['membros']}/50</b><span>membros</span></div>
<div class="kpi"><b>{_e(c['liga_guerra'])}</b><span>liga de guerra</span></div>
<div class="kpi"><b>{c['sequencia']}</b><span>vitórias seguidas</span></div>
</div>
<div class="acoes"><a class="btn wa" href="{_e(link_wa)}" target="_blank" rel="noopener">Enviar no WhatsApp</a>
<button class="btn cp" id="copiar">Copiar mensagem</button></div>
{''.join(blocos)}
<footer>Dados da API oficial do Clash of Clans · atualiza de hora em hora</footer>
</main>
<script type="application/json" id="wa-texto">{texto_json}</script>
<script>{JS}</script>
</body></html>
"""
