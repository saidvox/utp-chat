"""Verifica el flujo integrado contra un servidor ya iniciado."""
import argparse
import json
from urllib.request import Request, urlopen


def call(url, payload=None):
    request = Request(url)
    if payload is not None:
        request = Request(url, method="POST", data=json.dumps(payload).encode(),
                          headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=5) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    args = parser.parse_args()
    base = args.url.rstrip("/")
    assert call(base + "/health")["status"] == "ok"
    before = len(call(base + "/api/cases")["cases"])
    first = call(base + "/api/chat", {"message": "¿Dónde veo mi horario?"})
    assert first["topic"] == "horario" and first["links"]
    follow = call(base + "/api/chat", {"message": "¿Y si no aparece?", "topic": first["topic"]})
    assert follow["topic"] == "horario"
    assert len(call(base + "/api/cases")["cases"]) == before
    ticket = call(base + "/api/cases", {
        "message": "No puedo entrar al aula virtual y hoy tengo una evaluación."
    })
    uri = f'{base}/api/cases/{ticket["id"]}'
    assert (ticket["area"], ticket["priority"]) == ("Soporte TI", "Alta")
    assert call(uri + "/take", {})["state"] == "En atención"
    assert call(uri + "/draft", {})["origen"] == "Guía local"
    result = call(uri + "/resolve", {"response": "Intentemos revisar el mensaje de acceso juntos."})
    assert result["state"] == "Resuelto"
    assert any(message["role"] == "advisor" for message in call(uri)["messages"])
    print(f'Flujo de integración OK. Caso CC-{ticket["id"]:04d} resuelto.')


if __name__ == "__main__":
    main()
