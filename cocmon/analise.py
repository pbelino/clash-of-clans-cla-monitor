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
    "destaques_quantidade": 3,
    "promocao_dias_minimos_no_cla": 30,
    "rushado_percentual_herois": 70,
    "whatsapp_mostrar_situacao": True,
    "jogos_meta_pontos": 2000,
    # Faltas recorrentes: olha os últimos N eventos de cada tipo, sem olhar o mês
    "liga_vagas": 15,
    "recorrencia_ultimos_eventos": 4,
    "recorrencia_minimo_faltas": 2,
    # Quanto vale cada tipo de falta e a partir de quantos pontos muda o status.
    "penalidades": {
        "provisorio": True,
        "atencao_a_partir_de": 1,
        "risco_a_partir_de": 3,
        "pesos": {
            "guerra_sem_ataque": 1, "guerra_um_ataque": 1, "fora_espelho": 1,
            "liga_sem_ataque": 1, "raide_ausente": 1, "raide_incompleto": 1,
            "doacao": 1, "inativo": 1, "jogos_abaixo_meta": 1,
        },
    },
}

# Textos de cada tipo de falta (usados em todas as saídas)
FALTAS_TXT = {
    "guerra_sem_ataque": "guerra sem ataque",
    "guerra_um_ataque": "guerra com 1 ataque",
    "fora_espelho": "1º ataque fora do espelho",
    "liga_sem_ataque": "faltou ataque na Liga",
    "raide_ausente": "não participou do Raide",
    "raide_incompleto": "Raide incompleto",
    "doacao": "só recebe tropas",
    "inativo": "possível inatividade",
    "jogos_abaixo_meta": "abaixo da meta nos Jogos do Clã",
}

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]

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
    posicao_do_adversario = {m["tag"]: m["mapPosition"] for m in adversario.get("members", [])}
    resultado = []
    for m in sorted(nosso.get("members", []), key=lambda x: x["mapPosition"]):
        ataques = sorted(m.get("attacks", []), key=lambda a: a["order"])
        espelho = espelho_por_posicao.get(m["mapPosition"])
        resultado.append({
            "posicao": m["mapPosition"], "nome": m["name"], "tag": m["tag"],
            "feitos": len(ataques), "esperados": ataques_esperados,
            "estrelas": sum(a["stars"] for a in ataques),
            "fora_espelho": bool(ataques and espelho and ataques[0]["defenderTag"] != espelho["tag"]),
            # 3 estrelas em base mais forte (posição menor = mais forte no mapa)
            "tres_acima": sum(1 for a in ataques if a["stars"] == 3
                              and posicao_do_adversario.get(a["defenderTag"], 99) < m["mapPosition"]),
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
    hoje = None  # guerra da Liga em batalha agora (para cobrar quem ainda não atacou)
    for arquivo in sorted((pasta / "historico" / "liga" / grupo.get("season", "")).glob("*.json")):
        guerra = ler_json(arquivo)
        if guerra.get("state") not in ("inWar", "warEnded"):
            continue
        encerrada = guerra["state"] == "warEnded"
        if not encerrada:
            _, adversario = _lados(guerra, tag_cla)
            hoje = {"adversario": adversario.get("name", "?"), "fim": data_api(guerra.get("endTime")),
                    "pendentes": [m["nome"] for m in _membros_da_guerra(guerra, tag_cla, 1) if m["feitos"] == 0]}
        for m in _membros_da_guerra(guerra, tag_cla, 1):
            info = por_membro.setdefault(m["tag"], {"nome": m["nome"], "escalado": 0, "feitos": 0, "faltas": 0, "estrelas": 0})
            info["escalado"] += 1
            info["feitos"] += m["feitos"]
            info["estrelas"] += m["estrelas"]
            if encerrada and m["feitos"] == 0:
                info["faltas"] += 1
    estados_liga = {"preparation": "Preparação", "inWar": "Em andamento", "ended": "Encerrada"}
    return {
        "temporada": grupo.get("season"), "estado": estados_liga.get(grupo.get("state"), grupo.get("state")),
        "membros": sorted(por_membro.values(), key=lambda x: (-x["faltas"], -x["estrelas"])),
        "hoje": hoje,
    }


def _normalizar(texto: str) -> str:
    """'Só que sei!' -> 'soquesei' (sem acento, minúsculo, só letras/números, 0 vira o)."""
    import re
    import unicodedata
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", texto).replace("0", "o")


def _achar_membro(texto: str, membros: list[dict]) -> tuple[dict | None, bool]:
    """
    Acha o membro a partir do nome escrito à mão ("rodrigues" -> rodrigues25).
    Devolve (membro ou None, ambiguo). Tenta: igual -> começa com -> contém.
    """
    alvo = _normalizar(texto)
    if len(alvo) < 3:
        return None, False
    normais = [(_normalizar(m["name"]), m) for m in membros]
    for criterio in (lambda n: n == alvo,
                     lambda n: n.startswith(alvo) or alvo.startswith(n),
                     lambda n: alvo in n or n in alvo):
        achados = [m for n, m in normais if n and criterio(n)]
        if achados:
            return achados[0], len(achados) > 1
    return None, False


def _ler_lista_whatsapp(arquivo: Path) -> list[dict]:
    """
    Lê a lista colada do WhatsApp, do jeito que ela vem:
        INSCRIÇÃO DA LIGA
        1 - Belinoide
        2 - só que sei
        13 -
        RESERVAS
        1 - Fulano
    Ignora numeração, linhas vazias e títulos. O que vem depois de uma linha
    com "reserva" é marcado como reserva.
    """
    import re
    if not arquivo.exists():
        return []
    itens, reserva = [], False
    for linha in arquivo.read_text(encoding="utf-8").splitlines():
        if linha.lstrip().startswith("#"):
            continue  # comentário
        texto = re.sub(r"^\s*\d+\s*[-–.):]?\s*", "", linha).strip(" -–*_\t")
        if not texto or not re.search(r"[A-Za-zÀ-ÿ]", texto):
            continue
        if "reserva" in texto.lower():
            reserva = True
            continue
        if "inscri" in texto.lower() or texto.isupper() and "LIGA" in texto:
            continue
        itens.append({"texto": texto, "reserva": reserva})
    return itens


def _liga_inscricao(pasta: Path, pasta_manual: Path, cla: dict, tag_cla: str, regras: dict) -> dict | None:
    """
    Cruza a lista de inscrição do WhatsApp (manual/liga_inscritos.txt) com a API:
    - nome reconhecido? preferência de guerra 🟢/🔴?
    - durante a Liga: está no elenco? como foi em cada rodada? quem trocar?
    """
    lista = _ler_lista_whatsapp(pasta_manual / "liga_inscritos.txt")
    grupo = ler_json(pasta / "atual" / "liga.json", {})
    em_liga = bool(grupo) and grupo.get("state") not in (None, "fora_da_liga")
    if not lista and not em_liga:
        return None

    membros = cla.get("memberList", [])
    jogadores = {j["tag"]: j for j in ler_json(pasta / "atual" / "jogadores.json", {}).get("jogadores", [])}
    def pref(tag):
        return jogadores.get(tag, {}).get("preferencia_guerra")

    # Elenco da temporada (quem foi registrado para a Liga), se ela já começou
    elenco = {}
    if em_liga:
        for c in grupo.get("clans", []):
            if c.get("tag") == tag_cla:
                elenco = {m["tag"]: m for m in c.get("members", [])}

    inscritos, nao_encontrados = [], []
    for item in lista:
        m, ambiguo = _achar_membro(item["texto"], membros)
        if not m:
            nao_encontrados.append(item["texto"])
            continue
        inscritos.append({
            "texto": item["texto"], "tag": m["tag"], "nome": m["name"], "cv": m.get("townHallLevel"),
            "reserva": item["reserva"], "ambiguo": ambiguo, "pref": pref(m["tag"]),
            "no_elenco": (m["tag"] in elenco) if elenco else None,
        })
    tags_inscritos = {i["tag"] for i in inscritos}
    fora_da_lista = [
        {"nome": m["name"], "cv": m.get("townHallLevel"), "pref": pref(t)}
        for t, m in elenco.items() if t not in tags_inscritos
    ]

    # Rodadas: para cada um do elenco, resultado em cada guerra da temporada
    rodadas, atual = [], None
    if em_liga:
        guerras = [ler_json(a) for a in (pasta / "historico" / "liga" / grupo.get("season", "")).glob("*.json")]
        guerras = sorted((g for g in guerras if g.get("state") in ("preparation", "inWar", "warEnded")),
                         key=lambda g: g.get("startTime", ""))
        for g in guerras:
            escalados = {m["tag"]: m for m in _membros_da_guerra(g, tag_cla, 1)}
            rodadas.append({"estado": g["state"], "escalados": escalados})
        atual = next((r for r in reversed(rodadas) if r["estado"] in ("preparation", "inWar")), None)

    def linha_rodadas(tag):
        res = []
        for r in rodadas:
            m = r["escalados"].get(tag)
            if not m:
                res.append("fora")
            elif m["feitos"]:
                res.append("ok")
            else:
                res.append("falta" if r["estado"] == "warEnded" else "pendente")
        return res

    elenco_lista = []
    for t, m in elenco.items():
        linha = linha_rodadas(t)
        elenco_lista.append({"tag": t, "nome": m["name"], "cv": m.get("townHallLevel"), "pref": pref(t),
                             "rodadas": linha, "faltas": linha.count("falta"),
                             "estrelas": sum(r["escalados"][t]["estrelas"] for r in rodadas if t in r["escalados"])})
    elenco_lista.sort(key=lambda e: (-(e["cv"] or 0), e["nome"].lower()))

    # Sugestão para a próxima escalação: sai quem já faltou, entra reserva confiável
    sugestao = None
    if atual:
        tirar = [e for e in elenco_lista if e["tag"] in atual["escalados"] and e["faltas"]]
        colocar = [e for e in elenco_lista if e["tag"] not in atual["escalados"] and not e["faltas"]
                   and e["pref"] != "out"]
        # Quem se inscreveu na lista do WhatsApp vem primeiro; depois por CV (lista já ordenada por CV)
        colocar.sort(key=lambda e: e["tag"] not in tags_inscritos)
        sugestao = {"tirar": tirar, "colocar": colocar[:max(len(tirar), 3)]}

    return {
        "em_liga": em_liga, "vagas": regras["liga_vagas"],
        "inscritos": inscritos, "nao_encontrados": nao_encontrados, "fora_da_lista": fora_da_lista,
        "elenco": elenco_lista, "n_rodadas": len(rodadas), "sugestao": sugestao,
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
        {"tag": m["tag"], "nome": m["name"], "doou": m.get("donations", 0), "recebeu": m.get("donationsReceived", 0)}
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
            parados.append({"tag": m["tag"], "nome": m["name"], "cargo": m.get("role")})
    return {"dias": dias, "suficiente": True, "desde": antigos[-1].stem, "membros": parados}


def _jogos(pasta_manual: Path, cla: dict, regras: dict, agora: datetime) -> dict | None:
    """
    Jogos do Clã. A API não informa os pontos, então eles vêm de um arquivo
    preenchido à mão: manual/jogos_do_cla.json (a partir da tela do jogo).
    Membros do clã que não estiverem no arquivo contam como 0 ponto.
    """
    dados = ler_json(pasta_manual / "jogos_do_cla.json")
    if not dados:
        return None
    fim = datetime.fromisoformat(dados["fim"].replace("Z", "+00:00"))
    inicio = datetime.fromisoformat(dados["inicio"].replace("Z", "+00:00")) if dados.get("inicio") else None
    encerrado = bool(dados.get("encerrado")) or agora >= fim
    meta = regras["jogos_meta_pontos"]

    por_tag = {p["tag"]: p["pontos"] for p in dados.get("pontos", []) if p.get("tag")}
    membros = sorted(
        ({"tag": m["tag"], "nome": m["name"], "pontos": por_tag.get(m["tag"], 0)} for m in cla.get("memberList", [])),
        key=lambda x: (-x["pontos"], x["nome"].lower()),
    )
    return {
        "nome": dados.get("nome", "Jogos do Clã"), "inicio": inicio, "fim": fim, "encerrado": encerrado, "meta": meta,
        "maximo": dados.get("pontos_maximos_por_membro"), "total": dados.get("total_do_cla"),
        "atualizado_em": datetime.fromisoformat(dados["atualizado_em"].replace("Z", "+00:00"))
        if dados.get("atualizado_em") else None,
        "membros": membros,
        "abaixo_meta": [m for m in membros if m["pontos"] < meta],
        "bateram_meta": sum(1 for m in membros if m["pontos"] >= meta),
    }


# ---------------------------------------------------------------------------
# Temporada: faltas, situação de cada membro, destaques e liderança
# ---------------------------------------------------------------------------

def _inicio_temporada(agora: datetime, fuso: int) -> datetime:
    """Temporada = mês atual no fuso do clã. Devolve o dia 1 às 00:00, em UTC."""
    local = agora.astimezone(timezone(timedelta(hours=fuso)))
    return local.replace(day=1, hour=0, minute=0, second=0, microsecond=0).astimezone(timezone.utc)


def _guerras_encerradas_desde(pasta: Path, inicio: datetime) -> tuple[list[dict], list[dict]]:
    """Guerras comuns e da Liga que terminaram a partir de `inicio`."""
    def encerradas(arquivos):
        lista = []
        for arquivo in arquivos:
            g = ler_json(arquivo)
            fim = data_api(g.get("endTime"))
            if g.get("state") == "warEnded" and fim and fim >= inicio:
                lista.append(g)
        return lista

    comuns = encerradas((pasta / "historico" / "guerras").glob("*.json"))
    liga = encerradas((pasta / "historico" / "liga").glob("*/*.json"))
    return comuns, liga


def _fichas(pasta: Path, cla: dict, tag_cla: str, regras: dict, inicio: datetime,
            doacoes: list[dict], inatividade: dict, jogos: dict | None) -> dict[str, dict]:
    """
    Uma "ficha" por membro atual com tudo da temporada: estrelas, ataques,
    se participou de algo e a lista de faltas. É a base do status
    (em dia / atenção / conversar), dos destaques e das sugestões.
    """
    fichas = {
        m["tag"]: {"tag": m["tag"], "nome": m["name"], "cargo": m.get("role"), "cv": m.get("townHallLevel"),
                   "doou": m.get("donations", 0), "estrelas_guerra": 0, "ataques_guerra": 0,
                   "tres_acima": 0, "estrelas_liga": 0, "ataques_liga": 0, "escalado_liga": 0,
                   "pontos_jogos": None, "participou": False, "faltas": []}
        for m in cla.get("memberList", [])
    }

    def falta(tag, tipo, quando):
        if tag in fichas:
            fichas[tag]["faltas"].append({"tipo": tipo, "texto": FALTAS_TXT[tipo], "quando": quando})

    # Quem entrou no clã depois que um Raide/Jogos começou não leva falta por ele.
    # A data de entrada vem do primeiro registro diário em que a pessoa aparece.
    primeira, primeiro_registro = _primeira_aparicao(pasta)

    def entrou_depois(tag, inicio_evento):
        # Quem aparece já no primeiro registro do histórico pode ter entrado antes:
        # na dúvida, conta como presente.
        if not inicio_evento or tag not in primeira or primeira[tag] == primeiro_registro:
            return False
        return primeira[tag] > inicio_evento.strftime("%Y-%m-%d")

    comuns, liga = _guerras_encerradas_desde(pasta, inicio)
    for g in comuns:
        quando = data_api(g.get("endTime"))
        for m in _membros_da_guerra(g, tag_cla, g.get("attacksPerMember", 2)):
            f = fichas.get(m["tag"])
            if not f:
                continue  # já saiu do clã
            f["estrelas_guerra"] += m["estrelas"]
            f["ataques_guerra"] += m["feitos"]
            f["tres_acima"] += m["tres_acima"]
            f["participou"] = f["participou"] or m["feitos"] > 0
            if m["feitos"] == 0:
                falta(m["tag"], "guerra_sem_ataque", quando)
            elif m["feitos"] < m["esperados"]:
                falta(m["tag"], "guerra_um_ataque", quando)
            if m["fora_espelho"]:
                falta(m["tag"], "fora_espelho", quando)

    for g in liga:
        quando = data_api(g.get("endTime"))
        for m in _membros_da_guerra(g, tag_cla, 1):
            f = fichas.get(m["tag"])
            if not f:
                continue
            f["estrelas_liga"] += m["estrelas"]
            f["ataques_liga"] += m["feitos"]
            f["escalado_liga"] += 1
            f["tres_acima"] += m["tres_acima"]
            f["participou"] = f["participou"] or m["feitos"] > 0
            if m["feitos"] == 0:
                falta(m["tag"], "liga_sem_ataque", quando)

    # Raides encerrados na temporada (só os que têm a lista de quem atacou)
    for arquivo in (pasta / "historico" / "raides").glob("*.json"):
        r = ler_json(arquivo)
        fim = data_api(r.get("endTime"))
        if r.get("state") != "ended" or not r.get("members") or not fim or fim < inicio:
            continue
        participantes = {m["tag"]: m for m in r["members"]}
        inicio_raide = data_api(r.get("startTime"))
        for tag, f in fichas.items():
            p = participantes.get(tag)
            if not p:
                if not entrou_depois(tag, inicio_raide):
                    falta(tag, "raide_ausente", fim)
            else:
                f["participou"] = True
                if p.get("attacks", 0) < p.get("attackLimit", 5) + p.get("bonusAttackLimit", 0):
                    falta(tag, "raide_incompleto", fim)

    # Jogos do Clã (manual): pontos sempre aparecem; a falta só conta depois que acabam
    if jogos:
        for m in jogos["membros"]:
            f = fichas.get(m["tag"])
            if not f:
                continue
            f["pontos_jogos"] = m["pontos"]
            f["participou"] = f["participou"] or m["pontos"] > 0
            if (jogos["encerrado"] and jogos["fim"] >= inicio and m["pontos"] < jogos["meta"]
                    and not entrou_depois(m["tag"], jogos["inicio"])):
                falta(m["tag"], "jogos_abaixo_meta", jogos["fim"])

    # Alertas que valem "agora" (não por evento)
    for d in doacoes:
        falta(d["tag"], "doacao", None)
    for m in inatividade["membros"]:
        falta(m["tag"], "inativo", None)

    # Pontos e status
    pen = regras["penalidades"]
    for f in fichas.values():
        f["pontos"] = sum(pen["pesos"].get(x["tipo"], 1) for x in f["faltas"])
        f["status"] = ("risco" if f["pontos"] >= pen["risco_a_partir_de"]
                       else "atencao" if f["pontos"] >= pen["atencao_a_partir_de"] else "em_dia")
    return fichas


def _top(itens: list[dict], chave: str, n: int) -> list[dict]:
    """Os n maiores por `chave`, ignorando quem tem zero."""
    return [i for i in sorted(itens, key=lambda x: -x[chave]) if i[chave] > 0][:n]


def _destaques(fichas: dict, raide_atual: dict | None, pasta: Path, regras: dict, jogos: dict | None) -> dict:
    n = regras["destaques_quantidade"]
    lista = list(fichas.values())

    # Saque no Raide: o mais recente que tiver lista de atacantes
    saque = []
    arquivos = sorted((pasta / "historico" / "raides").glob("*.json"), reverse=True)
    for arquivo in arquivos:
        r = ler_json(arquivo)
        if r.get("members"):
            saque = [{"nome": m["name"], "saque": m.get("capitalResourcesLooted", 0)}
                     for m in r["members"] if m["tag"] in fichas]
            break

    # Medalhas bônus da Liga: quem fez todos os ataques, ordenado por estrelas
    elegiveis_liga = [f for f in lista if f["escalado_liga"] and f["ataques_liga"] == f["escalado_liga"]]

    return {
        "estrelas_guerra": _top(lista, "estrelas_guerra", n),
        "tres_acima": _top(lista, "tres_acima", n),
        "doadores": _top(lista, "doou", n),
        "saque_raide": _top(saque, "saque", n),
        "jogos": _top(jogos["membros"], "pontos", n) if jogos else [],
        "liga_bonus": sorted(elegiveis_liga, key=lambda f: -f["estrelas_liga"]),
        "fieis": sorted([f for f in lista if f["status"] == "em_dia" and f["participou"]],
                        key=lambda f: f["nome"].lower()),
    }


def _primeira_aparicao(pasta: Path) -> tuple[dict[str, str], str | None]:
    """Data do primeiro registro diário em que cada membro aparece."""
    primeira = {}
    arquivos = sorted((pasta / "historico" / "membros").glob("*.json"))
    for arquivo in arquivos:
        for m in ler_json(arquivo)["membros"]:
            primeira.setdefault(m["tag"], arquivo.stem)
    return primeira, (arquivos[0].stem if arquivos else None)


def _entradas_saidas(pasta: Path, dias: int = 7) -> list[dict]:
    """Compara os registros diários dos últimos `dias` e lista quem entrou e saiu."""
    arquivos = sorted((pasta / "historico" / "membros").glob("*.json"))[-(dias + 1):]
    eventos = []
    for antes, depois in zip(arquivos, arquivos[1:]):
        a = {m["tag"]: m["nome"] for m in ler_json(antes)["membros"]}
        d = {m["tag"]: m["nome"] for m in ler_json(depois)["membros"]}
        eventos += [{"data": depois.stem, "nome": d[t], "tipo": "entrou"} for t in d.keys() - a.keys()]
        eventos += [{"data": depois.stem, "nome": a[t], "tipo": "saiu"} for t in a.keys() - d.keys()]
    return sorted(eventos, key=lambda e: e["data"], reverse=True)


def _possiveis_rushados(pasta: Path, regras: dict, tags_atuais: set[str]) -> list[dict]:
    """
    Critério provisório e relativo ao próprio clã: soma dos níveis dos
    heróis abaixo de X% da média dos outros membros do mesmo CV.
    (Assim não precisamos manter tabela de nível máximo por CV.)
    """
    # jogadores.json é atualizado 1x por dia: ignora quem já saiu do clã
    jogadores = [j for j in ler_json(pasta / "atual" / "jogadores.json", {}).get("jogadores", [])
                 if j["tag"] in tags_atuais]
    pct = regras["rushado_percentual_herois"]
    soma = {j["tag"]: sum(h["nivel"] for h in j["herois"]) for j in jogadores}
    suspeitos = []
    for j in jogadores:
        mesmo_cv = [soma[o["tag"]] for o in jogadores if o["cv"] == j["cv"] and o["tag"] != j["tag"]]
        if len(mesmo_cv) < 2:
            continue  # pouca gente no mesmo CV para comparar
        media = sum(mesmo_cv) / len(mesmo_cv)
        if media and soma[j["tag"]] < media * pct / 100:
            suspeitos.append({"nome": j["nome"], "cv": j["cv"], "herois": soma[j["tag"]],
                              "media_cv": round(media), "percentual": round(100 * soma[j["tag"]] / media)})
    return sorted(suspeitos, key=lambda s: s["percentual"])


def _lideranca(pasta: Path, fichas: dict, regras: dict, agora: datetime) -> dict:
    primeira, primeiro_registro = _primeira_aparicao(pasta)
    dias_min = regras["promocao_dias_minimos_no_cla"]
    limite = (agora - timedelta(days=dias_min)).strftime("%Y-%m-%d")
    historico_ok = bool(primeiro_registro and primeiro_registro <= limite)
    promover = [
        f for f in fichas.values()
        if f["cargo"] == "member" and f["status"] == "em_dia" and f["participou"]
        and primeira.get(f["tag"], "9999") <= limite
    ] if historico_ok else []
    return {
        "promocao": {"dias": dias_min, "historico_ok": historico_ok, "primeiro_registro": primeiro_registro,
                     "membros": sorted(promover, key=lambda f: f["nome"].lower())},
        "rushados": _possiveis_rushados(pasta, regras, set(fichas)),
        "movimentacao": _entradas_saidas(pasta),
    }


# ---------------------------------------------------------------------------
# Histórico da situação (para não perder reincidência quando as faltas zeram)
# ---------------------------------------------------------------------------

def _nome_mes(chave: str) -> str:
    """'2026-12' -> 'dez/26'."""
    ano, mes = chave.split("-")
    return f"{MESES[int(mes) - 1][:3]}/{ano[2:]}"


def _historico_mensal(pasta: Path, situacao: list[dict], chave_mes: str) -> list[dict]:
    """
    Situação de cada mês (🟡 atenção / 🔴 conversar), lida de dados/historico/situacao/.
    Entra quem já ficou em "Conversar" alguma vez ou ficou fora do "em dia" em 2+ meses.
    O mês atual vem da análise de agora. Só membros que ainda estão no clã.
    """
    meses: dict[str, list[dict]] = {}
    for arquivo in sorted((pasta / "historico" / "situacao").glob("*.json")):
        if arquivo.stem == chave_mes:
            continue  # o mês atual vem da análise ao vivo, mais atualizada
        for m in ler_json(arquivo, {}).get("membros", []):
            meses.setdefault(m["tag"], []).append(
                {"mes": arquivo.stem, "status": m["status"], "pontos": m["pontos"], "motivos": m["faltas"]})
    for f in situacao:
        if f["status"] != "em_dia":
            meses.setdefault(f["tag"], []).append(
                {"mes": chave_mes, "status": f["status"], "pontos": f["pontos"],
                 "motivos": [r["texto"] for r in f["faltas_resumo"]]})

    nomes_atuais = {f["tag"]: f["nome"] for f in situacao}
    resultado = []
    for tag, lista in meses.items():
        conversar = sum(1 for m in lista if m["status"] == "risco")
        if tag not in nomes_atuais or not (conversar or len(lista) >= 2):
            continue
        resultado.append({
            "tag": tag, "nome": nomes_atuais[tag], "meses_fora": len(lista), "vezes_conversar": conversar,
            "linha": [{"mes": _nome_mes(m["mes"]), "status": m["status"]} for m in lista],
            "ultimo": lista[-1] | {"mes_txt": _nome_mes(lista[-1]["mes"])},
        })
    return sorted(resultado, key=lambda r: (-r["vezes_conversar"], -r["meses_fora"], r["nome"].lower()))


def _resumir_faltas(faltas: list[dict], fuso: int) -> list[dict]:
    """
    Junta faltas repetidas numa linha só, com as datas:
    3x "não participou do Raide" -> {"texto": "não participou do Raide", "vezes": 3, "datas": "07, 14 e 21/12"}.
    """
    grupos: dict[str, dict] = {}
    for f in faltas:
        g = grupos.setdefault(f["tipo"], {"texto": f["texto"], "vezes": 0, "quando": []})
        g["vezes"] += 1
        if f["quando"]:
            g["quando"].append(f["quando"])
    resumo = []
    for g in grupos.values():
        datas = sorted(g.pop("quando"))
        if datas:
            dias = [fmt_data(d, fuso, "%d") for d in datas[:-1]] + [fmt_data(datas[-1], fuso, "%d/%m")]
            g["datas"] = dias[0] if len(dias) == 1 else ", ".join(dias[:-1]) + " e " + dias[-1]
        else:
            g["datas"] = ""
        g["linha"] = g["texto"] + (f" {g['vezes']}x" if g["vezes"] > 1 else "") + (f" ({g['datas']})" if g["datas"] else "")
        resumo.append(g)
    return resumo


def _linhas_do_tempo(pasta: Path, pasta_manual: Path, fichas: dict, tag_cla: str, regras: dict) -> dict[str, dict]:
    """
    Para cada membro, os últimos N eventos de cada tipo, do mais antigo ao mais novo:
    {"raide": [{"data": "21/12", "res": "ok"|"meio"|"falta"}], "guerra": [...], "liga": [...], "jogos": [...]}.
    Ignora o mês: serve para enxergar quem falta de vez em quando, mas sempre.
    Eventos que começaram antes de a pessoa entrar no clã não contam.
    """
    n = regras["recorrencia_ultimos_eventos"]
    primeira, primeiro_registro = _primeira_aparicao(pasta)

    def antes_de_entrar(tag, inicio_evento):
        if not inicio_evento or tag not in primeira or primeira[tag] == primeiro_registro:
            return False
        return primeira[tag] > inicio_evento.strftime("%Y-%m-%d")

    linhas = {tag: {"raide": [], "guerra": [], "liga": [], "jogos": []} for tag in fichas}
    fuso = regras["_fuso"]

    # Guerras comuns e da Liga encerradas (só conta quem foi escalado)
    for tipo, padrao in (("guerra", "guerras/*.json"), ("liga", "liga/*/*.json")):
        guerras = [g for g in (ler_json(a) for a in (pasta / "historico").glob(padrao)) if g.get("state") == "warEnded"]
        for g in sorted(guerras, key=lambda x: x.get("endTime", "")):
            por = g.get("attacksPerMember", 2) if tipo == "guerra" else 1
            data = fmt_data(data_api(g.get("endTime")), fuso, "%d/%m")
            for m in _membros_da_guerra(g, tag_cla, por):
                if m["tag"] in linhas:
                    res = "ok" if m["feitos"] >= m["esperados"] else "meio" if m["feitos"] else "falta"
                    linhas[m["tag"]][tipo].append({"data": data, "res": res})

    # Raides encerrados com a lista de quem atacou
    raides = [r for r in (ler_json(a) for a in (pasta / "historico" / "raides").glob("*.json"))
              if r.get("state") == "ended" and r.get("members")]
    for r in sorted(raides, key=lambda x: x.get("startTime", "")):
        part = {m["tag"]: m for m in r["members"]}
        inicio, data = data_api(r.get("startTime")), fmt_data(data_api(r.get("endTime")), fuso, "%d/%m")
        for tag in linhas:
            if antes_de_entrar(tag, inicio):
                continue
            p = part.get(tag)
            res = "falta" if not p else "ok" if p["attacks"] >= p.get("attackLimit", 5) + p.get("bonusAttackLimit", 0) else "meio"
            linhas[tag]["raide"].append({"data": data, "res": res})

    # Jogos do Clã encerrados (arquivados por registrar_jogos)
    for arquivo in sorted((pasta / "historico" / "jogos").glob("*.json")):
        j = ler_json(arquivo)
        inicio = datetime.fromisoformat(j["inicio"]) if j.get("inicio") else None
        data = fmt_data(datetime.fromisoformat(j["fim"]), fuso, "%d/%m")
        pontos = {m["tag"]: m["pontos"] for m in j["membros"]}
        for tag in linhas:
            if tag in pontos and not antes_de_entrar(tag, inicio):
                linhas[tag]["jogos"].append({"data": data, "res": "ok" if pontos[tag] >= j["meta"] else "falta"})

    for tag in linhas:
        for tipo in linhas[tag]:
            linhas[tag][tipo] = linhas[tag][tipo][-n:]
    return linhas


def _recorrentes(fichas: dict, linhas: dict, regras: dict) -> list[dict]:
    """Quem faltou em pelo menos X dos últimos N eventos de algum tipo (config: recorrencia_*)."""
    minimo = regras["recorrencia_minimo_faltas"]
    resultado = []
    for tag, tipos in linhas.items():
        motivos = {tipo: sum(1 for e in evs if e["res"] == "falta") for tipo, evs in tipos.items()}
        if any(v >= minimo for v in motivos.values()):
            resultado.append({"tag": tag, "nome": fichas[tag]["nome"], "linhas": tipos,
                              "total": sum(motivos.values()), "por_tipo": motivos})
    return sorted(resultado, key=lambda r: (-r["total"], r["nome"].lower()))


def registrar_jogos(cfg, a: dict) -> Path | None:
    """
    Quando os Jogos do Clã terminam, arquiva o resultado em dados/historico/jogos/<fim>.json,
    para a linha do tempo continuar funcionando depois que manual/jogos_do_cla.json for trocado.
    """
    j = a["jogos"]
    if not j or not j["encerrado"]:
        return None
    arquivo = cfg.pasta_dados / "historico" / "jogos" / f"{j['fim']:%Y-%m-%d}.json"
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps({
        "nome": j["nome"], "inicio": j["inicio"].isoformat() if j["inicio"] else None,
        "fim": j["fim"].isoformat(), "meta": j["meta"],
        "membros": [{"tag": m["tag"], "nome": m["nome"], "pontos": m["pontos"]} for m in j["membros"]],
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    return arquivo


def registrar_situacao(cfg, a: dict) -> Path:
    """
    Grava dados/historico/situacao/AAAA-MM.json com quem não está "em dia" no mês.
    É sobrescrito a cada execução; o último do mês fica como registro final.
    Guarda também 'atencao', caso a liderança queira olhar recorrência no futuro.
    """
    arquivo = cfg.pasta_dados / "historico" / "situacao" / f"{a['temporada']['chave']}.json"
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    membros = [
        {"tag": f["tag"], "nome": f["nome"], "status": f["status"], "pontos": f["pontos"],
         "faltas": [r["linha"] for r in f["faltas_resumo"]]}
        for f in a["situacao"] if f["status"] != "em_dia"
    ]
    arquivo.write_text(json.dumps({"atualizado_em": a["agora"].isoformat(), "membros": membros},
                                  ensure_ascii=False, indent=2), encoding="utf-8")
    return arquivo


# ---------------------------------------------------------------------------
# Ponto de entrada
# ---------------------------------------------------------------------------

def analisar(cfg) -> dict:
    pasta = cfg.pasta_dados
    cla = ler_json(pasta / "atual" / "cla.json")
    if not cla:
        raise SystemExit("Sem dados coletados ainda. Rode: python monitor.py coletar")

    # Mescla as regras do config.json com os padrões. "penalidades" é um
    # dicionário dentro do dicionário, então é mesclado à parte.
    regras = {**REGRAS_PADRAO, **cfg.regras}
    pen_cfg = cfg.regras.get("penalidades", {})
    regras["penalidades"] = {
        **REGRAS_PADRAO["penalidades"], **pen_cfg,
        "pesos": {**REGRAS_PADRAO["penalidades"]["pesos"], **pen_cfg.get("pesos", {})},
    }

    agora = datetime.now(timezone.utc)
    fuso = cfg.fuso_horario_utc
    raide_atual, raide_encerrado = _raides(pasta, cla)
    doacoes = _doacoes(cla, regras)
    inatividade = _inatividade(pasta, cla, regras, agora)
    inicio = _inicio_temporada(agora, fuso)
    jogos = _jogos(cfg.pasta_manual, cla, regras, agora)
    fichas = _fichas(pasta, cla, cfg.clan_tag, regras, inicio, doacoes, inatividade, jogos)
    inicio_local = inicio.astimezone(timezone(timedelta(hours=fuso)))
    mes = MESES[inicio_local.month - 1]
    chave_mes = f"{inicio_local:%Y-%m}"

    ordem_status = {"risco": 0, "atencao": 1, "em_dia": 2}
    for f in fichas.values():
        f["faltas_resumo"] = _resumir_faltas(f["faltas"], fuso)
    situacao = sorted(fichas.values(), key=lambda f: (ordem_status[f["status"]], -f["pontos"], f["nome"].lower()))
    regras["_fuso"] = fuso
    linhas = _linhas_do_tempo(pasta, cfg.pasta_manual, fichas, cfg.clan_tag, regras)
    for tag, f in fichas.items():
        f["linhas"] = linhas[tag]

    return {
        "temporada": {"inicio": inicio, "mes": mes, "chave": chave_mes},
        "situacao": situacao,
        "destaques": _destaques(fichas, raide_atual, pasta, regras, jogos),
        "jogos": jogos,
        "url_atualizar": cfg.url_atualizar,
        "lideranca": {**_lideranca(pasta, fichas, regras, agora),
                      "historico_mensal": _historico_mensal(pasta, situacao, chave_mes),
                      "recorrentes": _recorrentes(fichas, linhas, regras)},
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
        "liga_inscricao": _liga_inscricao(pasta, cfg.pasta_manual, cla, cfg.clan_tag, regras),
        "raide_atual": raide_atual,
        "raide_encerrado": raide_encerrado,
        "doacoes": doacoes,
        "inatividade": inatividade,
    }
