const form = document.getElementById("forgot-password-form");
const submit = form.querySelector('button[type="submit"]');
const message = document.getElementById("message");

form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (submit.disabled) return;

    submit.disabled = true;
    message.classList.remove("error");
    form.hidden = true;
    message.textContent = "If an account exists for that email, reset instructions are on the way.";

    const signIn = document.createElement("a");
    signIn.href = "login.html";
    signIn.textContent = "Back to sign in";
    signIn.className = "forgot-password";
    message.insertAdjacentElement("afterend", signIn);
    signIn.focus();
});
