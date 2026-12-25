"""
Gera o RELATORIO.md a partir dos JSON salvos em dados/.

Não chama a API: dá para rodar offline, quantas vezes quiser, depois
de uma coleta. Cada seção aplica uma regra do clã configurada em
config.json -> "regras".
"""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Valores usados se o config.json não definir a regra
REGRAS_PADRAO = {
    "guerra_prazo_primeiro_ataque_horas": 12,
    "doacao_alerta_recebeu_acima": 500,
    "doacao_alerta_doou_abaixo": 100,
    "dias_inatividade": 7,
}

ESTADOS_GUERRA = {
    "notInWar": "Fora de guerra",
    "preparation": "Dia de preparação",
    "inWar": "Dia de batalha",
    "warEnded": "Guerra encerrada",
    "indisponivel": "Indisponível (registro de guerra privado?)",
}


# ---------------------------------------------------------------------------
# Auxiliares
# ---------------------------------------------------------------------------

def _ler(caminho: Path, padrao=None):
    if not caminho.exists():
        return padrao
    return json.loads(caminho.read_text(encoding="utf-8"))


def _data_api(texto: str | None) -> datetime | None:
    """A API usa datas no formato 20261225T141500.000Z (sempre UTC)."""
    if not texto:
        return None
    return datetime.strptime(texto, "%Y%m%dT%H%M%S.%fZ").replace(tzinfo=timezone.utc)


def _fmt(dt: datetime | None, fuso: int) -> str:
    if not dt:
        return "-"
    return dt.astimezone(timezone(timedelta(hours=fuso))).strftime("%d/%m %H:%M")


def _tabela(cabecalho: list[str], linhas: list[list]) -> str:
    if not linhas:
        return "_Nada a apontar._\n"
    saida = ["| " + " | ".join(cabecalho) + " |", "|" + "---|" * len(cabecalho)]
    for linha in linhas:
        saida.append("| " + " | ".join(str(c) for c in linha) + " |")
    return "\n".join(saida) + "\n"


def _lados(guerra: dict, tag_cla: str) -> tuple[dict, dict]:
    """
    Devolve (nosso lado, adversário). Na Liga, o nosso clã pode vir
    tanto em "clan" quanto em "opponent" no JSON.
    """
    if guerra.get("opponent", {}).get("tag") == tag_cla:
        return guerra["opponent"], guerra["clan"]
    return guerra.get("clan", {}), guerra.get("opponent", {})


def _analisar_guerra(guerra: dict, tag_cla: str, ataques_esperados: int) -> list[dict]:
    """Para cada membro escalado: ataques feitos, estrelas e se respeitou o espelho."""
    nosso, adversario = _lados(guerra, tag_cla)
    espelho_por_posicao = {m["mapPosition"]: m for m in adversario.get("members", [])}
    resultado = []
    for m in sorted(nosso.get("members", []), key=lambda x: x["mapPosition"]):
        ataques = sorted(m.get("attacks", []), key=lambda a: a["order"])
        espelho = espelho_por_posicao.get(m["mapPosition"])
        fora_espelho = bool(ataques and espelho and ataques[0]["defenderTag"] != espelho["tag"])
        resultado.append({
            "posicao": m["mapPosition"], "nome": m["name"], "tag": m["tag"],
            "feitos": len(ataques), "esperados": ataques_esperados,
            "estrelas": sum(a["stars"] for a in ataques),
            "fora_espelho": fora_espelho,
        })
    return resultado


# ---------------------------------------------------------------------------
# Seções do relatório
# ---------------------------------------------------------------------------

def _secao_cla(cla: dict) -> str:
    liga = (cla.get("warLeague") or {}).get("name", "-")
    capital = (cla.get("capitalLeague") or {}).get("name", "-")
    return (
        f"## {cla['name']} ({cla['tag']})\n\n"
        f"- Nível {cla.get('clanLevel')} · {cla.get('members')}/50 membros\n"
        f"- Liga de guerra: {liga} · Liga da capital: {capital}\n"
        f"- Guerras: {cla.get('warWins', 0)} vitórias, sequência atual {cla.get('warWinStreak', 0)}\n"
    )


