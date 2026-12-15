from ..config import settings


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models"


def request(client, model, operation, payload):
    response = client.post(
        f"{GEMINI_URL}/{model}:{operation}",
        headers={"x-goog-api-key": settings.gemini_api_key.get_secret_value().strip()},
        json=payload,
    )
    response.raise_for_status()
    return response.json()


def generate_json(client, instruction, user_text, schema) -> str:
    result = request(client, settings.gemini_generation_model, "generateContent", {
        "systemInstruction": {"parts": [{"text": instruction}]},
        "contents": [{"parts": [{"text": user_text}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseJsonSchema": schema,
        },
    })
    parts = result["candidates"][0]["content"]["parts"]
    return "".join(part.get("text", "") for part in parts if not part.get("thought"))
