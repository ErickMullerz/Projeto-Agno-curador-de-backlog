"""Preços e lista de desejos usando a API do IsThereAnyDeal."""
import json
import os

import httpx

import banco

API = "https://api.isthereanydeal.com"
URL_WISHLIST = "https://api.steampowered.com/IWishlistService/GetWishlist/v1/"


class ErroPreco(Exception):
    pass


def _api(metodo: str, caminho: str, **kwargs):
    chave = os.getenv("ITAD_API_KEY")
    if not chave:
        raise ErroPreco("defina ITAD_API_KEY no arquivo .env.")
    try:
        r = httpx.request(metodo, API + caminho, headers={"ITAD-API-Key": chave}, timeout=30, **kwargs)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPStatusError as e:
        raise ErroPreco(f"o IsThereAnyDeal respondeu HTTP {e.response.status_code}.") from None
    except (httpx.HTTPError, ValueError):
        raise ErroPreco("não foi possível falar com o IsThereAnyDeal.") from None


def _achar_jogo(nome: str) -> tuple[dict | None, str]:
    """Retorna (jogo, "") ou (None, mensagem explicando)."""
    achados = _api("GET", "/games/search/v1", params={"title": nome, "results": 8})
    if not achados:
        return None, f"Nenhum jogo encontrado para '{nome}'."
    exatos = [j for j in achados if j["title"].casefold() == nome.strip().casefold()]
    if exatos:
        return exatos[0], ""
    if len(achados) == 1:
        return achados[0], ""
    opcoes = "; ".join(j["title"] for j in achados)
    return None, f"Há mais de um resultado. Pergunte ao usuário qual é: {opcoes}"


def _precos(ids: list[str]) -> dict[str, dict]:
    """Melhor oferta, outras ofertas e menor preço histórico de cada jogo, para o Brasil."""
    saida = {}
    for i in range(0, len(ids), 200):
        for item in _api("POST", "/games/prices/v3", params={"country": "BR"}, json=ids[i : i + 200]):
            ofertas = sorted(item.get("deals", []), key=lambda d: d["price"]["amount"])
            minimo = (item.get("historyLow") or {}).get("all")
            saida[item["id"]] = {
                "ofertas": [
                    {
                        "loja": d["shop"]["name"],
                        "preco": d["price"]["amount"],
                        "moeda": d["price"]["currency"],
                        "desconto_pct": d["cut"],
                        "link": d.get("url"),
                    }
                    for d in ofertas[:3]
                ],
                "menor_historico": f"{minimo['amount']} {minimo['currency']}" if minimo else None,
            }
    return saida


def consultar_preco(nome: str) -> str:
    """Consulta os melhores preços atuais e o menor preço histórico de um jogo, e informa se ele
    já está na biblioteca do usuário.

    Args:
        nome: título do jogo.
    """
    try:
        jogo, aviso = _achar_jogo(nome)
        if not jogo:
            return aviso
        dados = _precos([jogo["id"]]).get(jogo["id"], {"ofertas": [], "menor_historico": None})
    except ErroPreco as e:
        return f"Erro: {e}"
    possui = banco.consultar("SELECT 1 FROM jogos WHERE nome = ? COLLATE NOCASE", (jogo["title"],))
    return json.dumps(
        {"jogo": jogo["title"], "na_biblioteca_steam": bool(possui), **dados, "fonte": "IsThereAnyDeal"},
        ensure_ascii=False,
    )


def _salvar(itad_id: str, nome: str, preco_alvo: float) -> None:
    with banco.conectar() as con:
        con.execute(
            "INSERT INTO desejos (itad_id, nome, preco_alvo) VALUES (?, ?, ?) "
            "ON CONFLICT(itad_id) DO UPDATE SET preco_alvo = excluded.preco_alvo",
            (itad_id, nome, preco_alvo),
        )


