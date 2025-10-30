import os
import google.generativeai as genai
import json
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from typing import List

# Nossas novas importações (sem 'models')
from database import database, recipes # Importa 'recipes' diretamente daqui
import schemas

from dotenv import load_dotenv

# Carrega variáveis do .env
load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")
if not api_key:
    raise RuntimeError("Variável de ambiente GOOGLE_API_KEY não encontrada.")

try:
    genai.configure(api_key=api_key)
except Exception as e:
    raise RuntimeError(f"Erro ao configurar a API Key: {e}")

MODEL_NAME = "gemini-2.5-flash"

# --- Configuração do FastAPI ---
app = FastAPI(title="Master Chef API")
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# --- Eventos de Startup/Shutdown do Banco de Dados ---
@app.on_event("startup")
async def startup():
    await database.connect()

@app.on_event("shutdown")
async def shutdown():
    await database.disconnect()

# --- Endpoint 1: Servir o Frontend ---
@app.get("/")
async def read_root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

# --- Endpoint 2: Gerar Receita (da IA) ---
@app.post("/generate", response_model=schemas.RecipeBase) 
async def generate_text(request: schemas.PromptRequest): 
    ingredients = request.prompt
    if not ingredients or not ingredients.strip():
        raise HTTPException(status_code=400, detail="A lista de ingredientes não pode estar vazia.")
        
    try:
        model = genai.GenerativeModel(MODEL_NAME)
        
        # O prompt (com as regras de ingredientes)
        full_prompt = f"""
        Você é um chef de cozinha profissional (Master Chef) com um desafio.
        Sua tarefa é criar uma receita usando **estritamente** os seguintes ingredientes: {ingredients}.
        
        REGRAS IMPORTANTES:
        1. Você **SÓ PODE** usar os ingredientes da lista: {ingredients}.
        2. Você **PODE ASSUMIR** que o usuário tem apenas o básico: **sal, pimenta, água e óleo/azeite**.
        3. Você **NÃO PODE** adicionar nenhum outro ingrediente (como alho, cebola, manteiga, farinha, ervas, etc.) a menos que eles estejam explicitamente listados em: {ingredients}.
        
        Responda **APENAS** com um objeto JSON válido, seguindo esta estrutura exata:
        {{
          "titulo": "Nome da Receita",
          "descricao": "Uma descrição curta e apetitosa da receita (1-2 frases).",
          "tempo_preparo": "Tempo total (ex: 45 min)",
          "dificuldade": "Nível (ex: Fácil, Média, Difícil)",
          "porcoes": "Rendimento (ex: 4 porções)",
          "ingredientes": ["Lista de ingredientes (apenas os permitidos)"],
          "modo_preparo": ["Passo 1: Faça isso...", "Passo 2: Faça aquilo..."]
        }}
        Não inclua nenhum texto, explicação ou formatação markdown (como ```json) antes ou depois do objeto JSON.
        """
        
        safety_settings = [
            {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"},
        ]

        response = await model.generate_content_async(full_prompt, safety_settings=safety_settings)

        try:
            # ---
            # --- INÍCIO DA CORREÇÃO ---
            # ---
            text_response = response.text
            
            # Limpa os marcadores ```json e ``` que a IA adiciona
            # (Exatamente o problema do seu log de erro)
            
            # Encontra o primeiro { e o último } para extrair o JSON puro
            start_index = text_response.find('{')
            end_index = text_response.rfind('}')
            
            if start_index == -1 or end_index == -1:
                raise ValueError("JSON de abertura ou fechamento não encontrado na resposta.")

            # Extrai o JSON limpo
            cleaned_json_text = text_response[start_index:end_index+1]
            
            # Valida o JSON limpo
            recipe_data = schemas.RecipeBase.model_validate_json(cleaned_json_text) 
            # ---
            # --- FIM DA CORREÇÃO ---
            # ---
            
            return recipe_data
            
        except Exception as pydantic_error:
            print(f"Erro: A IA não retornou um JSON válido ou compatível. {pydantic_error}")
            print(f"Resposta recebida (original): {response.text}") # Alterado para 'response.text'
            raise HTTPException(status_code=500, detail="O Chef Gemini teve um problema ao formatar a receita. Tente novamente.")
        
    except Exception as e:
        print(f"Ocorreu um erro DETALhado: {e}")
        raise HTTPException(status_code=500, detail=f"Não foi possível se comunicar com o Chef Gemini: {str(e)}")

# --- Endpoint 3: Adicionar Receita aos Favoritos ---
@app.post("/favorites", response_model=schemas.RecipeInDB)
async def add_favorite(recipe: schemas.RecipeCreate):
    # Converte as listas de ingredientes e preparo em strings JSON para salvar no DB
    ingredientes_str = json.dumps(recipe.ingredientes)
    modo_preparo_str = json.dumps(recipe.modo_preparo)
    
    query = recipes.insert().values(
        titulo=recipe.titulo,
        descricao=recipe.descricao,
        tempo_preparo=recipe.tempo_preparo,
        dificuldade=recipe.dificuldade,
        porcoes=recipe.porcoes,
        ingredientes=ingredientes_str,
        modo_preparo=modo_preparo_str
    )
    last_record_id = await database.execute(query)
    
    # Retorna o objeto completo, incluindo o novo ID
    return {**recipe.model_dump(), "id": last_record_id}

# --- Endpoint 4: Buscar/Listar Receitas Favoritas ---
@app.get("/favorites", response_model=List[schemas.RecipeInDB])
async def get_favorites(q: str = None): # 'q' é o parâmetro de busca (query)
    query = recipes.select()
    if q:
        # Busca no título OU nos ingredientes
        search_term = f"%{q}%"
        query = query.where(
            recipes.c.titulo.ilike(search_term) | 
            recipes.c.ingredientes.ilike(search_term)
        )
    
    query = query.order_by(recipes.c.id.desc()) # Mais recentes primeiro
    results = await database.fetch_all(query)
    
    # Converte as strings JSON de volta para listas
    recipes_list = []
    for r in results:
        recipes_list.append(
            schemas.RecipeInDB(
                id=r.id,
                titulo=r.titulo,
                descricao=r.descricao,
                tempo_preparo=r.tempo_preparo,
                dificuldade=r.dificuldade,
                porcoes=r.porcoes,
                ingredientes=json.loads(r.ingredientes),
                modo_preparo=json.loads(r.modo_preparo)
            )
        )
    return recipes_list

# --- Endpoint 5: Remover Receita dos Favoritos ---
@app.delete("/favorites/{recipe_id}", status_code=204)
async def delete_favorite(recipe_id: int):
    query = recipes.delete().where(recipes.c.id == recipe_id)
    result = await database.execute(query)
    
    if not result:
        raise HTTPException(status_code=404, detail="Receita favorita não encontrada.")
    return {"ok": True}