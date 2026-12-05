"""Verifica a lista de desejos e envia as promoções ao Telegram, sem usar o modelo de linguagem."""
from dotenv import load_dotenv
from agno.tools.telegram import TelegramTools

import precos


def montar_mensagem(promocoes: list[dict], maximo: int = 10) -> str:
    linhas = ["Promoções da sua lista de desejos:"]
    for p in promocoes[:maximo]:
        linhas.append(
            f"\n{p['jogo']}\n{p['preco']:.2f} {p['moeda']} (-{p['desconto_pct']}%) na {p['loja']}\n"
            f"Menor histórico: {p['menor_historico']}\n{p['link']}"
        )
    if len(promocoes) > maximo:
        linhas.append(f"\n... e mais {len(promocoes) - maximo}.")
    linhas.append("\nFonte: IsThereAnyDeal")
    return "\n".join(linhas)[:4096]


if __name__ == "__main__":
    load_dotenv()
    try:
        achadas = precos.promocoes_atuais()
    except precos.ErroPreco as e:
        raise SystemExit(f"Erro: {e}")
    if not achadas:
        print("Nenhuma promoção agora; nada foi enviado.")
    else:
        print(TelegramTools().send_message(montar_mensagem(achadas)))
