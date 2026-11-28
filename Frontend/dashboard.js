const pantryForm = document.getElementById("pantry-form");
const ingredientInput = document.getElementById("ingredient");
const ingredients = document.getElementById("ingredients");
const pantryEmpty = document.getElementById("pantry-empty");
const pantryStatus = document.getElementById("pantry-status");
const pantry = new Set();

pantryForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const added = [];

    for (const item of ingredientInput.value.split(",")) {
        const ingredient = item.trim().toLowerCase();
        if (!ingredient || pantry.has(ingredient)) continue;
        pantry.add(ingredient);
        added.push(ingredient);

        const entry = document.createElement("li");
        const remove = document.createElement("button");
        remove.type = "button";
        remove.textContent = ingredient + " ×";
        remove.setAttribute("aria-label", "Remove " + ingredient);
        remove.addEventListener("click", () => {
            pantry.delete(ingredient);
            entry.remove();
            pantryEmpty.hidden = pantry.size > 0;
            pantryStatus.textContent = "Removed " + ingredient + ".";
            ingredientInput.focus();
        });
        entry.append(remove);
        ingredients.append(entry);
    }

    pantryEmpty.hidden = pantry.size > 0;
    pantryStatus.textContent = added.length ? "Added " + added.join(", ") + "." : "No new ingredients added.";
    pantryForm.reset();
    ingredientInput.focus();
});

const chatForm = document.getElementById("chat-form");
const promptInput = document.getElementById("prompt");
const conversation = document.getElementById("conversation");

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

function recipeCard(recipe) {
    const card = document.createElement("article");
    card.className = "recipe-card";

    const title = document.createElement("h3");
    title.textContent = recipe.title;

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

    card.append(title, meta, description, ingredientsHeading, ingredientList, stepsHeading, steps);
    return card;
}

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
            body: JSON.stringify({ ingredients: [...pantry], note: prompt }),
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
            conversation.append(recipeCard(recipe));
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
