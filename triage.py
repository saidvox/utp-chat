"""Reglas de clasificación transparentes para el ejercicio de atención."""
import re
from unicodedata import normalize, combining

ROUTES = {
    "Acceso y aula virtual": ("Soporte TI", (
        "aula virtual", "iniciar sesion", "contrasena", "clave", "cuenta", "acceso",
        "plataforma", "canvas", "correo institucional", "usuario",
    )),
    "Matrícula": ("Gestión académica", (
        "matricula", "horario", "cupo", "seccion", "inscripcion", "turno",
    )),
    "Pagos": ("Tesorería", (
        "pago", "cuota", "boleta", "factura", "deuda", "pensiones", "cobro",
    )),
    "Consulta general": ("Atención estudiantil", ()),
}

BLOCKERS = ("no puedo", "bloqueado", "bloqueada", "no me deja", "no aparece", "no figura")
DEADLINES = ("hoy", "ahora", "vence", "urgente", "evaluacion", "examen", "cierra")


def plain(value):
    return "".join(c for c in normalize("NFD", value.lower()) if not combining(c))


def includes(text, term):
    return bool(re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text))


def classify(message):
    cleaned = plain(message)
    scores = {
        category: sum(2 if " " in term else 1 for term in keywords if includes(cleaned, term))
        for category, (_, keywords) in ROUTES.items()
    }
    best = max(scores.values())
    matches = [category for category, score in scores.items() if best and score == best]
    category = matches[0] if len(matches) == 1 else "Consulta general"
    urgent = any(includes(cleaned, s) for s in BLOCKERS) and any(
        includes(cleaned, s) for s in DEADLINES
    )
    return category, ROUTES[category][0], "Alta" if urgent else "Normal"
