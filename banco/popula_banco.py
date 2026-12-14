import json
import os
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from bson import Decimal128
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()


def _parse_data(valor: str) -> datetime | str | None:
    try:
        return datetime.strptime(valor, "%Y-%m-%d")
    except (TypeError, ValueError):
        return valor


def popular_banco(caminho_json: Path | None = None) -> int:
    caminho_json = caminho_json or Path(__file__).with_name("livros.json")
    if not caminho_json.is_file():
        raise FileNotFoundError(
            f"Arquivo de dados não encontrado: {caminho_json}. "
            "Adicione banco/livros.json antes de popular."
        )
    uri = os.getenv("MONGO_URI")
    if not uri:
        raise RuntimeError("Configure MONGO_URI no arquivo .env antes de popular o banco.")

    with caminho_json.open(encoding="utf-8") as arquivo:
        dados: list[dict[str, Any]] = json.load(arquivo)

    cliente = MongoClient(uri, serverSelectionTimeoutMS=5000)
    try:
        banco = cliente[os.getenv("MONGO_DB_NAME", "livraria")]
        colecao = banco["livros"]
        atualizados = 0
        for livro in dados:
            if not isinstance(livro.get("id"), int):
                raise ValueError("Cada livro precisa ter o campo id como número inteiro.")
            documento = {
                campo: livro[campo]
                for campo in (
                    "id",
                    "titulo",
                    "categoria",
                    "tags",
                    "autores",
                    "mais_recente_edicao",
                    "editora",
                    "descricao",
                    "isbn",
                    "estoque",
                )
                if campo in livro
            }
            documento["preco"] = Decimal128(Decimal(str(livro["preco"])))
            documento["data_publicacao"] = _parse_data(livro.get("data_publicacao"))
            colecao.update_one({"id": livro["id"]}, {"$set": documento}, upsert=True)
            atualizados += 1
        return atualizados
    finally:
        cliente.close()


if __name__ == "__main__":
    quantidade = popular_banco()
    print(f"{quantidade} livros inseridos/atualizados na coleção livraria.livros.")
