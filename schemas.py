from pydantic import BaseModel
from typing import List, Optional

# --- ESTA CLASSE ESTAVA FALTANDO ---
class PromptRequest(BaseModel):
    prompt: str
    
# --- Esquema Base para Receita ---
# Estes são os campos que vêm da IA
class RecipeBase(BaseModel):
    titulo: str
    descricao: str
    tempo_preparo: str
    dificuldade: str
    porcoes: str
    ingredientes: List[str]
    modo_preparo: List[str]

# --- Esquema para Criar uma Receita no DB ---
# É o mesmo que o base, mas o usaremos para a API
class RecipeCreate(RecipeBase):
    pass

# --- Esquema para Ler uma Receita do DB ---
# Inclui o 'id' que o banco de dados gera
class RecipeInDB(RecipeBase):
    id: int

    class Config:
        from_attributes = True # Permite ao Pydantic ler dados de objetos (ORM)