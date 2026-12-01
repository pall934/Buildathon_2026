
import requests
from threading import Lock
from flask import current_app


generation_lock = Lock()


def check_ollama():

    try:

        url = current_app.config["OLLAMA_URL"]

        response = requests.get(
            f"{url}/api/tags",
            timeout=10
        )

        response.raise_for_status()

        models = [
            item["name"]
            for item in response.json().get("models", [])
        ]

        model = current_app.config["OLLAMA_MODEL"]

        return {
            "online": True,
            "model_available": model in models,
            "model": model
        }

    except requests.RequestException:

        return {
            "online": False,
            "model_available": False,
            "model": current_app.config["OLLAMA_MODEL"]
        }


def generate_response(system_prompt, user_prompt):

    url = current_app.config["OLLAMA_URL"]

    payload = {
        "model": current_app.config["OLLAMA_MODEL"],
        "messages": [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ],
        "stream": False,
        "think": False,
        "keep_alive": "2m",
        "options": {
            "temperature": 0.2,
            "num_ctx": 2048,
            "num_predict": 350
        }
    }

    if not generation_lock.acquire(timeout=60):
        raise RuntimeError(
        "AI is busy processing another request. "
        "Please wait and try again."
    )
    try:

        response = requests.post(
            f"{url}/api/chat",
            json=payload,
            timeout=180
        )

        response.raise_for_status()

        answer = response.json().get(
            "message", {}
        ).get("content", "").strip()

        if not answer:
            raise RuntimeError(
                "The AI returned an empty response."
            )

        return answer

    finally:

        generation_lock.release()
