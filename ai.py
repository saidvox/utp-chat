"""Inferencia estructurada para OpenAI Responses y el modelo local."""
from dataclasses import dataclass
import json
import os
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from guard import usable_answer

OPENAI_URL = "https://api.openai.com/v1/responses"
DEFAULT_LOCAL_MODEL = "qwen2.5-0.5b-instruct"


@dataclass(frozen=True)
class Generation:
    provider: str
    model: str
    values: dict[str, str]


def configure_dotenv(path):
    """Carga solo las opciones del servidor de un .env local."""
    if not path.is_file():
        return
    allowed = {"OPENAI_API_KEY", "OPENAI_MODEL", "UTP_LOCAL_AI_URL", "UTP_LOCAL_AI_MODEL"}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        name, separator, value = line.strip().partition("=")
        name, value = name.strip(), value.strip()
        if separator and name in allowed and value:
            os.environ.setdefault(name, value)


def local_url():
    value = os.getenv("UTP_LOCAL_AI_URL", "").strip().rstrip("/")
    address = urlsplit(value)
    if (
        address.scheme != "http"
        or address.hostname not in {"127.0.0.1", "localhost", "::1"}
        or address.username or address.password or address.query or address.fragment
        or address.path
    ):
        return ""
    return value + "/v1/chat/completions"


def fetch(request, url, body, timeout, api_key=""):
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = Request(url, method="POST", headers=headers, data=json.dumps(body).encode())
    with request(req, timeout=timeout) as response:
        return json.load(response)


def text_from_openai(result):
    if result["status"] != "completed":
        return ""
    return "".join(
        part["text"] for block in result["output"] if block["type"] == "message"
        for part in block["content"] if part["type"] == "output_text"
    )


def generate(prompt, context, fields, schema_name, request=urlopen, choices=None):
    """Pide JSON usando exclusivamente referencias y metadatos permitidos."""
    choices = choices or {}
    schema = {
        "type": "object",
        "properties": {
            field: ({"type": "string", "enum": list(choices[field])}
                    if field in choices else {"type": "string"})
            for field in fields
        },
        "required": list(fields),
        "additionalProperties": False,
    }
    context_json = json.dumps(context, ensure_ascii=False)
    key = os.getenv("OPENAI_API_KEY", "").strip() if os.getenv("UTP_AI_MODE") != "local" else ""
    providers = []
    if key:
        model = os.getenv("OPENAI_MODEL", "").strip() or "gpt-4.1-mini"
        payload = {
            "model": model, "instructions": prompt, "input": context_json, "store": False,
            "max_output_tokens": 320, "text": {"format": {
                "type": "json_schema", "name": schema_name, "strict": True, "schema": schema,
            }},
        }
        providers.append(("openai", model, OPENAI_URL, payload, 10, key))
    address = local_url()
    if address:
        model = os.getenv("UTP_LOCAL_AI_MODEL", "").strip() or DEFAULT_LOCAL_MODEL
        payload = {
            "model": model, "temperature": 0, "max_tokens": 260,
            "messages": [
                {"role": "system", "content": prompt},
                {"role": "user", "content": context_json},
            ],
            "response_format": {"type": "json_object", "schema": schema},
        }
        providers.append(("modelo_local", model, address, payload, 30, ""))
    for provider, model, url, payload, timeout, token in providers:
        try:
            result = fetch(request, url, payload, timeout, token)
            if provider == "openai":
                text = text_from_openai(result)
            else:
                choice = result["choices"][0]
                text = choice["message"]["content"] if choice["finish_reason"] == "stop" else ""
            values = json.loads(text)
            if not isinstance(values, dict) or values.keys() != fields.keys():
                continue
            if not all(values[name] in choices[name] if name in choices
                       else usable_answer(values[name], limit) for name, limit in fields.items()):
                continue
            return Generation(provider, model, {field: value.strip() for field, value in values.items()})
        except HTTPError as error:
            error.close()
        except (OSError, ValueError, TypeError, KeyError, IndexError):
            continue
    return None
