"""Curador de backlog: time com Bibliotecário, Curador, Caçador de Ofertas e Mensageiro."""
import os
import sys

from dotenv import load_dotenv
from agno.agent import Agent
from agno.db.sqlite import SqliteDb
from agno.team import Team
from agno.tools.telegram import TelegramTools

import banco
import conhecimento
import precos
from config import modelo
from tools_steam import EXEMPLO, listar_backlog, resumo_biblioteca, sincronizar_biblioteca


def criar_time(demo: bool = False) -> Team:
    tools_biblioteca = [resumo_biblioteca, listar_backlog]
    if not demo:
        tools_biblioteca.append(sincronizar_biblioteca)

    bibliotecario = Agent(
        name="Bibliotecário",
        role="Sincroniza a biblioteca e informa horas jogadas e backlog",
        model=modelo(),
        tools=tools_biblioteca,
        instructions=[
            "Use as tools para obter dados; nunca invente jogos ou horas.",
            "Backlog são jogos com até 2 horas; só use outro limite se o usuário informar.",
        ],
    )
    curador = Agent(
        name="Curador",
        role="Recomenda jogos da biblioteca por gênero, estilo ou humor e indexa descrições",
        model=modelo(),
        tools=[conhecimento.indexar_descricoes, conhecimento.indexar_jogo, listar_backlog],
        knowledge=conhecimento.base(),
        search_knowledge=True,
        instructions=[
            "Antes de recomendar, pesquise a base de conhecimento.",
            "Indexe jogos somente quando o usuário pedir.",
            "Backlog são jogos com até 2 horas; só use outro limite se o usuário informar.",
            "Recomende somente jogos da biblioteca do usuário e explique o motivo.",
            "Use listar_backlog para priorizar jogos pouco jogados.",
            "Se a base não tiver informações suficientes, diga isso e sugira indexar mais jogos.",
        ],
    )
    membros = [bibliotecario, curador]
    if os.getenv("ITAD_API_KEY"):
        membros.append(
            Agent(
                name="Caçador de Ofertas",
                role="Consulta preços, gerencia a lista de desejos e verifica promoções",
                model=modelo(),
                tools=[
                    precos.consultar_preco,
                    precos.adicionar_desejo,
                    precos.importar_wishlist_steam,
                    precos.listar_desejos,
                    precos.remover_desejo,
                    precos.verificar_promocoes,
                ],
                instructions=[
                    "Use as tools para obter preços; nunca invente valores ou links.",
                    "Informe a moeda, a loja, o desconto, o menor preço histórico e o link.",
                    "Cite o IsThereAnyDeal como fonte.",
                ],
            )
        )
    else:
        print("Aviso: sem ITAD_API_KEY no .env, o Caçador de Ofertas fica desativado.")

    if os.getenv("TELEGRAM_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"):
        membros.append(
            Agent(
                name="Mensageiro",
                role="Envia mensagens para o Telegram do usuário",
                model=modelo(),
                tools=[TelegramTools()],
                instructions=[
                    "Envie somente o conteúdo que recebeu, em texto simples e curto, sem Markdown.",
                    "Só diga que enviou se a tool retornar sucesso.",
                ],
            )
        )
    else:
        print("Aviso: sem TELEGRAM_TOKEN e TELEGRAM_CHAT_ID no .env, o Mensageiro fica desativado.")

    return Team(
        name="Curadoria de Jogos",
        members=membros,
        model=modelo(),
        db=SqliteDb(db_file="agno.db"),
        add_history_to_context=True,
        num_history_runs=5,
        instructions=[
            "Responda em português.",
            "Delegue dados da biblioteca ao Bibliotecário e recomendações ou indexação ao Curador.",
            "Acione apenas os membros necessários. Se o pedido for vago, pergunte o que o usuário quer.",
            "Delegue preços, lista de desejos e promoções ao Caçador de Ofertas.",
            "Se perguntarem se vale comprar um jogo, consulte o preço e peça ao Curador jogos parecidos do backlog.",
            "Use o Mensageiro somente quando o usuário pedir envio, passando a ele o texto completo.",
        ],
        show_members_responses=False,
        markdown=True,
    )


if __name__ == "__main__":
    load_dotenv()
    if not os.getenv("GOOGLE_API_KEY"):
        sys.exit("Defina GOOGLE_API_KEY no arquivo .env (veja .env.example).")
    demo = "--demo" in sys.argv
    if demo:  # não mistura com a biblioteca real
        banco.CAMINHO = "demo.db"
        conhecimento.PASTA = "lancedb_demo"
        banco.substituir_biblioteca(EXEMPLO)

    time_jogos = criar_time(demo)
    print("Pergunte sobre seus jogos (ou 'sair').")
    while (pergunta := input("\nVocê: ").strip()).lower() != "sair":
        if pergunta:
            time_jogos.print_response(pergunta, stream=True)
