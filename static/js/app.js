
document.addEventListener("DOMContentLoaded", () => {

    const body = document.body;

    const themeButton = document.getElementById("themeButton");
    const accessButton = document.getElementById("accessibilityButton");
    const menuButton = document.getElementById("menuToggle");

    let toastTimer;

    function notify(message) {
        const toast = document.getElementById("toast");

        if (!toast) return;

        toast.textContent = message;
        toast.style.display = "block";

        clearTimeout(toastTimer);

        toastTimer = setTimeout(() => {
            toast.style.display = "none";
        }, 3500);
    }

    window.ayuNotify = notify;

    // Restore display preferences

    if (body.dataset.theme === "dark") {
        body.classList.add("dark");
    }

    if (body.dataset.accessible === "true") {
        body.classList.add("accessible");
    }

    function updateButtons() {
        if (themeButton) {
            themeButton.textContent =
                body.classList.contains("dark") ? "☀" : "☾";

            themeButton.setAttribute(
                "aria-pressed",
                body.classList.contains("dark")
            );
        }

        if (accessButton) {
            accessButton.setAttribute(
                "aria-pressed",
                body.classList.contains("accessible")
            );
        }
    }

    updateButtons();

    // Dark mode

    themeButton?.addEventListener("click", () => {
        body.classList.toggle("dark");

        localStorage.setItem(
            "ayuTheme",
            body.classList.contains("dark") ? "dark" : "light"
        );

        updateButtons();
    });

    // Large text mode

    accessButton?.addEventListener("click", () => {
        body.classList.toggle("accessible");

        localStorage.setItem(
            "ayuAccessible",
            body.classList.contains("accessible")
        );

        updateButtons();

        notify(
            body.classList.contains("accessible")
                ? "Large text mode enabled"
                : "Standard text mode enabled"
        );
    });

    // Responsive sidebar

    menuButton?.addEventListener("click", () => {

        if (window.innerWidth <= 850) {
            body.classList.toggle("mobile-menu");
        } else {
            body.classList.toggle("sidebar-hidden");
        }
    });

    document.addEventListener("keydown", event => {
        if (event.key === "Escape") {
            body.classList.remove("mobile-menu");
        }
    });

    document.getElementById("mainContent")
        ?.addEventListener("click", () => {
            body.classList.remove("mobile-menu");
        });

    // Current date

    const dateElement = document.getElementById("currentDate");

    if (dateElement) {
        dateElement.textContent =
            new Date().toLocaleDateString(({en:"en-IN",hi:"hi-IN",kn:"kn-IN"})[document.documentElement.lang] || "en-IN", {
                weekday: "long",
                day: "numeric",
                month: "long",
                year: "numeric"
            });
    }

    // Highlight current page

    const links = document.querySelectorAll(".nav-link");

    links.forEach(link => {

        const path = new URL(link.href).pathname;

        if (
            path === location.pathname ||
            (
                path === "/dashboard" &&
                location.pathname.endsWith("/dashboard")
            )
        ) {
            link.classList.add("active");
            link.setAttribute("aria-current", "page");
        }
    });

    // Local backend connectivity

    async function checkServer() {

        const status = document.getElementById("systemStatus");

        if (!status) return;

        try {
            const response = await fetch("/api/health", {
                cache: "no-store"
            });

            if (!response.ok) throw new Error("Server unavailable");

            status.textContent = "● Local server online";
            status.className = "system-status online";

        } catch (error) {

            status.textContent = "● Server disconnected";
            status.className = "system-status offline";
        }
    }

    checkServer();
    setInterval(checkServer, 30000);

    // Read page aloud

    document.getElementById("readButton")
        ?.addEventListener("click", () => {

            if (!("speechSynthesis" in window)) {
                notify("Read aloud is unavailable in this browser.");
                return;
            }

            if (speechSynthesis.speaking) {
                speechSynthesis.cancel();
                return;
            }

            const content =
                document.getElementById("mainContent")?.innerText;

            if (!content) return;

            const localVoice = speechSynthesis.getVoices()
                .find(voice =>
                    voice.localService &&
                    voice.lang.toLowerCase().startsWith(document.documentElement.lang || "en")
                );

            if (!localVoice) {
                notify("No local speech voice is available for the selected language.");
                return;
            }

            const speech = new SpeechSynthesisUtterance(content);

            speech.voice = localVoice;
            speech.lang = localVoice.lang;
            speech.rate = 0.9;

            speechSynthesis.speak(speech);
        });

    // Voice navigation

    document.getElementById("voiceButton")
        ?.addEventListener("click", async () => {

            const Recognition =
                window.SpeechRecognition ||
                window.webkitSpeechRecognition;

            if (!Recognition) {
                notify("Voice recognition is unavailable.");
                return;
            }

            const recognition = new Recognition();

            // Do not silently use cloud speech recognition.

            if (
                !("processLocally" in recognition) ||
                typeof Recognition.available !== "function"
            ) {
                notify("Offline voice recognition is not supported by this browser.");
                return;
            }

            try {

                const availability = await Recognition.available({
                    langs: [({en:"en-US",hi:"hi-IN",kn:"kn-IN"})[document.documentElement.lang] || "en-US"],
                    processLocally: true
                });

                if (availability !== "available") {
                    notify("A local speech language pack is required.");
                    return;
                }

                recognition.processLocally = true;
                recognition.lang = ({en:"en-US",hi:"hi-IN",kn:"kn-IN"})[document.documentElement.lang] || "en-US";
                recognition.interimResults = false;

                recognition.onstart = () => {
                    notify("Listening for a navigation command...");
                };

                recognition.onresult = event => {

                    const command =
                        event.results[0][0].transcript
                            .toLowerCase()
                            .trim()
                            .replace(/[.!?]$/, "");

                    if (["dark mode","गहरा मोड","ಕತ್ತಲೆ ಮೋಡ್"].includes(command)) {
                        body.classList.add("dark");
                        localStorage.setItem("ayuTheme", "dark");
                        updateButtons();
                        return;
                    }

                    if (["light mode","हल्का मोड","ಬೆಳಕು ಮೋಡ್"].includes(command)) {
                        body.classList.remove("dark");
                        localStorage.setItem("ayuTheme", "light");
                        updateButtons();
                        return;
                    }

                    if (["large text","बड़ा पाठ","ದೊಡ್ಡ ಅಕ್ಷರಗಳು"].includes(command)) {
                        body.classList.add("accessible");
                        localStorage.setItem("ayuAccessible", "true");
                        updateButtons();
                        return;
                    }

                    const target = command
                        .replace(/^(open|go to|show)\s+/, "").replace(/^(खोलें|ತೆರೆಯಿರಿ)\s+/, "").replace(/\s+(खोलें|ತೆರೆಯಿರಿ)$/, "");

                    const matched = [...links].find(link => {

                        const label = link.innerText
                            .replace(/^[^\p{L}\p{N}]+/u, "")
                            .trim()
                            .toLowerCase();

                        return label === target;
                    });

                    if (matched) {
                        window.location.href = matched.href;
                    } else {
                        notify("Navigation command not recognized.");
                    }
                };

                recognition.onerror = () => {
                    notify("Voice recognition could not complete.");
                };

                recognition.start();

            } catch (error) {
                notify("Offline voice recognition is unavailable.");
            }
        });
});
// Persistent display preferences
document.addEventListener("DOMContentLoaded", () => {
    async function saveDisplayPreferences() {
        const body = document.body;
        const csrf = document.querySelector(
            'meta[name="csrf-token"]'
        );

        if (!csrf) return;

        try {
            const response = await fetch(
                "/preferences/display",
                {
                    method: "POST",
                    credentials: "same-origin",
                    headers: {
                        "Content-Type": "application/json",
                        "X-CSRFToken": csrf.content
                    },
                    body: JSON.stringify({
                        theme: body.classList.contains("dark")
                            ? "dark" : "light",
                        accessibility:
                            body.classList.contains("accessible")
                    })
                }
            );

            if (!response.ok) {
                throw new Error("Preference save failed");
            }
        } catch (error) {
            console.error(error);
            alert("Unable to save display preferences.");
        }
    }

    ["themeButton", "accessibilityButton"].forEach(id => {
        const button = document.getElementById(id);

        if (button) {
            button.addEventListener("click", () => {
                setTimeout(saveDisplayPreferences, 0);
            });
        }
    });
});