import os
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from bson import Decimal128, ObjectId
from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.collection import Collection
from werkzeug.security import generate_password_hash

load_dotenv()

_client: MongoClient | None = None


class DatabaseConfigurationError(RuntimeError):
    pass


def _collection(name: str) -> Collection:
    global _client
    uri = os.getenv("MONGO_URI")
    if not uri:
        raise DatabaseConfigurationError(
            "MONGO_URI não foi configurada. Defina-a no arquivo .env."
        )
    if _client is None:
        _client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    database_name = os.getenv("MONGO_DB_NAME", "livraria")
    return _client[database_name][name]


def _object_id(value: str | ObjectId) -> ObjectId | None:
    if isinstance(value, ObjectId):
        return value
    try:
        return ObjectId(value)
    except (TypeError, ValueError):
        return None


def _decimal_price(value: str | int | float | Decimal) -> Decimal128:
    try:
        amount = Decimal(str(value).replace(",", "."))
    except (InvalidOperation, ValueError):
        raise ValueError("Informe um valor de preço válido.") from None
    if not amount.is_finite() or amount < 0:
        raise ValueError("O preço deve ser um número finito e não negativo.")
    return Decimal128(amount)


def construir_filtros(
    *,
    titulo: str = "",
    preco_min: str | None = None,
    preco_max: str | None = None,
    categorias: list[str] | None = None,
    categoria_modo: str = "incluir",
    somente_edicao_recente: bool = False,
    tags: list[str] | None = None,
    numero_autores: str | int | None = None,
) -> dict[str, Any]:
    """Converte os controles do catálogo em um filtro MongoDB combinado."""
    filtros: dict[str, Any] = {}
    titulo = titulo.strip()
    if titulo:
        if len(titulo) > 200:
            raise ValueError("O título pode ter no máximo 200 caracteres.")
        filtros["titulo"] = {"$eq": titulo}

    faixa_preco: dict[str, Decimal128] = {}
    if preco_min not in (None, ""):
        minimo = _decimal_price(preco_min)
        if minimo.to_decimal() > Decimal("500"):
            raise ValueError("O preço mínimo não pode ultrapassar R$ 500.")
        if minimo.to_decimal() > 0:
            faixa_preco["$gt"] = minimo
    if preco_max not in (None, ""):
        maximo = _decimal_price(preco_max)
        if maximo.to_decimal() > Decimal("500"):
            raise ValueError("O preço máximo não pode ultrapassar R$ 500.")
        if maximo.to_decimal() < Decimal("500"):
            faixa_preco["$lt"] = maximo
    if faixa_preco:
        if "$gt" in faixa_preco and "$lt" in faixa_preco:
            if faixa_preco["$gt"].to_decimal() >= faixa_preco["$lt"].to_decimal():
                raise ValueError("O preço mínimo deve ser menor que o máximo.")
        filtros["preco"] = faixa_preco

    categorias = [item.strip() for item in (categorias or []) if item.strip()]
    if categorias:
        if categoria_modo not in ("incluir", "excluir"):
            raise ValueError("Tipo de filtro de categoria inválido.")
        operador = "$in" if categoria_modo == "incluir" else "$nin"
        filtros["categoria"] = {operador: categorias}

    if somente_edicao_recente:
        filtros["mais_recente_edicao"] = {"$exists": True}

    tags = [item.strip() for item in (tags or []) if item.strip()]
    if tags:
        filtros["tags"] = {"$all": tags}

    if numero_autores not in (None, ""):
        try:
            quantidade = int(numero_autores)
        except (TypeError, ValueError):
            raise ValueError("A quantidade de autores deve ser um número inteiro.") from None
        if quantidade not in (1, 2, 3, 4):
            raise ValueError("Selecione uma quantidade de autores válida.")
        filtros["autores"] = {"$size": quantidade}

    return filtros


