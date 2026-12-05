"""Tools que o agente pode chamar. A docstring de cada uma é lida pelo modelo."""
import json
import os

import httpx

import banco

URL = "https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/"

# Dados de exemplo (horas inventadas) para testar sem chave da Steam.
EXEMPLO = [
    {"appid": 1145360, "nome": "Hades", "minutos": 95},
    {"appid": 413150, "nome": "Stardew Valley", "minutos": 3120},
    {"appid": 367520, "nome": "Hollow Knight", "minutos": 0},
    {"appid": 620, "nome": "Portal 2", "minutos": 540},
    {"appid": 504230, "nome": "Celeste", "minutos": 0},
]


def sincronizar_biblioteca() -> str:
    """Baixa a biblioteca do usuário na Steam e salva no banco local.
    Use quando o usuário pedir para sincronizar ou atualizar os jogos."""
    chave, steam_id = os.getenv("STEAM_API_KEY"), os.getenv("STEAM_ID")
    if not chave or not steam_id:
        return "Erro: defina STEAM_API_KEY e STEAM_ID no arquivo .env."
    try:
        r = httpx.get(
            URL,
            params={
                "key": chave,
                "steamid": steam_id,
                "include_appinfo": 1,
                "include_played_free_games": 1,
                "format": "json",
            },
            timeout=30,
        )
        r.raise_for_status()
        dados = r.json().get("response", {})
    except httpx.HTTPStatusError as e:
        # Não devolver a exceção inteira: a URL contém a chave.
        return f"Erro: a Steam respondeu HTTP {e.response.status_code}."
    except (httpx.HTTPError, ValueError):
        return "Erro: não foi possível ler a resposta da Steam."

    if "games" not in dados:
        return "Nenhum jogo retornado. Verifique o STEAM_ID e se os detalhes de jogos do perfil estão públicos."

    jogos = [
        {"appid": j["appid"], "nome": j.get("name", str(j["appid"])), "minutos": j.get("playtime_forever", 0)}
        for j in dados["games"]
    ]
    return f"{banco.substituir_biblioteca(jogos)} jogos sincronizados."


def resumo_biblioteca() -> str:
    """Retorna total de jogos, horas jogadas, quantidade nunca jogada e os 5 mais jogados."""
    total = banco.consultar(
        "SELECT COUNT(*) AS jogos, ROUND(COALESCE(SUM(minutos),0)/60.0,1) AS horas, "
        "COALESCE(SUM(minutos = 0),0) AS nunca_jogados FROM jogos"
    )[0]
    total["mais_jogados"] = banco.consultar(
        "SELECT nome, ROUND(minutos/60.0,1) AS horas FROM jogos ORDER BY minutos DESC LIMIT 5"
    )
    return json.dumps(total, ensure_ascii=False)


def listar_backlog(max_horas: float = 2.0, limite: int = 20) -> str:
    """Lista jogos do backlog, ou seja, pouco ou nunca jogados.

    Args:
        max_horas: considera backlog quem tem no máximo essas horas jogadas.
        limite: quantidade máxima de jogos retornados (de 1 a 100).
    """
    limite = max(1, min(limite, 100))
    jogos = banco.consultar(
        "SELECT nome, ROUND(minutos/60.0,1) AS horas FROM jogos "
        "WHERE minutos <= ? ORDER BY minutos, nome LIMIT ?",
        (max_horas * 60, limite),
    )
    return json.dumps(jogos, ensure_ascii=False)