def _secao_guerra_atual(guerra: dict, tag_cla: str, regras: dict, fuso: int, agora: datetime) -> str:
    estado = guerra.get("state", "indisponivel")
    texto = f"## Guerra atual — {ESTADOS_GUERRA.get(estado, estado)}\n\n"
    if estado not in ("preparation", "inWar", "warEnded"):
        return texto + "_Sem guerra em andamento._\n"

    _, adversario = _lados(guerra, tag_cla)
    inicio = _data_api(guerra.get("startTime"))
    fim = _data_api(guerra.get("endTime"))
    texto += f"Contra **{adversario.get('name')}** · batalha de {_fmt(inicio, fuso)} a {_fmt(fim, fuso)}\n\n"
    if estado == "preparation":
        return texto + "_Ainda em preparação: confira se todos estão com o castelo de guerra cheio._\n"

    prazo_h = regras["guerra_prazo_primeiro_ataque_horas"]
    prazo_estourado = inicio and agora > inicio + timedelta(hours=prazo_h)
    linhas = []
    for m in _analisar_guerra(guerra, tag_cla, guerra.get("attacksPerMember", 2)):
        pendencias = []
        if m["feitos"] == 0 and prazo_estourado:
            pendencias.append(f"passou do prazo de {prazo_h}h sem atacar")
        elif m["feitos"] == 0:
            pendencias.append("ainda não atacou")
        elif m["feitos"] < m["esperados"]:
            pendencias.append("falta ataque")
        if m["fora_espelho"]:
            pendencias.append("1º ataque fora do espelho")
        if pendencias:
            linhas.append([m["posicao"], m["nome"], f"{m['feitos']}/{m['esperados']}", "; ".join(pendencias)])
    return texto + _tabela(["#", "Membro", "Ataques", "Pendência"], linhas)


def _secao_ultima_guerra(pasta: Path, tag_cla: str) -> str:
    arquivos = sorted((pasta / "historico" / "guerras").glob("*.json"), reverse=True)
    encerradas = [g for g in (_ler(a) for a in arquivos) if g.get("state") == "warEnded"]
    texto = "## Última guerra encerrada\n\n"
    if not encerradas:
        return texto + "_Nenhuma guerra encerrada no histórico ainda._\n"
    guerra = encerradas[0]
    nosso, adversario = _lados(guerra, tag_cla)
    texto += (f"Contra **{adversario.get('name')}** · {nosso.get('stars')} x {adversario.get('stars')} estrelas\n\n")
    linhas = []
    for m in _analisar_guerra(guerra, tag_cla, guerra.get("attacksPerMember", 2)):
        faltas = []
        if m["feitos"] == 0:
            faltas.append("nenhum ataque")
        elif m["feitos"] < m["esperados"]:
            faltas.append("só 1 ataque")
        if m["fora_espelho"]:
            faltas.append("1º fora do espelho")
        if faltas:
            linhas.append([m["posicao"], m["nome"], f"{m['feitos']}/{m['esperados']}", "; ".join(faltas)])
    return texto + _tabela(["#", "Membro", "Ataques", "Falta"], linhas)


def _secao_liga(pasta: Path, tag_cla: str) -> str:
    grupo = _ler(pasta / "atual" / "liga.json", {})
    texto = "## Liga de Guerra de Clãs\n\n"
    if not grupo or grupo.get("state") == "fora_da_liga":
        return texto + "_O clã não está numa Liga agora._\n"

    pasta_temp = pasta / "historico" / "liga" / grupo.get("season", "")
    por_membro: dict[str, dict] = {}
    for arquivo in sorted(pasta_temp.glob("*.json")):
        guerra = _ler(arquivo)
        if guerra.get("state") not in ("inWar", "warEnded"):
            continue
        encerrada = guerra["state"] == "warEnded"
        for m in _analisar_guerra(guerra, tag_cla, 1):
            info = por_membro.setdefault(m["tag"], {"nome": m["nome"], "escalado": 0, "feitos": 0, "faltas": 0, "estrelas": 0})
            info["escalado"] += 1
            info["feitos"] += m["feitos"]
            info["estrelas"] += m["estrelas"]
            if encerrada and m["feitos"] == 0:
                info["faltas"] += 1

    texto += f"Temporada {grupo.get('season')} · situação: {grupo.get('state')}\n\n"
    linhas = [
        [i["nome"], i["escalado"], i["feitos"], i["estrelas"], i["faltas"] or ""]
        for i in sorted(por_membro.values(), key=lambda x: (-x["faltas"], -x["estrelas"]))
    ]
    return texto + _tabela(["Membro", "Escalado", "Ataques", "Estrelas", "Faltas"], linhas)


