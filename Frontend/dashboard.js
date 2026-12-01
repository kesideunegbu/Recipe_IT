const pantryForm = document.getElementById("pantry-form");
const ingredientInput = document.getElementById("ingredient");
const ingredients = document.getElementById("ingredients");
const pantryEmpty = document.getElementById("pantry-empty");
const pantryStatus = document.getElementById("pantry-status");
const pantry = new Map();
const scanForm = document.getElementById("scan-form");
const photoInput = document.getElementById("fridge-photo");
const photoPreview = document.getElementById("photo-preview");
const scanButton = document.getElementById("scan-button");
const scanStatus = document.getElementById("scan-status");
const scanResults = document.getElementById("scan-results");
const scanSuggestions = document.getElementById("scan-suggestions");
const addSuggestionsButton = document.getElementById("add-suggestions");
let photoPreviewUrl = null;

function renderPantryItems(items) {
    pantry.clear();
    ingredients.replaceChildren();
    for (const item of items) {
        pantry.set(item.name, item.id);
        const entry = document.createElement("li");
        const remove = document.createElement("button");
        remove.type = "button";
        remove.textContent = item.name + " ×";
        remove.setAttribute("aria-label", "Remove " + item.name);
        remove.addEventListener("click", async () => {
            remove.disabled = true;
            try {
                const response = await fetch("/api/pantry/" + item.id, { method: "DELETE" });
                if (response.status === 401) {
                    window.location.assign("login.html");
                    return;
                }
                const data = await response.json().catch(() => ({}));
                if (!response.ok) throw new Error(data.error || "Could not remove ingredient.");
                pantry.delete(item.name);
                entry.remove();
                pantryEmpty.hidden = pantry.size > 0;
                pantryStatus.textContent = "Removed " + item.name + ".";
            } catch (error) {
                remove.disabled = false;
                pantryStatus.textContent = error.message || "Could not remove ingredient.";
            }
        });
        entry.append(remove);
        ingredients.append(entry);
    }
    pantryEmpty.hidden = pantry.size > 0;
}

async function loadPantry() {
    try {
        const response = await fetch("/api/pantry");
        if (response.status === 401) {
            window.location.assign("login.html");
            return;
        }
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.error || "Could not load pantry.");
        renderPantryItems(data.items);
    } catch (error) {
        pantryStatus.textContent = error.message || "Could not load pantry.";
    }
}

pantryForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const addButton = pantryForm.querySelector('button[type="submit"]');
    const requested = ingredientInput.value.split(",").map((item) => item.trim()).filter(Boolean);
    if (!requested.length || addButton.disabled) return;
    addButton.disabled = true;
    try {
        const response = await fetch("/api/pantry", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ingredients: requested }),
        });
        if (response.status === 401) {
            window.location.assign("login.html");
            return;
        }
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.error || "Could not save ingredients.");
        renderPantryItems(data.items);
        pantryStatus.textContent = data.added.length
            ? "Added " + data.added.join(", ") + "."
            : "Those ingredients are already in your pantry.";
        pantryForm.reset();
        ingredientInput.focus();
    } catch (error) {
        pantryStatus.textContent = error.message || "Could not save ingredients.";
    } finally {
        addButton.disabled = false;
    }
});

photoInput.addEventListener("change", () => {
    if (photoPreviewUrl) URL.revokeObjectURL(photoPreviewUrl);
    photoPreviewUrl = photoInput.files[0] ? URL.createObjectURL(photoInput.files[0]) : null;
    photoPreview.src = photoPreviewUrl || "";
    photoPreview.hidden = !photoPreviewUrl;
    scanResults.hidden = true;
    scanStatus.classList.remove("error");
    scanStatus.textContent = "";
});

scanForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const image = photoInput.files[0];
    if (!image || scanButton.disabled) return;

    scanButton.disabled = true;
    scanStatus.classList.remove("error");
    scanStatus.textContent = "Scanning the photo…";
    scanResults.hidden = true;
    try {
        const formData = new FormData();
        formData.append("image", image);
        const response = await fetch("/api/pantry/recognize-image", {
            method: "POST",
            body: formData,
        });
        if (response.status === 401) {
            window.location.assign("login.html");
            return;
        }
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.error || "Could not scan this photo.");

        scanSuggestions.replaceChildren();
        data.ingredients.forEach((name, index) => {
            const item = document.createElement("li");
            const label = document.createElement("label");
            const checkbox = document.createElement("input");
            checkbox.type = "checkbox";
            checkbox.value = name;
            checkbox.checked = true;
            checkbox.id = "scan-suggestion-" + index;
            const text = document.createElement("span");
            text.textContent = name;
            label.htmlFor = checkbox.id;
            label.append(checkbox, text);
            item.append(label);
            scanSuggestions.append(item);
        });
        scanResults.hidden = false;
        scanStatus.textContent = "Review the suggestions, then choose which to add.";
    } catch (error) {
        scanStatus.classList.add("error");
        scanStatus.textContent = error.message || "Could not scan this photo.";
    } finally {
        scanButton.disabled = false;
    }
});

addSuggestionsButton.addEventListener("click", async () => {
    const selected = [...scanSuggestions.querySelectorAll('input[type="checkbox"]:checked')]
        .map((checkbox) => checkbox.value);
    if (!selected.length || addSuggestionsButton.disabled) {
        scanStatus.textContent = "Select at least one ingredient to add.";
        return;
    }

    addSuggestionsButton.disabled = true;
    scanStatus.classList.remove("error");
    scanStatus.textContent = "Adding ingredients…";
    try {
        const response = await fetch("/api/pantry", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ingredients: selected }),
        });
        if (response.status === 401) {
            window.location.assign("login.html");
            return;
        }
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.error || "Could not save ingredients.");
        renderPantryItems(data.items);
        scanResults.hidden = true;
        scanStatus.textContent = data.added.length
            ? "Added " + data.added.join(", ") + " to your pantry."
            : "Those ingredients are already in your pantry.";
    } catch (error) {
        scanStatus.classList.add("error");
        scanStatus.textContent = error.message || "Could not save ingredients.";
    } finally {
        addSuggestionsButton.disabled = false;
    }
});

const chatForm = document.getElementById("chat-form");
const promptInput = document.getElementById("prompt");
const conversation = document.getElementById("conversation");
const savedRecipesList = document.getElementById("saved-recipes-list");
const savedRecipesEmpty = document.getElementById("saved-recipes-empty");
const savedRecipesStatus = document.getElementById("saved-recipes-status");

for (const suggestion of document.querySelectorAll(".suggestions button")) {
    suggestion.addEventListener("click", () => {
        promptInput.value = suggestion.textContent;
        promptInput.focus();
    });
}

const sendButton = chatForm.querySelector('button[type="submit"]');

// Add a chat bubble. Text always goes in with textContent (never
// innerHTML), so nothing in a Gemini reply can run as code on this page.
function say(className, text) {
    const bubble = document.createElement("p");
    bubble.className = className;
    bubble.textContent = text;
    conversation.append(bubble);
    conversation.scrollTop = conversation.scrollHeight;
    return bubble;
}

function recipeCard(recipe, options = {}) {
    const card = document.createElement("article");
    card.className = "recipe-card";

    const title = document.createElement("h3");
    title.textContent = recipe.title;
    const heading = document.createElement("div");
    heading.className = "recipe-card-header";
    heading.append(title);
    const action = document.createElement("button");
    action.type = "button";
    action.className = "recipe-action";
    if (options.saved) {
        action.textContent = "Delete";
        action.setAttribute("aria-label", "Delete saved recipe " + recipe.title);
        action.addEventListener("click", () => deleteSavedRecipe(recipe.id, card, action));
    } else {
        action.textContent = "Save recipe";
        action.addEventListener("click", () => saveRecipe(recipe, options, action));
    }
    heading.append(action);

    const meta = document.createElement("p");
    meta.className = "recipe-meta";
    const facts = [];
    if (recipe.prep_minutes) facts.push(recipe.prep_minutes + " min");
    if (recipe.servings) facts.push("serves " + recipe.servings);
    meta.textContent = facts.join(" · ");

    const description = document.createElement("p");
    description.textContent = recipe.description;

    const ingredientList = document.createElement("ul");
    for (const item of recipe.ingredients) {
        const li = document.createElement("li");
        li.textContent = (item.amount ? item.amount + " " : "") + item.name;
        if (!item.in_pantry) {
            const need = document.createElement("span");
            need.className = "need";
            need.textContent = "need to buy";
            li.append(need);
        }
        ingredientList.append(li);
    }

    const steps = document.createElement("ol");
    for (const step of recipe.steps) {
        const li = document.createElement("li");
        li.textContent = step;
        steps.append(li);
    }

    const ingredientsHeading = document.createElement("h4");
    ingredientsHeading.textContent = "Ingredients";
    const stepsHeading = document.createElement("h4");
    stepsHeading.textContent = "Steps";

    card.append(heading, meta, description, ingredientsHeading, ingredientList, stepsHeading, steps);
    return card;
}