def adicionar_desejo(nome: str, preco_alvo: float = 0) -> str:
    """Adiciona um jogo à lista de desejos, ou atualiza o preço alvo dele.

    Args:
        nome: título do jogo.
        preco_alvo: avisar quando o preço em reais for menor ou igual a este valor. Use 0 para
            avisar em qualquer desconto.
    """
    try:
        jogo, aviso = _achar_jogo(nome)
    except ErroPreco as e:
        return f"Erro: {e}"
    if not jogo:
        return aviso
    _salvar(jogo["id"], jogo["title"], max(0, preco_alvo))
    return f"{jogo['title']} salvo na lista de desejos."


def importar_wishlist_steam(limite: int = 20) -> str:
    """Importa para a lista de desejos os jogos da lista de desejos da Steam do usuário.

    Args:
        limite: máximo de jogos novos a importar (de 1 a 50).
    """
    steam_id = os.getenv("STEAM_ID")
    if not steam_id:
        return "Erro: defina STEAM_ID no arquivo .env."
    try:
        r = httpx.get(URL_WISHLIST, params={"steamid": steam_id}, timeout=30)
        r.raise_for_status()
        itens = r.json().get("response", {}).get("items", [])
    except (httpx.HTTPError, ValueError):
        return "Erro: não foi possível ler a lista de desejos da Steam."
    if not itens:
        return "A Steam não retornou itens. Confira se a lista tem jogos e se o perfil é público."

    conhecidos = {d["itad_id"] for d in banco.consultar("SELECT itad_id FROM desejos")}
    novos, limite = 0, max(1, min(limite, 50))
    try:
        for item in itens:
            if novos >= limite:
                break
            achado = _api("GET", "/games/lookup/v1", params={"appid": item["appid"]})
            if achado.get("found") and achado["game"]["id"] not in conhecidos:
                _salvar(achado["game"]["id"], achado["game"]["title"], 0)
                conhecidos.add(achado["game"]["id"])
                novos += 1
    except ErroPreco as e:
        return f"{novos} jogos importados antes do erro: {e}"
    return f"{novos} jogos importados. A lista da Steam tem {len(itens)} itens."


def listar_desejos() -> str:
    """Lista os jogos da lista de desejos e o preço alvo de cada um (0 = qualquer desconto)."""
    return json.dumps(banco.consultar("SELECT nome, preco_alvo FROM desejos ORDER BY nome"), ensure_ascii=False)


def remover_desejo(nome: str) -> str:
    """Remove um jogo da lista de desejos.

    Args:
        nome: título exato, como aparece na lista.
    """
    with banco.conectar() as con:
        n = con.execute("DELETE FROM desejos WHERE nome = ? COLLATE NOCASE", (nome.strip(),)).rowcount
    return "Removido." if n else "Esse nome não está na lista. Use listar_desejos para ver os títulos."


def promocoes_atuais() -> list[dict]:
    """Jogos desejados cuja melhor oferta atende ao critério (preço alvo ou algum desconto)."""
    desejos = banco.consultar("SELECT itad_id, nome, preco_alvo FROM desejos ORDER BY nome")
    if not desejos:
        return []
    precos = _precos([d["itad_id"] for d in desejos])
    achadas = []
    for d in desejos:
        info = precos.get(d["itad_id"])
        if not info or not info["ofertas"]:
            continue
        melhor = info["ofertas"][0]
        alvo = d["preco_alvo"]
        # O preço alvo é em reais: não comparar com ofertas em outra moeda.
        atende = (melhor["moeda"] == "BRL" and melhor["preco"] <= alvo) if alvo else melhor["desconto_pct"] > 0
        if atende:
            achadas.append({"jogo": d["nome"], **melhor, "menor_historico": info["menor_historico"]})
    return sorted(achadas, key=lambda p: -p["desconto_pct"])


def verificar_promocoes() -> str:
    """Verifica quais jogos da lista de desejos estão em promoção ou abaixo do preço alvo."""
    try:
        achadas = promocoes_atuais()
    except ErroPreco as e:
        return f"Erro: {e}"
    if not achadas:
        return "Nenhum jogo da lista de desejos atende ao critério agora (ou a lista está vazia)."
    return json.dumps({"promocoes": achadas[:15], "total": len(achadas), "fonte": "IsThereAnyDeal"}, ensure_ascii=False)
