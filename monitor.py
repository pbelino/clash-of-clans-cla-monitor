"""
Ponto de entrada do monitor.

Uso:
  python monitor.py            -> coleta + saídas (o que o GitHub Actions roda)
  python monitor.py coletar    -> só busca os dados na API e salva em dados/
  python monitor.py relatorio  -> só gera as saídas com os dados já salvos:
                                  RELATORIO.md, WHATSAPP.txt e docs/index.html
  python monitor.py testar     -> confere credenciais e a tag do clã

Requer Python 3.10+ e nada mais (só biblioteca padrão).
"""

import argparse

from cocmon.analise import analisar, registrar_jogos, registrar_situacao
from cocmon.api import criar_cliente
from cocmon.coleta import coletar
from cocmon.config import carregar_config
from cocmon.painel import gerar_html
from cocmon.relatorio import gerar_blocos_whatsapp, gerar_cobrancas, gerar_markdown, gerar_whatsapp


def gerar_saidas(cfg) -> None:
    """Analisa os dados uma vez e escreve as três saídas."""
    analise = analisar(cfg)
    registrar_situacao(cfg, analise)  # guarda quem não está em dia, mês a mês
    if registrar_jogos(cfg, analise):  # arquiva os Jogos do Clã encerrados
        analise = analisar(cfg)        # reanalisa para a linha do tempo já incluir esses Jogos
    texto_whatsapp = gerar_whatsapp(analise)
    blocos_whatsapp = gerar_blocos_whatsapp(analise)

    cfg.arquivo_relatorio.write_text(gerar_markdown(analise), encoding="utf-8")
    cfg.arquivo_whatsapp.write_text(texto_whatsapp, encoding="utf-8")
    cfg.arquivo_painel.parent.mkdir(parents=True, exist_ok=True)
    cfg.arquivo_painel.write_text(gerar_html(analise, texto_whatsapp, blocos_whatsapp, gerar_cobrancas(analise)), encoding="utf-8")

    for arquivo in (cfg.arquivo_relatorio, cfg.arquivo_whatsapp, cfg.arquivo_painel):
        print("Gerado:", arquivo)


def main() -> None:
    parser = argparse.ArgumentParser(description="Monitor de clã do Clash of Clans")
    parser.add_argument("comando", nargs="?", default="tudo",
                        choices=["tudo", "coletar", "relatorio", "testar"])
    comando = parser.parse_args().comando

    cfg = carregar_config()

    if comando == "testar":
        cliente = criar_cliente(cfg)
        cla = cliente.get(f"clans/{cliente.tag_url(cfg.clan_tag)}")
        if not cla:
            raise SystemExit(f"Credenciais ok, mas o clã {cfg.clan_tag} não foi encontrado.")
        print(f"OK: {cla['name']} ({cla['tag']}), {cla['members']}/50 membros")
        return

    if comando in ("tudo", "coletar"):
        resumo = coletar(criar_cliente(cfg), cfg)
        print("Coleta:", resumo)

    if comando in ("tudo", "relatorio"):
        gerar_saidas(cfg)


if __name__ == "__main__":
    main()
