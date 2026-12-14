import os
import unittest
from decimal import Decimal
from unittest.mock import patch

from bson import Decimal128

from app import app
from models import Livro, construir_filtros


class FiltrosMongoDBTests(unittest.TestCase):
    def test_builds_all_requested_operators_together(self):
        filtros = construir_filtros(
            titulo=" Dom Quixote ",
            preco_min="30",
            preco_max="100",
            categorias=["Clássico", "Romance"],
            categoria_modo="excluir",
            somente_edicao_recente=True,
            tags=["aventura", "fantasia"],
            numero_autores="2",
        )

        self.assertEqual(filtros["titulo"], {"$eq": "Dom Quixote"})
        self.assertEqual(filtros["preco"]["$gt"], Decimal128(Decimal("30")))
        self.assertEqual(filtros["preco"]["$lt"], Decimal128(Decimal("100")))
        self.assertEqual(filtros["categoria"], {"$nin": ["Clássico", "Romance"]})
        self.assertEqual(filtros["mais_recente_edicao"], {"$exists": True})
        self.assertEqual(filtros["tags"], {"$all": ["aventura", "fantasia"]})
        self.assertEqual(filtros["autores"], {"$size": 2})

    def test_inclusion_and_open_ended_price_ranges(self):
        filtros = construir_filtros(
            preco_min="25", categorias=["Fantasia"], categoria_modo="incluir"
        )
        self.assertEqual(filtros["preco"], {"$gt": Decimal128(Decimal("25"))})
        self.assertEqual(filtros["categoria"], {"$in": ["Fantasia"]})
        self.assertNotIn("titulo", filtros)
        self.assertNotIn("tags", filtros)

        abaixo = construir_filtros(preco_max="75")
        self.assertEqual(abaixo["preco"], {"$lt": Decimal128(Decimal("75"))})

    def test_rejects_invalid_price_and_author_count(self):
        with self.assertRaises(ValueError):
            construir_filtros(preco_min="100", preco_max="50")
        with self.assertRaises(ValueError):
            construir_filtros(preco_min="nan")
        with self.assertRaises(ValueError):
            construir_filtros(preco_max="501")
        with self.assertRaises(ValueError):
            construir_filtros(numero_autores="3+")

    def test_pagination_passes_combined_query_to_mongo(self):
        class FakeCursor:
            def sort(self, *_):
                return self

            def skip(self, value):
                self.offset = value
                return self

            def limit(self, value):
                self.page_size = value
                return self

            def __iter__(self):
                return iter([{"titulo": "Livro"}])

        class FakeCollection:
            def count_documents(self, query):
                self.count_query = query
                return 13

            def find(self, query):
                self.find_query = query
                self.cursor = FakeCursor()
                return self.cursor

        collection = FakeCollection()
        filtros = {"titulo": {"$eq": "Livro"}, "autores": {"$size": 2}}
        with patch("models._collection", return_value=collection):
            livros, total = Livro.buscar_livros(filtros, pagina=2, por_pagina=12)

        self.assertEqual(livros, [{"titulo": "Livro"}])
        self.assertEqual(total, 13)
        self.assertEqual(collection.find_query, filtros)
        self.assertEqual(collection.count_query, filtros)
        self.assertEqual(collection.cursor.offset, 12)
        self.assertEqual(collection.cursor.page_size, 12)

    def test_catalog_page_renders_database_configuration_error(self):
        app.config["TESTING"] = True
        with patch.dict(os.environ, {"MONGO_URI": ""}):
            resposta = app.test_client().get("/")

        self.assertEqual(resposta.status_code, 503)
        self.assertIn(b"Configure MONGO_URI", resposta.data)
        self.assertIn(b"Limpar filtros", resposta.data)

    def test_route_combines_filters_and_keeps_them_in_pagination(self):
        app.config["TESTING"] = True
        query_string = {
            "pagina": "2",
            "titulo": "Odisseia",
            "preco_min": "20",
            "preco_max": "150",
            "categorias": ["Clássico"],
            "categoria_modo": "excluir",
            "somente_edicao_recente": "1",
            "tags": ["aventura", "fantasia"],
            "numero_autores": "2",
        }
        with (
            patch("routes.Livro.categorias_disponiveis", return_value=["Clássico"]),
            patch("routes.Livro.tags_disponiveis", return_value=["aventura", "fantasia"]),
            patch("routes.Livro.buscar_livros", return_value=([], 14)) as buscar_livros,
        ):
            resposta = app.test_client().get("/buscar", query_string=query_string)

        self.assertEqual(resposta.status_code, 200)
        filtros = buscar_livros.call_args.args[0]
        self.assertEqual(filtros["titulo"], {"$eq": "Odisseia"})
        self.assertEqual(filtros["preco"]["$gt"], Decimal128(Decimal("20")))
        self.assertEqual(filtros["preco"]["$lt"], Decimal128(Decimal("150")))
        self.assertEqual(filtros["categoria"], {"$nin": ["Clássico"]})
        self.assertEqual(filtros["mais_recente_edicao"], {"$exists": True})
        self.assertEqual(filtros["tags"], {"$all": ["aventura", "fantasia"]})
        self.assertEqual(filtros["autores"], {"$size": 2})
        self.assertIn(b"pagina=1", resposta.data)
        self.assertIn(b"categoria_modo=excluir", resposta.data)
        self.assertIn(b"tags=aventura", resposta.data)


if __name__ == "__main__":
    unittest.main()
