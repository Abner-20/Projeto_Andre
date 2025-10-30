from databases import Database
from sqlalchemy import create_engine, MetaData, Table, Column, Integer, String, Text

# Define o nome do ficheiro do banco de dados (SQLite)
DATABASE_URL = "sqlite:///./recipes.db"

# Cria a conexão com o banco de dados
database = Database(DATABASE_URL)
metadata = MetaData()

# Define a estrutura da tabela "recipes"
# Usamos Text em vez de JSON para compatibilidade simples com SQLite
recipes = Table(
    "recipes",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("titulo", String(255)),
    Column("descricao", Text),
    Column("tempo_preparo", String(100)),
    Column("dificuldade", String(100)),
    Column("porcoes", String(100)),
    Column("ingredientes", Text), # Armazenaremos como JSON string
    Column("modo_preparo", Text), # Armazenaremos como JSON string
)

# Cria o ficheiro do banco de dados e a tabela
# O 'checkfirst=True' evita que a tabela seja recriada
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
metadata.create_all(engine, checkfirst=True)