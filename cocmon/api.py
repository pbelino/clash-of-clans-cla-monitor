"""
Acesso à API oficial do Clash of Clans, usando só a biblioteca padrão.

Dois jeitos de autenticar:

  A) COC_API_TOKEN  -> você cola uma chave pronta (só funciona do IP
                       cadastrado nela; bom para testar no seu PC).

  B) COC_EMAIL + COC_PASSWORD -> o script entra no portal
                       developer.clashofclans.com, descobre o IP público
                       da máquina atual e cria/reaproveita uma chave para
                       esse IP. É o modo usado no GitHub Actions, onde o
                       IP muda a cada execução. Você nunca troca chave à mão.

Comparando com .NET: pense em `urllib.request` como um HttpClient bem
básico, e no `CookieJar` como o CookieContainer do HttpClientHandler.
"""

import base64
import json
import urllib.error
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

PORTAL = "https://developer.clashofclans.com"
API = "https://api.clashofclans.com/v1"

# O portal permite no máximo 10 chaves por conta.
LIMITE_CHAVES = 10


class ErroApi(Exception):
    """Erro vindo da API, com o código HTTP e a resposta em JSON (se houver)."""

    def __init__(self, status: int, corpo: dict | str, url: str):
        self.status = status
        self.corpo = corpo
        super().__init__(f"HTTP {status} em {url}: {corpo}")


# ---------------------------------------------------------------------------
# Funções auxiliares de HTTP
# ---------------------------------------------------------------------------

def _requisitar(opener, metodo: str, url: str, corpo: dict | None = None,
                cabecalhos: dict | None = None) -> dict:
    """Faz uma requisição e devolve o JSON da resposta como dict."""
    dados = json.dumps(corpo).encode("utf-8") if corpo is not None else None
    req = urllib.request.Request(url, data=dados, method=metodo)
    req.add_header("Accept", "application/json")
    if dados is not None:
        req.add_header("Content-Type", "application/json")
    for nome, valor in (cabecalhos or {}).items():
        req.add_header(nome, valor)

    try:
        with opener.open(req, timeout=30) as resp:
            texto = resp.read().decode("utf-8")
            return json.loads(texto) if texto else {}
    except urllib.error.HTTPError as erro:
        texto = erro.read().decode("utf-8", errors="replace")
        try:
            corpo_erro = json.loads(texto)
        except json.JSONDecodeError:
            corpo_erro = texto
        raise ErroApi(erro.code, corpo_erro, url) from None


def _ip_do_token(token_jwt: str) -> str | None:
    """
    O portal devolve, no login, um token JWT temporário. Dentro dele
    (na parte do meio, em base64) vem o IP público de quem fez o login.
    Usamos isso para descobrir o IP sem chamar nenhum site externo.
    """
    try:
        parte = token_jwt.split(".")[1]
        parte += "=" * (-len(parte) % 4)  # base64 precisa de padding
        conteudo = json.loads(base64.urlsafe_b64decode(parte))
        for limite in conteudo.get("limits", []):
            for cidr in limite.get("cidrs", []) or []:
                return cidr.split("/")[0]
    except (IndexError, ValueError):
        pass
    return None


def _ip_publico_externo() -> str:
    """Plano B para descobrir o IP público, caso o token não traga."""
    with urllib.request.urlopen("https://api.ipify.org", timeout=15) as resp:
        return resp.read().decode().strip()


# ---------------------------------------------------------------------------
# Login no portal e gestão automática de chaves
# ---------------------------------------------------------------------------

def obter_chave_pelo_portal(email: str, senha: str, nome_chave: str) -> str:
    """
    Entra no portal, garante que exista uma chave válida para o IP atual
    e devolve essa chave. Chaves antigas com o mesmo nome (de IPs que não
    valem mais) são apagadas para não estourar o limite de 10.
    """
    # O portal usa cookie de sessão depois do login, por isso o CookieJar
    sessao = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))

    login = _requisitar(sessao, "POST", f"{PORTAL}/api/login",
                        {"email": email, "password": senha})
    ip = _ip_do_token(login.get("temporaryAPIToken", "")) or _ip_publico_externo()

    chaves = _requisitar(sessao, "POST", f"{PORTAL}/api/apikey/list", {}).get("keys", [])

    # 1) Já existe chave nossa para este IP? Reaproveita.
    for chave in chaves:
        faixas = chave.get("cidrRanges", [])
        if chave.get("name") == nome_chave and (ip in faixas or f"{ip}/32" in faixas):
            return chave["key"]

    # 2) Apaga as nossas chaves antigas (outros IPs). As suas chaves
    #    manuais, com outros nomes, não são tocadas.
    restantes = []
    for chave in chaves:
        if chave.get("name") == nome_chave:
            _requisitar(sessao, "POST", f"{PORTAL}/api/apikey/revoke", {"id": chave["id"]})
        else:
            restantes.append(chave)

    if len(restantes) >= LIMITE_CHAVES:
        raise SystemExit(
            f"Sua conta do portal já tem {LIMITE_CHAVES} chaves com outros nomes. "
            "Apague alguma em developer.clashofclans.com e rode de novo."
        )

    # 3) Cria uma chave nova só para este IP
    nova = _requisitar(sessao, "POST", f"{PORTAL}/api/apikey/create", {
        "name": nome_chave,
        "description": "Criada automaticamente pelo cla-monitor",
        "cidrRanges": [ip],
        "scopes": ["clash"],
    })
    return nova["key"]["key"]


# ---------------------------------------------------------------------------
# Cliente da API do jogo
# ---------------------------------------------------------------------------

class ClienteCoc:
    def __init__(self, chave: str):
        self._opener = urllib.request.build_opener()
        self._cabecalhos = {"Authorization": f"Bearer {chave}"}

    @staticmethod
    def tag_url(tag: str) -> str:
        """A '#' da tag precisa virar '%23' na URL."""
        return urllib.parse.quote(tag, safe="")

    def get(self, caminho: str, **params) -> dict | None:
        """
        GET em /v1/<caminho>. Devolve None quando o recurso não existe
        (404, ex.: clã fora da Liga) ou é privado (403 accessDenied,
        ex.: registro de guerra fechado). Outros erros sobem como ErroApi.
        """
        url = f"{API}/{caminho}"
        if params:
            url += "?" + urllib.parse.urlencode(params)
        try:
            return _requisitar(self._opener, "GET", url, cabecalhos=self._cabecalhos)
        except ErroApi as erro:
            motivo = erro.corpo.get("reason") if isinstance(erro.corpo, dict) else None
            if erro.status == 404 or (erro.status == 403 and motivo == "accessDenied"):
                return None
            raise


def criar_cliente(cfg) -> ClienteCoc:
    """Escolhe o modo de autenticação conforme o que estiver configurado."""
    if cfg.api_token:
        return ClienteCoc(cfg.api_token)
    if cfg.portal_email and cfg.portal_senha:
        return ClienteCoc(obter_chave_pelo_portal(cfg.portal_email, cfg.portal_senha, cfg.nome_chave))
    raise SystemExit(
        "Sem credenciais. Defina COC_EMAIL e COC_PASSWORD (recomendado) "
        "ou COC_API_TOKEN no ambiente ou no arquivo .env."
    )
