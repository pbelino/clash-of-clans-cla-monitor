"""
Análise dos dados salvos em dados/ — o "cérebro" do monitor.

Lê os JSON (offline, sem chamar a API), aplica as regras do config.json
e devolve um dicionário com tudo já mastigado. Quem desenha a saída
(Markdown, WhatsApp, HTML) só consome esse dicionário.

Em termos de .NET: isto é a camada de serviço/regra de negócio, e os
geradores de saída (relatorio.py, painel.py) são as "views".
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

def ler_json(caminho: Path, padrao=None):
    if not caminho.exists():
        return padrao
    return json.loads(caminho.read_text(encoding="utf-8"))


def data_api(texto: str | None) -> datetime | None:
    """A API usa datas no formato 20261225T141500.000Z (sempre UTC)."""
    if not texto:
        return None
    return datetime.strptime(texto, "%Y%m%dT%H%M%S.%fZ").replace(tzinfo=timezone.utc)


def fmt_data(dt: datetime | None, fuso: int, formato: str = "%d/%m %H:%M") -> str:
    """Formata uma data UTC no fuso do clã (ex.: -3 = Brasília)."""
    if not dt:
        return "-"
    return dt.astimezone(timezone(timedelta(hours=fuso))).strftime(formato)


LIGAS_PT = {"Bronze": "Bronze", "Silver": "Prata", "Gold": "Ouro", "Crystal": "Cristal",
            "Master": "Mestre", "Champion": "Campeão", "Unranked": "Sem liga"}


def liga_pt(nome: str | None) -> str:
    """'Crystal League II' -> 'Cristal II' (a API devolve os nomes em inglês)."""
    if not nome:
        return "-"
    nome = nome.replace(" League", "")
    for en, pt in LIGAS_PT.items():
        nome = nome.replace(en, pt)
    return nome


def _lados(guerra: dict, tag_cla: str) -> tuple[dict, dict]:
    """
    Devolve (nosso lado, adversário). Na Liga, o nosso clã pode vir
    tanto em "clan" quanto em "opponent" no JSON.
    """
    if guerra.get("opponent", {}).get("tag") == tag_cla:
        return guerra["opponent"], guerra["clan"]
    return guerra.get("clan", {}), guerra.get("opponent", {})


def _membros_da_guerra(guerra: dict, tag_cla: str, ataques_esperados: int) -> list[dict]:
    """Para cada membro escalado: ataques feitos, estrelas e se respeitou o espelho."""
    nosso, adversario = _lados(guerra, tag_cla)
    espelho_por_posicao = {m["mapPosition"]: m for m in adversario.get("members", [])}
    resultado = []
    for m in sorted(nosso.get("members", []), key=lambda x: x["mapPosition"]):
        ataques = sorted(m.get("attacks", []), key=lambda a: a["order"])
        espelho = espelho_por_posicao.get(m["mapPosition"])
        resultado.append({
            "posicao": m["mapPosition"], "nome": m["name"], "tag": m["tag"],
            "feitos": len(ataques), "esperados": ataques_esperados,
            "estrelas": sum(a["stars"] for a in ataques),
            "fora_espelho": bool(ataques and espelho and ataques[0]["defenderTag"] != espelho["tag"]),
        })
    return resultado


def _placar(guerra: dict, tag_cla: str) -> dict:
    """Estrelas, destruição e resultado (vitória/derrota/empate) do nosso ponto de vista."""
    nosso, adversario = _lados(guerra, tag_cla)
    chave = (nosso.get("stars", 0), nosso.get("destructionPercentage", 0))
    chave_adv = (adversario.get("stars", 0), adversario.get("destructionPercentage", 0))
    resultado = "vitoria" if chave > chave_adv else "derrota" if chave < chave_adv else "empate"
    return {
        "adversario": adversario.get("name", "?"),
        "estrelas_nos": nosso.get("stars", 0), "estrelas_eles": adversario.get("stars", 0),
        "destruicao_nos": round(nosso.get("destructionPercentage", 0), 1),
        "destruicao_eles": round(adversario.get("destructionPercentage", 0), 1),
        "ataques_feitos": nosso.get("attacks", 0),
        "resultado": resultado,
    }


# ---------------------------------------------------------------------------
# Uma função por regra/assunto
# ---------------------------------------------------------------------------

def _guerra_atual(guerra: dict, tag_cla: str, regras: dict, agora: datetime) -> dict | None:
    """Só preenche durante preparação ou batalha. Guerra encerrada vai para _ultima_guerra."""
    estado = guerra.get("state", "indisponivel")
    if estado not in ("preparation", "inWar"):
        return {"estado": estado, "estado_txt": ESTADOS_GUERRA.get(estado, estado), "ativa": False}

    inicio, fim = data_api(guerra.get("startTime")), data_api(guerra.get("endTime"))
    por_membro = guerra.get("attacksPerMember", 2)
    info = {
        "estado": estado, "estado_txt": ESTADOS_GUERRA[estado], "ativa": True,
        "inicio": inicio, "fim": fim, "tamanho": guerra.get("teamSize", 0),
        "ataques_total": guerra.get("teamSize", 0) * por_membro,
        **_placar(guerra, tag_cla), "pendencias": [],
    }
    if estado == "preparation":
        return info

    prazo_h = regras["guerra_prazo_primeiro_ataque_horas"]
    prazo_estourado = bool(inicio and agora > inicio + timedelta(hours=prazo_h))
    for m in _membros_da_guerra(guerra, tag_cla, por_membro):
        motivos = []
        if m["feitos"] == 0:
            motivos.append(f"passou das {prazo_h}h sem atacar" if prazo_estourado else "ainda não atacou")
        elif m["feitos"] < m["esperados"]:
            motivos.append("falta ataque")
        if m["fora_espelho"]:
            motivos.append("1º ataque fora do espelho")
        if motivos:
            info["pendencias"].append({**m, "motivos": motivos})
    return info


def _ultima_guerra(pasta: Path, tag_cla: str) -> dict | None:
    arquivos = sorted((pasta / "historico" / "guerras").glob("*.json"), reverse=True)
    for arquivo in arquivos:
        guerra = ler_json(arquivo)
        if guerra.get("state") != "warEnded":
            continue
        pendencias = []
        for m in _membros_da_guerra(guerra, tag_cla, guerra.get("attacksPerMember", 2)):
            motivos = []
            if m["feitos"] == 0:
                motivos.append("nenhum ataque")
            elif m["feitos"] < m["esperados"]:
                motivos.append("só 1 ataque")
            if m["fora_espelho"]:
                motivos.append("1º fora do espelho")
            if motivos:
                pendencias.append({**m, "motivos": motivos})
        return {"fim": data_api(guerra.get("endTime")), **_placar(guerra, tag_cla),
                "tamanho": guerra.get("teamSize", 0), "pendencias": pendencias}
    return None


def _liga(pasta: Path, tag_cla: str) -> dict | None:
    grupo = ler_json(pasta / "atual" / "liga.json", {})
    if not grupo or grupo.get("state") == "fora_da_liga":
        return None

    por_membro: dict[str, dict] = {}
    for arquivo in sorted((pasta / "historico" / "liga" / grupo.get("season", "")).glob("*.json")):
        guerra = ler_json(arquivo)
        if guerra.get("state") not in ("inWar", "warEnded"):
            continue
        encerrada = guerra["state"] == "warEnded"
        for m in _membros_da_guerra(guerra, tag_cla, 1):
            info = por_membro.setdefault(m["tag"], {"nome": m["nome"], "escalado": 0, "feitos": 0, "faltas": 0, "estrelas": 0})
            info["escalado"] += 1
            info["feitos"] += m["feitos"]
            info["estrelas"] += m["estrelas"]
            if encerrada and m["feitos"] == 0:
                info["faltas"] += 1
    return {
        "temporada": grupo.get("season"), "estado": grupo.get("state"),
        "membros": sorted(por_membro.values(), key=lambda x: (-x["faltas"], -x["estrelas"])),
    }


def _raides(pasta: Path, cla: dict) -> tuple[dict | None, dict | None]:
    """
    Devolve (raide em andamento, último raide encerrado).
    Só se cobra o encerrado; do atual mostramos apenas o andamento.
    """
    membros_cla = cla.get("memberList", [])

    def resumir(raide: dict) -> dict:
        participantes = {m["tag"]: m for m in raide.get("members", [])}
        nao_participou, incompletos = [], []
        for membro in membros_cla:
            p = participantes.get(membro["tag"])
            if not p:
                nao_participou.append(membro["name"])
                continue
            limite = p.get("attackLimit", 5) + p.get("bonusAttackLimit", 0)
            if p.get("attacks", 0) < limite:
                incompletos.append({"nome": membro["name"], "feitos": p["attacks"], "limite": limite})
        return {
            "inicio": data_api(raide.get("startTime")), "fim": data_api(raide.get("endTime")),
            "saque": raide.get("capitalTotalLoot", 0),
            "participantes": len(participantes), "total_membros": len(membros_cla),
            "nao_participou": nao_participou, "incompletos": incompletos,
        }

    atual = ler_json(pasta / "atual" / "raides.json", {}).get("items", [])
    em_andamento = resumir(atual[0]) if atual and atual[0].get("state") == "ongoing" else None

    # Só cobra o encerrado se temos a lista de quem atacou. A API não manda
    # essa lista depois que o Raide acaba, então ela vem do que a coleta
    # guardou enquanto ele estava em andamento (ver coleta.py).
    encerrado = None
    for arquivo in sorted((pasta / "historico" / "raides").glob("*.json"), reverse=True):
        raide = ler_json(arquivo)
        if raide.get("state") == "ended" and raide.get("members"):
            encerrado = resumir(raide)
            break
    return em_andamento, encerrado


def _doacoes(cla: dict, regras: dict) -> list[dict]:
    return [
        {"nome": m["name"], "doou": m.get("donations", 0), "recebeu": m.get("donationsReceived", 0)}
        for m in cla.get("memberList", [])
        if m.get("donationsReceived", 0) > regras["doacao_alerta_recebeu_acima"]
        and m.get("donations", 0) < regras["doacao_alerta_doou_abaixo"]
    ]


def _inatividade(pasta: Path, cla: dict, regras: dict, agora: datetime) -> dict:
    """
    A API não informa o último login. Aproximação: se troféus e doações
    de um membro não mudaram em N dias, provavelmente ele não jogou.
    """
    dias = regras["dias_inatividade"]
    alvo = (agora - timedelta(days=dias)).strftime("%Y-%m-%d")
    arquivos = sorted((pasta / "historico" / "membros").glob("*.json"))
    antigos = [a for a in arquivos if a.stem <= alvo]
    if not antigos:
        return {"dias": dias, "suficiente": False,
                "primeiro": arquivos[0].stem if arquivos else None, "membros": []}

    antes = {m["tag"]: m for m in ler_json(antigos[-1])["membros"]}
    campos = ("trofeus", "trofeus_construtor", "doou", "recebeu")
    parados = []
    for m in cla.get("memberList", []):
        a = antes.get(m["tag"])
        if not a:
            continue  # entrou depois da data comparada
        atuais = (m.get("trophies"), m.get("builderBaseTrophies"), m.get("donations"), m.get("donationsReceived"))
        if atuais == tuple(a[c] for c in campos):
            parados.append({"nome": m["name"], "cargo": m.get("role")})
    return {"dias": dias, "suficiente": True, "desde": antigos[-1].stem, "membros": parados}


# ---------------------------------------------------------------------------
# Ponto de entrada
# ---------------------------------------------------------------------------

def analisar(cfg) -> dict:
    pasta = cfg.pasta_dados
    cla = ler_json(pasta / "atual" / "cla.json")
    if not cla:
        raise SystemExit("Sem dados coletados ainda. Rode: python monitor.py coletar")

    regras = {**REGRAS_PADRAO, **cfg.regras}
    agora = datetime.now(timezone.utc)
    raide_atual, raide_encerrado = _raides(pasta, cla)

    return {
        "agora": agora,
        "coletado_em": datetime.fromisoformat(cla["_coletado_em"]),
        "fuso": cfg.fuso_horario_utc,
        "regras": regras,
        "cla": {
            "nome": cla["name"], "tag": cla["tag"], "nivel": cla.get("clanLevel"),
            "membros": cla.get("members"), "escudo": (cla.get("badgeUrls") or {}).get("medium"),
            "liga_guerra": liga_pt((cla.get("warLeague") or {}).get("name")),
            "liga_capital": liga_pt((cla.get("capitalLeague") or {}).get("name")),
            "vitorias": cla.get("warWins", 0), "sequencia": cla.get("warWinStreak", 0),
        },
        "guerra_atual": _guerra_atual(ler_json(pasta / "atual" / "guerra.json", {}), cfg.clan_tag, regras, agora),
        "ultima_guerra": _ultima_guerra(pasta, cfg.clan_tag),
        "liga": _liga(pasta, cfg.clan_tag),
        "raide_atual": raide_atual,
        "raide_encerrado": raide_encerrado,
        "doacoes": _doacoes(cla, regras),
        "inatividade": _inatividade(pasta, cla, regras, agora),
    }