def _secao_raide(pasta: Path, cla: dict, fuso: int) -> str:
    temporadas = _ler(pasta / "atual" / "raides.json", {}).get("items", [])
    texto = "## Capital do clã / Raide\n\n"
    if not temporadas:
        return texto + "_Sem dados de Raide._\n"
    raide = temporadas[0]
    andamento = "em andamento" if raide.get("state") == "ongoing" else "encerrado"
    texto += (f"Raide de {_fmt(_data_api(raide.get('startTime')), fuso)} a "
              f"{_fmt(_data_api(raide.get('endTime')), fuso)} · {andamento} · "
              f"{raide.get('capitalTotalLoot', 0)} de ouro da capital saqueado\n\n")

    participantes = {m["tag"]: m for m in raide.get("members", [])}
    linhas = []
    for membro in cla.get("memberList", []):
        p = participantes.get(membro["tag"])
        if not p:
            linhas.append([membro["name"], "0", "não participou"])
            continue
        limite = p.get("attackLimit", 5) + p.get("bonusAttackLimit", 0)
        if p.get("attacks", 0) < limite:
            linhas.append([membro["name"], f"{p['attacks']}/{limite}", "não usou todos os ataques"])
    return texto + _tabela(["Membro", "Ataques", "Pendência"], linhas)


def _secao_doacoes(cla: dict, regras: dict) -> str:
    limite_recebeu = regras["doacao_alerta_recebeu_acima"]
    limite_doou = regras["doacao_alerta_doou_abaixo"]
    linhas = [
        [m["name"], m.get("donations", 0), m.get("donationsReceived", 0)]
        for m in cla.get("memberList", [])
        if m.get("donationsReceived", 0) > limite_recebeu and m.get("donations", 0) < limite_doou
    ]
    return (f"## Doações da temporada\n\nRecebeu mais de {limite_recebeu} e doou menos de {limite_doou}:\n\n"
            + _tabela(["Membro", "Doou", "Recebeu"], linhas))


def _secao_inatividade(pasta: Path, cla: dict, regras: dict, agora: datetime) -> str:
    """
    A API não informa o último login. Aproximação: se troféus e doações
    de um membro não mudaram em N dias, provavelmente ele não jogou.
    """
    dias = regras["dias_inatividade"]
    texto = f"## Possível inatividade ({dias}+ dias sem mudança)\n\n"
    alvo = (agora - timedelta(days=dias)).strftime("%Y-%m-%d")
    arquivos = sorted((pasta / "historico" / "membros").glob("*.json"))
    antigos = [a for a in arquivos if a.stem <= alvo]
    if not antigos:
        primeiro = arquivos[0].stem if arquivos else "nenhum"
        return texto + f"_Histórico insuficiente (primeiro registro: {primeiro})._\n"

    antes = {m["tag"]: m for m in _ler(antigos[-1])["membros"]}
    campos = ("trofeus", "trofeus_construtor", "doou", "recebeu")
    linhas = []
    for m in cla.get("memberList", []):
        a = antes.get(m["tag"])
        if not a:
            continue  # entrou depois da data comparada
        agora_vals = (m.get("trophies"), m.get("builderBaseTrophies"), m.get("donations"), m.get("donationsReceived"))
        if agora_vals == tuple(a[c] for c in campos):
            linhas.append([m["name"], m.get("role"), antigos[-1].stem])
    return texto + _tabela(["Membro", "Cargo", "Sem mudança desde"], linhas)


# ---------------------------------------------------------------------------
# Montagem final
# ---------------------------------------------------------------------------

def gerar_relatorio(cfg) -> Path:
    pasta = cfg.pasta_dados
    cla = _ler(pasta / "atual" / "cla.json")
    if not cla:
        raise SystemExit("Sem dados coletados ainda. Rode: python monitor.py coletar")

    regras = {**REGRAS_PADRAO, **cfg.regras}
    fuso = cfg.fuso_horario_utc
    agora = datetime.now(timezone.utc)
    guerra = _ler(pasta / "atual" / "guerra.json", {})

    partes = [
        f"# Relatório do clã\n\n_Atualizado em {_fmt(agora, fuso)} (UTC{fuso:+d}) · "
        f"dados de {_fmt(datetime.fromisoformat(cla['_coletado_em']), fuso)}_\n",
        _secao_cla(cla),
        _secao_guerra_atual(guerra, cfg.clan_tag, regras, fuso, agora),
        _secao_ultima_guerra(pasta, cfg.clan_tag),
        _secao_liga(pasta, cfg.clan_tag),
        _secao_raide(pasta, cla, fuso),
        _secao_doacoes(cla, regras),
        _secao_inatividade(pasta, cla, regras, agora),
        "## Jogos do clã\n\n_A API oficial não informa pontos dos Jogos do Clã: "
        "essa cobrança continua manual._\n",
    ]
    cfg.arquivo_relatorio.write_text("\n".join(partes), encoding="utf-8")
    return cfg.arquivo_relatorio
