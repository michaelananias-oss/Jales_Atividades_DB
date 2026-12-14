from decimal import Decimal
from typing import Any

from bson import Decimal128
from flask import Blueprint, current_app, render_template, request
from pymongo.errors import PyMongoError

from models import (
    DatabaseConfigurationError,
    Livro,
    construir_filtros,
)

catalogo = Blueprint("catalogo", __name__)
POR_PAGINA = 12


def _pagina_recebida() -> int:
    try:
        pagina = int(request.args.get("pagina", "1"))
    except ValueError:
        raise ValueError("O número da página informado não é válido.") from None
    if pagina < 1:
        raise ValueError("O número da página deve ser maior que zero.")
    return pagina


def _parametros_ativos() -> dict[str, Any]:
    parametros: dict[str, Any] = {}
    for chave in ("titulo", "preco_min", "preco_max", "categoria_modo", "numero_autores"):
        valor = request.args.get(chave, "").strip()
        if valor:
            parametros[chave] = valor
    for chave in ("categorias", "tags"):
        valores = request.args.getlist(chave)
        if valores:
            parametros[chave] = valores
    if request.args.get("somente_edicao_recente") == "1":
        parametros["somente_edicao_recente"] = "1"
    return parametros


def _pagina_catalogo(
    *,
    livros: list[dict[str, Any]] | None = None,
    total: int = 0,
    pagina: int = 1,
    categorias: list[str] | None = None,
    tags: list[str] | None = None,
    erro: str | None = None,
    status: int = 200,
):
    parametros = _parametros_ativos()
    total_paginas = (total + POR_PAGINA - 1) // POR_PAGINA
    return (
        render_template(
            "catalogo.html",
            livros=livros or [],
            total=total,
            pagina=pagina,
            total_paginas=total_paginas,
            categorias=categorias or [],
            tags=tags or [],
            parametros=parametros,
            erro=erro,
        ),
        status,
    )


@catalogo.app_template_filter("moeda")
def moeda(valor: Any) -> str:
    if isinstance(valor, Decimal128):
        valor = valor.to_decimal()
    if valor is None:
        return "—"
    preco = Decimal(str(valor))
    return f"R$ {preco:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


@catalogo.get("/")
def inicio():
    return buscar()


@catalogo.get("/buscar")
def buscar():
    try:
        pagina = _pagina_recebida()
        categorias = Livro.categorias_disponiveis()
        tags = Livro.tags_disponiveis()
        selecionadas = request.args.getlist("categorias")
        tags_selecionadas = request.args.getlist("tags")
        campo_edicao = request.args.getlist("somente_edicao_recente")
        if len(campo_edicao) > 1 or (campo_edicao and campo_edicao != ["1"]):
            raise ValueError("O valor do filtro de edição recente é inválido.")
        if any(valor not in categorias for valor in selecionadas):
            raise ValueError("Uma das categorias selecionadas não está disponível.")
        if any(valor not in tags for valor in tags_selecionadas):
            raise ValueError("Uma das tags selecionadas não está disponível.")
        filtros = construir_filtros(
            titulo=request.args.get("titulo", ""),
            preco_min=request.args.get("preco_min"),
            preco_max=request.args.get("preco_max"),
            categorias=selecionadas,
            categoria_modo=request.args.get("categoria_modo", "incluir"),
            somente_edicao_recente=bool(campo_edicao),
            tags=tags_selecionadas,
            numero_autores=request.args.get("numero_autores"),
        )
        livros, total = Livro.buscar_livros(filtros, pagina, POR_PAGINA)
        return _pagina_catalogo(
            livros=livros,
            total=total,
            pagina=pagina,
            categorias=categorias,
            tags=tags,
        )
    except ValueError as exc:
        return _pagina_catalogo(erro=str(exc), status=400)
    except (DatabaseConfigurationError, PyMongoError):
        current_app.logger.exception("Não foi possível consultar o catálogo no MongoDB.")
        return _pagina_catalogo(
            erro=(
                "Não foi possível acessar o catálogo. Configure MONGO_URI e verifique "
                "a conexão com o MongoDB Atlas."
            ),
            status=503,
        )


@catalogo.get("/livro/<id_livro>")
def detalhe_livro(id_livro: str):
    try:
        livro = Livro.buscar_por_id(id_livro)
    except (DatabaseConfigurationError, PyMongoError):
        current_app.logger.exception("Não foi possível consultar o livro no MongoDB.")
        return render_template(
            "livro.html",
            livro=None,
            erro="Não foi possível acessar o MongoDB. Verifique a configuração do Atlas.",
        ), 503
    if livro is None:
        return render_template(
            "livro.html", livro=None, erro="Livro não encontrado."
        ), 404
    return render_template("livro.html", livro=livro, erro=None)
