"""RAG: descrições dos jogos (loja Steam) indexadas no LanceDB."""
import html
import time
from functools import lru_cache

import httpx
from agno.knowledge.embedder.google import GeminiEmbedder
from agno.knowledge.knowledge import Knowledge
from agno.vectordb.lancedb import LanceDb

import banco

URL_LOJA = "https://store.steampowered.com/api/appdetails"
PASTA = "lancedb"


@lru_cache(maxsize=1)
def base() -> Knowledge:
    return Knowledge(
        vector_db=LanceDb(uri=PASTA, table_name="jogos", embedder=GeminiEmbedder(id="gemini-embedding-001")),
        max_results=8,
    )


def buscar_descricao(appid: int) -> str | None:
    """Texto com descrição, gêneros e categorias de um jogo, ou None se a loja não tiver."""
    r = httpx.get(URL_LOJA, params={"appids": appid, "l": "brazilian"}, timeout=30)
    r.raise_for_status()
    item = r.json().get(str(appid), {})
    if not item.get("success"):
        return None
    d = item["data"]
    generos = ", ".join(g["description"] for g in d.get("genres", []))
    categorias = ", ".join(c["description"] for c in d.get("categories", []))
    return (
        f"Jogo: {d.get('name', appid)}\n"
        f"Descrição: {html.unescape(d.get('short_description', ''))}\n"
        f"Gêneros: {generos}\n"
        f"Categorias: {categorias}"
    )


def indexar_jogo(nome: str) -> str:
    """Indexa na base de conhecimento a descrição de um jogo específico da biblioteca.

    Args:
        nome: nome ou parte do nome do jogo.
    """
    jogos = banco.consultar(
        "SELECT appid, nome FROM jogos WHERE nome LIKE ? ORDER BY LENGTH(nome) LIMIT 3", (f"%{nome.strip()}%",)
    )
    if not nome.strip() or not jogos:
        return f"Nenhum jogo da biblioteca corresponde a '{nome}'."
    kb = base()
    resultados = []
    for jogo in jogos:
        nome_doc = f"steam-{jogo['appid']}"
        if kb.vector_db.name_exists(nome_doc):
            resultados.append(f"{jogo['nome']}: já estava indexado.")
            continue
        try:
            texto = buscar_descricao(jogo["appid"])
            if texto is None:
                resultados.append(f"{jogo['nome']}: sem página na loja.")
                continue
            kb.insert(name=nome_doc, text_content=texto, metadata={"appid": jogo["appid"]})
        except Exception as e:  # rede, limite da loja ou do embedding
            resultados.append(f"{jogo['nome']}: erro ({type(e).__name__}).")
            continue
        ok = kb.vector_db.name_exists(nome_doc)
        resultados.append(f"{jogo['nome']}: {'indexado' if ok else 'falha ao gravar (veja o log)'}.")
    return " ".join(resultados)


def indexar_descricoes(limite: int = 20) -> str:
    """Indexa na base de conhecimento as descrições de jogos da biblioteca que ainda não foram indexados,
    começando pelos menos jogados.

    Args:
        limite: quantos jogos novos indexar nesta chamada (de 1 a 50).
    """
    limite = max(1, min(limite, 50))
    kb = base()
    jogos = banco.consultar("SELECT appid, nome FROM jogos ORDER BY minutos, nome")
    pendentes = [j for j in jogos if not kb.vector_db.name_exists(f"steam-{j['appid']}")]
    feitos, sem_pagina, aviso = 0, 0, ""

    for jogo in pendentes:
        if feitos >= limite:
            break
        nome_doc = f"steam-{jogo['appid']}"
        try:
            texto = buscar_descricao(jogo["appid"])
            if texto is None:
                sem_pagina += 1
                continue
            kb.insert(name=nome_doc, text_content=texto, metadata={"appid": jogo["appid"]})
        except Exception as e:  # rede, limite da loja ou do embedding
            aviso = f" Parei por um erro ({type(e).__name__}); tente de novo em alguns minutos."
            break
        # O Agno pode apenas registrar a falha no log, então confirmamos a gravação.
        if not kb.vector_db.name_exists(nome_doc):
            aviso = " Parei porque a gravação falhou (veja o log); pode ser limite do Gemini."
            break
        feitos += 1
        time.sleep(1.5)  # evita estourar os limites das APIs

    restantes = len(pendentes) - feitos
    return f"{feitos} jogos indexados, {sem_pagina} sem página na loja, {restantes} ainda não indexados.{aviso}"
