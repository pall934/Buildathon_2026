
document.addEventListener("DOMContentLoaded", () => {

    const form = document.getElementById("ai-form");
    const chat = document.getElementById("ai-chat");
    const question = document.getElementById("ai-question");
    const agent = document.getElementById("ai-agent");
    const send = document.getElementById("ai-send");
    const progress = document.getElementById("ai-progress");
    const status = document.getElementById("ai-status");
    const csrf = document.getElementById("ai-csrf").value;

    let busy = false;

    async function checkConnection() {

        status.textContent = "Checking local AI...";

        try {

            const response = await fetch("/ai/status");

            if (!response.ok) {
                throw new Error("Connection failed");
            }

            const data = await response.json();

            if (data.online && data.model_available) {

                status.textContent =
                    "Online - " + data.model;

                status.style.color = "#16a34a";

            } else {

                status.textContent =
                    "Ollama or model unavailable";

                status.style.color = "#dc2626";

            }

        } catch {

            status.textContent =
                "Unable to connect to local AI";

            status.style.color = "#dc2626";

        }

    }

    function addMessage(text, type) {

        const message = document.createElement("div");

        message.className =
            "ai-message ai-" + type;

        message.textContent = text;

        chat.appendChild(message);

        chat.scrollTop = chat.scrollHeight;

        return message;

    }

    function addSources(sources) {

        if (!sources || sources.length === 0) {
            return;
        }

        const container = document.createElement("div");

        container.className =
            "ai-message ai-assistant";

        const title = document.createElement("strong");

        title.textContent =
            "Retrieved educational references";

        container.appendChild(title);

        sources.forEach(source => {

            const row = document.createElement("div");

            row.className = "ai-source";

            const link = document.createElement("a");

            try {

                const url = new URL(source.url);

                if (url.protocol !== "https:") {
                    return;
                }

                link.href = url.href;

            } catch {

                return;

            }

            link.target = "_blank";
            link.rel = "noopener noreferrer";

            link.textContent =
                source.id + " - " +
                source.title + " (" +
                source.source + ")";

            row.appendChild(link);

            container.appendChild(row);

        });

        chat.appendChild(container);

        chat.scrollTop = chat.scrollHeight;

    }

    form.addEventListener("submit", async event => {

        event.preventDefault();

        if (busy) {
            return;
        }

        const text = question.value.trim();

        if (!text) {
            return;
        }

        busy = true;

        addMessage(text, "user");

        question.value = "";

        send.disabled = true;

        progress.textContent =
            "Local AI is generating a response. Please wait...";

        try {

            const response = await fetch("/ai/ask", {

                method: "POST",

                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrf
                },

                body: JSON.stringify({
                    question: text,
                    agent: agent.value
                })

            });

            const data = await response.json();

            if (!response.ok) {

                throw new Error(
                    data.error || "AI request failed"
                );

            }

            addMessage(
                data.agent + "\n\n" + data.answer,
                "assistant"
            );

            addSources(data.sources);

            addMessage(
                data.disclaimer,
                "assistant"
            );

        } catch (error) {

            addMessage(
                "Error: " + error.message,
                "assistant"
            );

        } finally {

            busy = false;

            send.disabled = false;

            progress.textContent = "";

        }

    });

    document.querySelectorAll(".ai-example")
        .forEach(button => {

            button.addEventListener("click", () => {

                question.value =
                    button.dataset.question;

                question.focus();

            });

        });

    document.getElementById("check-ai")
        .addEventListener("click", checkConnection);

    document.getElementById("clear-ai-history")
        .addEventListener("click", async () => {

            if (busy) {
                return;
            }

            if (!confirm(
                "Delete your saved AI conversations?"
            )) {
                return;
            }

            try {

                const response = await fetch(
                    "/ai/history/clear",
                    {
                        method: "POST",
                        headers: {
                            "X-CSRFToken": csrf
                        }
                    }
                );

                if (!response.ok) {
                    throw new Error("Delete failed");
                }

                window.location.reload();

            } catch {

                alert("Unable to clear history.");

            }

        });

    checkConnection();

});
