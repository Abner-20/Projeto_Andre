document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('recipe-form');
    const generateBtn = document.getElementById('generate-btn');
    const loadingDiv = document.getElementById('loading');
    const recipesGrid = document.getElementById('recipes-grid');
    const ingredientsInput = document.getElementById('ingredients-input');
    
    // Links de Navegação
    const navBuscar = document.getElementById('nav-buscar');
    const navFavoritos = document.getElementById('nav-favoritos');
    
    // Header
    const searchHeader = document.querySelector('.search-header');

    // --- EVENTO: Gerar Receita (Busca) ---
    form.addEventListener('submit', async (event) => {
        event.preventDefault();
        const ingredients = ingredientsInput.value.trim();
        if (!ingredients) {
            alert('Por favor, informe ao menos um ingrediente.');
            return;
        }
        
        recipesGrid.innerHTML = '';
        loadingDiv.classList.remove('hidden');
        generateBtn.disabled = true;
        generateBtn.innerHTML = '<div class="spinner-btn"></div> Gerando...';

        try {
            // Chama a API para gerar uma nova receita
            const response = await fetch('/generate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ prompt: ingredients }),
            });
 
            const data = await response.json();

            if (response.ok) {
                recipesGrid.innerHTML = ''; 
                // A IA só gera uma receita, então verificamos se ela já está salva
                const isSaved = await checkIfFavorite(data.titulo);
                createRecipeCard(data, isSaved); 
            } else {
                alert(`Erro: ${data.detail}`);
            }
        } catch (error) {
            console.error('Erro na requisição:', error);
            alert('Ocorreu um erro de comunicação com o servidor.');
        } finally {
            loadingDiv.classList.add('hidden');
            generateBtn.disabled = false;
            generateBtn.innerHTML = '<i class="fas fa-search"></i> Gerar Receita';
        }
    });

    /**
     * Cria o HTML do Cartão de Receita e adiciona ao grid
     * @param {object} recipeData O objeto JSON da receita (pode ou não ter 'id')
     * @param {boolean} isFavorite Se a receita já é favorita
     */
    function createRecipeCard(recipeData, isFavorite = false) {
        const card = document.createElement('div');
        card.className = 'recipe-card';
        
        // Se a receita vem do DB, ela tem um 'id'. Se vem da IA, não.
        const recipeId = recipeData.id || null; 
        
        const ingredientsHTML = recipeData.ingredientes.map(item => `<li>${item}</li>`).join('');
        const stepsHTML = recipeData.modo_preparo.map(item => `<li>${item}</li>`).join('');
        
        const favoriteClass = isFavorite ? 'saved' : '';

        // Armazena o ID do DB no botão, se existir
        card.dataset.recipeId = recipeId; 
        
        card.innerHTML = `
            <div class="recipe-card-header">
                <h2>${recipeData.titulo}</h2>
                <button class="favorite-btn ${favoriteClass}" 
                        data-recipe-json='${JSON.stringify(recipeData)}'
                        aria-label="Salvar como favorito">
                    <i class="fas fa-heart"></i>
                </button>
            </div>
            <div class="recipe-card-info">
                <div class="info-item"><i class="fas fa-clock"></i><span>${recipeData.tempo_preparo}</span></div>
                <div class="info-item"><i class="fas fa-chart-bar"></i><span>${recipeData.dificuldade}</span></div>
                <div class="info-item"><i class="fas fa-users"></i><span>${recipeData.porcoes}</span></div>
            </div>
            <div class="recipe-card-body">
                <div class="recipe-ingredients">
                    <h3>Ingredientes</h3>
                    <ul>${ingredientsHTML}</ul>
                </div>
                <div class="recipe-steps">
                    <h3>Modo de Preparo</h3>
                    <ol>${stepsHTML}</ol>
                </div>
            </div>
        `;
        
        recipesGrid.appendChild(card);
        
        // Adiciona o listener para o botão de favorito
        card.querySelector('.favorite-btn').addEventListener('click', handleFavoriteClick);
    }
    
    /**
     * Lida com o clique no botão de favorito (coração)
     */
    async function handleFavoriteClick(event) {
        const button = event.currentTarget;
        const card = button.closest('.recipe-card');
        const recipeData = JSON.parse(button.dataset.recipeJson);
        
        const isSaved = button.classList.contains('saved');

        if (isSaved) {
            // --- REMOVER DOS FAVORITOS ---
            const recipeId = card.dataset.recipeId;
            if (!recipeId) {
                 console.error("Erro: Não é possível remover receita sem ID.");
                 // Se foi gerado pela IA e salvo agora, o ID pode não estar no 'card.dataset'
                 // Uma busca pelo título seria necessária, mas vamos simplificar por agora
                 alert("Erro ao remover. Tente atualizar a página de favoritos.");
                 return;
            }
            
            try {
                await fetch(`/favorites/${recipeId}`, { method: 'DELETE' });
                button.classList.remove('saved');
                card.dataset.recipeId = null; // Remove o ID do card
                // Se estivermos na página de favoritos, remove o card da tela
                if (searchHeader.style.display === 'none') {
                    card.remove();
                }
            } catch (err) {
                alert("Erro ao remover favorito.");
            }
            
        } else {
            // --- ADICIONAR AOS FAVORITOS ---
            try {
                const response = await fetch('/favorites', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(recipeData) // Envia o JSON da receita
                });
                const savedRecipe = await response.json(); // Recebe a receita com o ID
                
                if (response.ok) {
                    button.classList.add('saved');
                    card.dataset.recipeId = savedRecipe.id; // Armazena o ID do DB no card
                    // Atualiza o JSON no botão para incluir o ID
                    button.dataset.recipeJson = JSON.stringify(savedRecipe);
                } else {
                    alert(`Erro ao salvar: ${savedRecipe.detail}`);
                }
            } catch (err) {
                alert("Erro ao salvar favorito.");
            }
        }
    }
    
    // --- LÓGICA DE NAVEGAÇÃO ---

    // Mostra a seção de busca
    navBuscar.addEventListener('click', (e) => {
        e.preventDefault();
        searchHeader.style.display = 'block';
        recipesGrid.innerHTML = '';
        ingredientsInput.value = '';
    });
    
    // Busca e mostra os favoritos
    navFavoritos.addEventListener('click', (e) => {
        e.preventDefault();
        fetchFavorites();
    });
    
    /**
     * Busca os favoritos (com ou sem termo de busca) e os exibe
     */
    async function fetchFavorites(query = '') {
        searchHeader.style.display = 'none'; // Esconde a busca
        recipesGrid.innerHTML = '';
        loadingDiv.classList.remove('hidden');
        
        try {
            const url = query ? `/favorites?q=${encodeURIComponent(query)}` : '/favorites';
            const response = await fetch(url);
            const favorites = await response.json();
            
            loadingDiv.classList.add('hidden');
            
            if (favorites.length === 0) {
                recipesGrid.innerHTML = '<p style="text-align: center; color: #666;">Você ainda não tem receitas favoritas.</p>';
            } else {
                // Exibe cada receita favorita como um card
                favorites.forEach(recipe => {
                    createRecipeCard(recipe, true); // 'true' porque ela já é favorita
                });
            }
        } catch (err) {
            loadingDiv.classList.add('hidden');
            alert("Erro ao buscar favoritos.");
        }
    }
    
    /**
     * Verifica se uma receita (pelo título) já está salva nos favoritos.
     * Isso evita salvar duplicatas.
     * @param {string} title Título da receita
     * @returns {boolean}
     */
    async function checkIfFavorite(title) {
        try {
            const response = await fetch(`/favorites?q=${encodeURIComponent(title)}`);
            const results = await response.json();
            // Verifica se algum resultado tem o título exato
            return results.some(recipe => recipe.titulo.toLowerCase() === title.toLowerCase());
        } catch (err) {
            return false;
        }
    }

});