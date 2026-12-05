"""Banco SQLite com a biblioteca de jogos."""
import sqlite3
from contextlib import contextmanager

CAMINHO = "jogos.db"


@contextmanager
def conectar():
    con = sqlite3.connect(CAMINHO)
    con.row_factory = sqlite3.Row
    try:
        with con:  # commit automático (ou rollback em caso de erro)
            con.execute(
                """CREATE TABLE IF NOT EXISTS jogos (
                       appid INTEGER PRIMARY KEY,
                       nome TEXT NOT NULL,
                       minutos INTEGER NOT NULL DEFAULT 0
                   )"""
            )
            con.execute(
                """CREATE TABLE IF NOT EXISTS desejos (
                       itad_id TEXT PRIMARY KEY,
                       nome TEXT NOT NULL,
                       preco_alvo REAL NOT NULL DEFAULT 0
                   )"""
            )
            yield con
    finally:
        con.close()


def substituir_biblioteca(jogos: list[dict]) -> int:
    with conectar() as con:
        con.execute("DELETE FROM jogos")
        con.executemany(
            "INSERT INTO jogos (appid, nome, minutos) VALUES (:appid, :nome, :minutos)",
            jogos,
        )
    return len(jogos)


def consultar(sql: str, params: tuple = ()) -> list[dict]:
    with conectar() as con:
        return [dict(linha) for linha in con.execute(sql, params)]