function renderSavedRecipes(recipes) {
    savedRecipesList.replaceChildren();
    for (const recipe of recipes) {
        savedRecipesList.append(recipeCard(recipe, { saved: true }));
    }
    savedRecipesEmpty.hidden = recipes.length > 0;
}

async function loadSavedRecipes() {
    try {
        const response = await fetch("/api/recipes");
        if (response.status === 401) {
            window.location.assign("login.html");
            return;
        }
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.error || "Could not load saved recipes.");
        renderSavedRecipes(data.recipes);
    } catch (error) {
        savedRecipesStatus.textContent = error.message || "Could not load saved recipes.";
    }
}

async function saveRecipe(recipe, options, button) {
    button.disabled = true;
    try {
        const response = await fetch("/api/recipes", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                ...recipe,
                source_ingredients: options.sourceIngredients,
                model: options.model,
            }),
        });
        if (response.status === 401) {
            window.location.assign("login.html");
            return;
        }
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.error || "Could not save recipe.");
        button.textContent = "Saved";
        savedRecipesList.prepend(recipeCard(data.recipe, { saved: true }));
        savedRecipesEmpty.hidden = true;
        savedRecipesStatus.textContent = "Saved " + data.recipe.title + ".";
    } catch (error) {
        button.disabled = false;
        savedRecipesStatus.textContent = error.message || "Could not save recipe.";
    }
}

async function deleteSavedRecipe(id, card, button) {
    button.disabled = true;
    try {
        const response = await fetch("/api/recipes/" + id, { method: "DELETE" });
        if (response.status === 401) {
            window.location.assign("login.html");
            return;
        }
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.error || "Could not delete recipe.");
        card.remove();
        savedRecipesEmpty.hidden = savedRecipesList.childElementCount > 0;
        savedRecipesStatus.textContent = "Saved recipe deleted.";
    } catch (error) {
        button.disabled = false;
        savedRecipesStatus.textContent = error.message || "Could not delete recipe.";
    }
}

loadPantry();
loadSavedRecipes();

chatForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const prompt = promptInput.value.trim();
    if (!prompt || sendButton.disabled) return;

    say("user-message", prompt);
    chatForm.reset();

    if (pantry.size === 0) {
        say("assistant-message", "Add a few ingredients to your pantry first, then ask me again.");
        ingredientInput.focus();
        return;
    }

    sendButton.disabled = true;
    const started = Date.now();
    const thinking = say("assistant-message thinking", "Cooking up recipes…");
    // Show elapsed time so a slow reply doesn't look frozen.
    const timer = setInterval(() => {
        thinking.textContent = "Cooking up recipes… " + Math.round((Date.now() - started) / 1000) + "s";
    }, 1000);

    try {
        const response = await fetch("/api/recipes/generate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ingredients: [...pantry.keys()], note: prompt }),
        });
        if (response.status === 401) {
            window.location.assign("login.html");
            return;
        }
        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
            thinking.className = "assistant-message error";
            thinking.textContent = data.error || "Something went wrong. Please try again.";
            return;
        }

        const count = data.recipes.length;
        thinking.className = "assistant-message";
        thinking.textContent = "Here " + (count === 1 ? "is 1 idea" : "are " + count + " ideas") +
            " using your pantry:";
        for (const recipe of data.recipes) {
            conversation.append(recipeCard(recipe, {
                sourceIngredients: data.ingredients,
                model: data.model,
            }));
        }
        thinking.scrollIntoView({ block: "start", behavior: "smooth" });
    } catch {
        thinking.className = "assistant-message error";
        thinking.textContent = "Could not reach the server. Please try again.";
    } finally {
        clearInterval(timer);
        sendButton.disabled = false;
        promptInput.focus();
    }
});
