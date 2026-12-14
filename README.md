# Livraria Raiz — catálogo com filtros MongoDB

Aplicação Flask de catálogo de livros conectada ao MongoDB Atlas. A busca combina os filtros selecionados em um único documento MongoDB, mantém os parâmetros na paginação e oferece uma página de detalhes por livro. Os scripts CRUD originais (`insert.py`, `find.py`, `update.py`, `delete.py`, `crud.py`, `consultas.py` e `teste.py`) foram mantidos.

## Tecnologias

- Python 3.10+
- Flask
- PyMongo
- python-dotenv
- MongoDB Atlas

## Instalação

No Windows PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edite `.env` com os valores do seu ambiente:

```env
MONGO_URI=mongodb+srv://USUARIO:SENHA@SEU-CLUSTER.mongodb.net/?retryWrites=true&w=majority
MONGO_DB_NAME=livraria
SECRET_KEY=uma-chave-aleatoria
FLASK_DEBUG=false
```

No Atlas, crie um usuário de banco e permita o IP da máquina em Network Access. Prefira liberar apenas os IPs necessários; não publique o arquivo `.env`.

## Dados e população do banco

Os documentos de referência da atividade usam a base `livraria.livros`. Os campos confirmados no arquivo de dados do repositório-base são `titulo`, `preco`, `categoria`, `tags` (array), `autores` (array), `mais_recente_edicao`, `data_publicacao`, `editora`, `descricao`, `isbn`, `estoque` e `id`. O campo `numero_autores` não é necessário: a contagem é feita diretamente sobre `autores`.

Coloque o arquivo JSON de livros da atividade em `banco/livros.json` e execute:

```powershell
py banco/popula_banco.py
```

O importador converte preços para `Decimal128`, datas válidas para `datetime` e usa `upsert` pelo campo `id`; ele não apaga a coleção. Defina `MONGO_DB_NAME` se o banco tiver outro nome.

## Executar

```powershell
py app.py
```

Abra <http://127.0.0.1:5000>. A aplicação inicia sem tentar conectar ao Atlas na importação. Se o Atlas não estiver configurado ou acessível, o catálogo informa a limitação e registra o erro técnico no log do Flask.

## Operadores implementados

Os controles da página `/buscar` são validados em `routes.py`, convertidos em um filtro único em `models.py` e passados tanto para `count_documents` quanto para `find`.

| Controle | Campo real | Consulta |
|---|---|---|
| Título exato | `titulo` | `{"titulo": {"$eq": "Odisseia"}}` |
| Preço acima do mínimo | `preco` | `{"preco": {"$gt": Decimal128("30")}}` |
| Preço abaixo do máximo | `preco` | `{"preco": {"$lt": Decimal128("100")}}` |
| Incluir categorias | `categoria` | `{"categoria": {"$in": ["Fantasia", "Romance"]}}` |
| Excluir categorias | `categoria` | `{"categoria": {"$nin": ["Terror"]}}` |
| Campo de edição presente | `mais_recente_edicao` | `{"mais_recente_edicao": {"$exists": true}}` |
| Todas as tags selecionadas | `tags` | `{"tags": {"$all": ["aventura", "fantasia"]}}` |
| Quantidade exata de autores | `autores` | `{"autores": {"$size": 2}}` |

O slider de preço tem limites independentes: o mínimo só adiciona `$gt` quando maior que zero; o máximo só adiciona `$lt` quando menor que R$ 500. A seleção de edição verifica a existência do campo, mesmo se seu valor for `false`. A quantidade de autores é aplicada ao array real `autores`, não a um campo derivado. Os filtros podem ser combinados e não são adicionados quando vazios.

## Testes

Execute os testes unitários sem precisar de acesso ao Atlas:

```powershell
py -m unittest discover -s tests -v
```

Para validar a conexão real com Atlas e os resultados do catálogo, configure `.env`, carregue os dados e abra a aplicação. O script `teste.py` permanece disponível para o ping usado nos exemplos originais.

## Scripts MongoDB anteriores

Os scripts de estudo CRUD seguem disponíveis para execução individual. Alguns usam bancos/coleções de exemplo distintos (`produtos`, `loja_online` e `loja_avancada`); isso é separado da aplicação de livraria, que usa `MONGO_DB_NAME` e a coleção `livros`.