"""
Carrega a configuração do monitor.

A ordem de prioridade é (do mais forte para o mais fraco):
  1. Variáveis de ambiente (ex.: Secrets do GitHub Actions)
  2. Arquivo .env na raiz do projeto (uso local; nunca vai para o Git)
  3. config.json (valores públicos: tag do clã, regras, fuso)

Assim, para trocar de clã basta mudar "clan_tag" no config.json
(ou definir a variável CLAN_TAG), sem tocar no código.
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

# Raiz do projeto = pasta acima de "cocmon/"
RAIZ = Path(__file__).resolve().parent.parent


def carregar_dotenv(caminho: Path) -> None:
    """
    Lê um arquivo .env simples (CHAVE=valor por linha) e joga os valores
    em os.environ, SEM sobrescrever o que já existir no ambiente.

    Fazemos isso na mão para não depender do pacote python-dotenv.
    """
    if not caminho.exists():
        return
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        # Ignora linhas vazias e comentários
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        chave = chave.strip()
        # Remove aspas opcionais em volta do valor: CHAVE="valor"
        valor = valor.strip().strip('"').strip("'")
        os.environ.setdefault(chave, valor)


@dataclass
class Config:
    clan_tag: str
    fuso_horario_utc: int  # ex.: -3 para Brasília
    regras: dict = field(default_factory=dict)

    # Credenciais (vêm só do ambiente / .env, nunca do config.json)
    api_token: str | None = None      # chave pronta, se você preferir fixar uma
    portal_email: str | None = None   # login do developer.clashofclans.com
    portal_senha: str | None = None
    nome_chave: str = "cla-monitor"   # nome das chaves criadas automaticamente
    url_atualizar: str | None = None  # link da página do workflow (botão "Atualizar dados" do painel)

    pasta_dados: Path = RAIZ / "dados"
    pasta_manual: Path = RAIZ / "manual"   # dados digitados à mão (o que a API não fornece)
    arquivo_relatorio: Path = RAIZ / "RELATORIO.md"
    arquivo_whatsapp: Path = RAIZ / "WHATSAPP.txt"
    arquivo_painel: Path = RAIZ / "docs" / "index.html"   # publicado pelo GitHub Pages


def carregar_config() -> Config:
    carregar_dotenv(RAIZ / ".env")

    arquivo = RAIZ / "config.json"
    dados = json.loads(arquivo.read_text(encoding="utf-8")) if arquivo.exists() else {}

    clan_tag = os.environ.get("CLAN_TAG") or dados.get("clan_tag")
    if not clan_tag:
        raise SystemExit("Defina 'clan_tag' no config.json ou a variável CLAN_TAG.")

    # Normaliza a tag: maiúscula, sem espaços, com '#' na frente
    clan_tag = clan_tag.strip().upper()
    if not clan_tag.startswith("#"):
        clan_tag = "#" + clan_tag

    return Config(
        clan_tag=clan_tag,
        fuso_horario_utc=int(dados.get("fuso_horario_utc", -3)),
        regras=dados.get("regras", {}),
        api_token=os.environ.get("COC_API_TOKEN") or None,
        portal_email=os.environ.get("COC_EMAIL") or None,
        portal_senha=os.environ.get("COC_PASSWORD") or None,
        nome_chave=os.environ.get("COC_KEY_NAME") or dados.get("nome_chave", "cla-monitor"),
        url_atualizar=dados.get("url_atualizar") or None,
    )