class Livro:
    CAMPOS = (
        "titulo",
        "preco",
        "categoria",
        "tags",
        "autores",
        "mais_recente_edicao",
        "data_publicacao",
        "editora",
        "descricao",
        "isbn",
        "estoque",
        "id",
    )

    def __init__(self, **dados: Any):
        for campo in self.CAMPOS:
            setattr(self, campo, dados.get(campo))

    def salvar(self) -> ObjectId:
        documento = {campo: getattr(self, campo) for campo in self.CAMPOS}
        documento = {campo: valor for campo, valor in documento.items() if valor is not None}
        resultado = _collection("livros").insert_one(documento)
        return resultado.inserted_id

    @staticmethod
    def buscar_por_id(id_livro: str | ObjectId) -> dict[str, Any] | None:
        object_id = _object_id(id_livro)
        if object_id is None:
            return None
        return _collection("livros").find_one({"_id": object_id})

    @staticmethod
    def buscar_todos() -> list[dict[str, Any]]:
        return list(_collection("livros").find({}).sort("titulo", 1))

    @staticmethod
    def buscar_livros(
        filtros: dict[str, Any] | None = None, pagina: int = 1, por_pagina: int = 12
    ) -> tuple[list[dict[str, Any]], int]:
        if pagina < 1 or por_pagina < 1:
            raise ValueError("A página e a quantidade por página devem ser positivas.")
        consulta = filtros or {}
        colecao = _collection("livros")
        total = colecao.count_documents(consulta)
        inicio = (pagina - 1) * por_pagina
        resultado = list(
            colecao.find(consulta).sort("titulo", 1).skip(inicio).limit(por_pagina)
        )
        return resultado, total

    @staticmethod
    def categorias_disponiveis() -> list[str]:
        return sorted(_collection("livros").distinct("categoria"))

    @staticmethod
    def tags_disponiveis() -> list[str]:
        return sorted(_collection("livros").distinct("tags"))


class Usuario:
    def __init__(self, nome: str, email: str, senha: str):
        self.nome = nome
        self.email = email
        self.senha = senha

    def salvar(self) -> ObjectId:
        documento = {
            "nome": self.nome,
            "email": self.email.strip().lower(),
            "senha": generate_password_hash(self.senha),
        }
        return _collection("usuarios").insert_one(documento).inserted_id

    @staticmethod
    def buscar_por_email(email: str) -> dict[str, Any] | None:
        return _collection("usuarios").find_one({"email": email.strip().lower()})

    @staticmethod
    def buscar_por_id(id_usuario: str | ObjectId) -> dict[str, Any] | None:
        object_id = _object_id(id_usuario)
        return (
            _collection("usuarios").find_one({"_id": object_id})
            if object_id is not None
            else None
        )


class Pedido:
    def __init__(
        self,
        id_usuario: str | ObjectId,
        livros: list[dict[str, Any]],
        data: datetime,
        total: Decimal | float | str,
        status: str = "pendente",
    ):
        self.id_usuario = id_usuario
        self.livros = livros
        self.data = data
        self.total = total
        self.status = status

    def salvar(self) -> ObjectId:
        id_usuario = _object_id(self.id_usuario)
        if id_usuario is None:
            raise ValueError("O identificador do usuário não é válido.")
        documento = {
            "id_usuario": id_usuario,
            "livros": self.livros,
            "data": self.data,
            "total": _decimal_price(self.total),
            "status": self.status,
        }
        return _collection("pedidos").insert_one(documento).inserted_id

    @staticmethod
    def buscar_por_usuario(id_usuario: str | ObjectId) -> list[dict[str, Any]]:
        object_id = _object_id(id_usuario)
        if object_id is None:
            return []
        return list(_collection("pedidos").find({"id_usuario": object_id}).sort("data", -1))

    @staticmethod
    def buscar_por_id(id_pedido: str | ObjectId) -> dict[str, Any] | None:
        object_id = _object_id(id_pedido)
        return (
            _collection("pedidos").find_one({"_id": object_id})
            if object_id is not None
            else None
        )
