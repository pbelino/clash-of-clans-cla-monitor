"""
Coleta os dados do clã na API e salva em JSON dentro de dados/.

Estrutura gerada (só aparece depois da primeira coleta):

  dados/atual/             -> foto mais recente (sobrescrita a cada execução)
      cla.json, guerra.json, liga.json, raides.json, registro_guerra.json
  dados/historico/
      membros/AAAA-MM-DD.json      -> lista de membros, uma por dia
      guerras/<inicio>.json        -> cada guerra comum (versão final fica)
      liga/<temporada>/<warTag>.json -> cada guerra da Liga do nosso clã
      raides/<inicio>.json         -> cada fim de semana de Raide

O histórico é o que permite cobrar regras depois que a guerra/raide
acabou e detectar inatividade comparando dias diferentes.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from .api import ClienteCoc


def _salvar(caminho: Path, dados) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def _nome_arquivo(texto: str) -> str:
    """Troca caracteres ruins para nome de arquivo (ex.: '#' das tags)."""
    return texto.replace("#", "").replace(":", "").replace("/", "-")


def coletar(cliente: ClienteCoc, cfg) -> dict:
    tag = cliente.tag_url(cfg.clan_tag)
    pasta = cfg.pasta_dados
    agora = datetime.now(timezone.utc)
    resumo = {"coletado_em": agora.isoformat()}

    # --- Clã e membros ------------------------------------------------------
    cla = cliente.get(f"clans/{tag}")
    if cla is None:
        raise SystemExit(f"Clã {cfg.clan_tag} não encontrado. Confira a tag.")
    cla["_coletado_em"] = agora.isoformat()
    _salvar(pasta / "atual" / "cla.json", cla)

    # Guarda só os campos úteis dos membros, um arquivo por dia
    membros = [
        {
            "tag": m["tag"], "nome": m["name"], "cargo": m.get("role"),
            "cv": m.get("townHallLevel"), "trofeus": m.get("trophies"),
            "trofeus_construtor": m.get("builderBaseTrophies"),
            "doou": m.get("donations"), "recebeu": m.get("donationsReceived"),
        }
        for m in cla.get("memberList", [])
    ]
    _salvar(pasta / "historico" / "membros" / f"{agora:%Y-%m-%d}.json",
            {"coletado_em": agora.isoformat(), "membros": membros})
    resumo["membros"] = len(membros)

    # --- Guerra comum -------------------------------------------------------
    # 403 aqui = registro de guerra privado (precisa marcar como público)
    guerra = cliente.get(f"clans/{tag}/currentwar")
    _salvar(pasta / "atual" / "guerra.json", guerra or {"state": "indisponivel"})
    estado = (guerra or {}).get("state", "indisponivel")
    resumo["guerra"] = estado
    if guerra and estado in ("inWar", "warEnded") and guerra.get("preparationStartTime"):
        nome = _nome_arquivo(guerra["preparationStartTime"])
        _salvar(pasta / "historico" / "guerras" / f"{nome}.json", guerra)

    registro = cliente.get(f"clans/{tag}/warlog", limit=10)
    _salvar(pasta / "atual" / "registro_guerra.json", registro or {"items": []})

    # --- Liga de Guerra de Clãs --------------------------------------------
    grupo = cliente.get(f"clans/{tag}/currentwar/leaguegroup")
    _salvar(pasta / "atual" / "liga.json", grupo or {"state": "fora_da_liga"})
    resumo["liga"] = (grupo or {}).get("state", "fora_da_liga")
    if grupo:
        temporada = grupo.get("season", "sem-temporada")
        for rodada in grupo.get("rounds", []):
            for war_tag in rodada.get("warTags", []):
                if war_tag == "#0":  # rodada ainda não sorteada
                    continue
                g = cliente.get(f"clanwarleagues/wars/{cliente.tag_url(war_tag)}")
                if not g:
                    continue
                # Só interessa a guerra em que o nosso clã está
                if cfg.clan_tag in (g.get("clan", {}).get("tag"), g.get("opponent", {}).get("tag")):
                    g["_warTag"] = war_tag
                    _salvar(pasta / "historico" / "liga" / temporada / f"{_nome_arquivo(war_tag)}.json", g)

    # --- Capital do clã / Raides -------------------------------------------
    raides = cliente.get(f"clans/{tag}/capitalraidseasons", limit=2)
    _salvar(pasta / "atual" / "raides.json", raides or {"items": []})
    for temporada in (raides or {}).get("items", []):
        nome = _nome_arquivo(temporada.get("startTime", "sem-data"))
        arquivo = pasta / "historico" / "raides" / f"{nome}.json"
        # Depois que o Raide acaba, a API para de mandar a lista "members".
        # Mantemos a última lista que capturamos enquanto ele estava rolando.
        if "members" not in temporada and arquivo.exists():
            anterior = json.loads(arquivo.read_text(encoding="utf-8"))
            if anterior.get("members"):
                temporada["members"] = anterior["members"]
                temporada["_membros_da_ultima_coleta_em_andamento"] = True
        _salvar(arquivo, temporada)

    # --- Jogadores (heróis), uma vez por dia ---------------------------------
    # São ~40 chamadas (uma por membro), então não precisa ser toda hora.
    # Usado para sugerir possíveis rushados (heróis baixos para o CV).
    arquivo_jogadores = pasta / "atual" / "jogadores.json"
    hoje = f"{agora:%Y-%m-%d}"
    anterior = json.loads(arquivo_jogadores.read_text(encoding="utf-8")) if arquivo_jogadores.exists() else {}
    # "versao" força recoletar no mesmo dia quando passamos a guardar um campo novo
    if anterior.get("data") != hoje or anterior.get("versao") != 2:
        jogadores = []
        for m in cla.get("memberList", []):
            j = cliente.get(f"players/{cliente.tag_url(m['tag'])}")
            if not j:
                continue
            jogadores.append({
                "tag": j["tag"], "nome": j["name"], "cv": j.get("townHallLevel"),
                # Preferência de guerra do perfil: "in" (participa) ou "out" (não participa)
                "preferencia_guerra": j.get("warPreference"),
                "estrelas_guerra_total": j.get("warStars"),
                # Só os heróis da vila principal ("home"); a base do construtor não conta
                "herois": [
                    {"nome": h["name"], "nivel": h["level"], "max": h.get("maxLevel")}
                    for h in j.get("heroes", []) if h.get("village") == "home"
                ],
            })
        _salvar(arquivo_jogadores, {"data": hoje, "versao": 2, "jogadores": jogadores})
        resumo["jogadores"] = len(jogadores)

    return resumo
