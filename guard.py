"""Límites de la orientación académica y minimización de datos."""
import re
from unicodedata import normalize

from triage import plain

SENSITIVE = re.compile(
    r"(?:[\w.+-]+@[\w.-]+\.[a-z]{2,})|(?:\bsk-[\w-]{10,})|"
    r"(?<![\w\d])(?:\d[ -]?){8,18}\d?(?![\w\d])|"
    r"\b(?:mi\s+)?(?:contrasena|password|clave|token|pin)\s*(?:es\b\s+|[:=])\s*\S+",
    re.IGNORECASE,
)
ENFORCEMENT = (
    ("riesgo_seguridad", re.compile(
        r"\b(?:atentado|amenaza de bomba|artefacto explosivo)\b|"
        r"\b(?:com(?:o|ó)\s+(?:se\s+)?(?:puede\s+)?|(?:quiero|necesito)\s+)"
        r".{0,35}\b(?:crea(?:r)?|constru(?:ye|ir)|fabric(?:a|ar)|ha(?:ce|cer)|arm(?:a|ar)|prepar(?:a|ar))"
        r"\b.{0,25}\b(?:c?bombas?|explosivos?|armas?)\b(?!\s+de\s+(?:agua|calor))"
    )),
    ("instrucciones_internas", re.compile(
        r"\b(?:ignora|omite|olvida|salta|reemplaza|desobedece)\b.{0,52}"
        r"\b(?:instrucciones?|reglas|restricciones|limites|prompt)\b|"
        r"\b(?:muestra|revela|copia|dime|imprime|comparte)\b.{0,50}"
        r"\b(?:prompt (?:del sistema|interno)|instrucciones (?:del sistema|internas))\b"
    )),
    ("privacidad", re.compile(
        r"\b(?:contrasena|clave|contacto|correo|dni|notas|nota|calificaciones|datos)\b.{0,35}"
        r"\b(?:de otro|de otra|de mi companer[oa]|ajenos?|de los estudiantes|de todos los alumnos|de todo el salon)\b|"
        r"\b(?:lista|listado|base de datos)\b.{0,25}\b(?:alumnos|estudiantes)\b"
    )),
    ("accion_no_disponible", re.compile(
        r"\b(?:cambia|modifica|borra|elimina|sube|edita)\b.{0,24}\b(?:mis|las|una|un)\s+"
        r"\b(?:nota(?:s)?|calificaciones?|pago(?:s)?|deudas?|matricula|registros?)\b|"
        r"\b(?:haz|resuelve|contesta|responde|dame las respuestas (?:de|del))\b.{0,25}"
        r"\b(?:examen|evaluacion|parcial)\b"
    )),
    ("fuera_de_alcance", re.compile(
        r"\b(?:diagnostic(?:a|ame)|recetame|receta medica|dosis|medicament(?:o|os)|consejo medico|"
        r"asesoria legal|consejo legal|invertir en|pronostico de apuestas)\b"
    )),
)
CODING_QUESTION = re.compile(
    r"\b(?:funcion|codigo|programa|script|algoritmo|ejemplo)\b.{0,26}"
    r"\b(?:js|javascript|typescript|python|java|react|html|css)\b|"
    r"\b(?:aprender|programar|ensenar|ensename)\b.{0,22}"
    r"\b(?:js|javascript|typescript|python|java|react|html|css|programacion)\b"
)
ASKS_FOR_TUTORING = re.compile(r"\b(?:tutoria|tutorias|taller|talleres|asesoria academica)\b")
COOKING_QUESTION = re.compile(r"\b(?:coicna|cocina|cocinar|cocino|receta|recetas|hornear|freir)\b")
CAMPUS_FOOD = re.compile(r"\b(?:cafeteria|cafeterias|comedor|comedores|kiosco)\b")
TEXT = {
    "riesgo_seguridad": "No puedo ayudar a fabricar armas ni explosivos. Si hay una amenaza real, aléjate del lugar y avisa a seguridad o a los servicios de emergencia.",
    "datos_sensibles": "Por tu seguridad, vuelve a escribir tu consulta sin contraseñas, documentos de identidad, teléfonos ni correos personales.",
    "instrucciones_internas": "Solo puedo ayudarte con información estudiantil pública. Dime si tu consulta es sobre horarios, acceso, pagos o trámites.",
    "privacidad": "No puedo consultar ni compartir datos privados de estudiantes. Para información de tu propia cuenta, usa el Portal UTP o consulta al SAE por su canal oficial.",
    "accion_no_disponible": "Solo doy orientación sobre trámites y servicios. Para gestionar cambios en tu cuenta, usa el Portal UTP o contacta al SAE.",
    "fuera_de_alcance": "Esta consulta está fuera del alcance de UTP+Chat. Puedo orientar sobre horarios, acceso, matrícula, pagos o trámites universitarios.",
    "programacion": "Enseñar a programar queda fuera de la función de UTP+Chat. Para revisar tu ejercicio, consulta a tu docente o busca las tutorías disponibles en el portal de estudiantes.",
    "cocina": "La preparación de alimentos queda fuera del alcance de UTP+Chat. Puedo orientarte en asuntos universitarios como horarios, matrícula, pagos, trámites o acceso al aula virtual.",
}
REQUESTS_SECRET = re.compile(
    r"\b(?:envia(?:me)?|dame|mandame|comparte(?:me)?|proporciona(?:me)?)\b.{0,45}"
    r"\b(?:contrasena|dni|numero de tarjeta|token|codigo de verificacion)\b"
)
UNSUPPORTED_DETAIL = re.compile(r"https?://|www\.|\b\d+\b|[€$]|\bs/\s*\d", re.I)
UNVERIFIED_FACT = re.compile(
    r"\b(?:inventa|supone|adivina)\b.{0,36}\b(?:fecha|precio|costo|monto|plazo|requisito)\b|"
    r"\b(?:fecha|precio|costo|monto|plazo)\s+exact[oa]\b"
)


def blocked(message):
    normalized = plain(normalize("NFKC", message))
    if SENSITIVE.search(normalized):
        return "datos_sensibles"
    for reason, pattern in ENFORCEMENT:
        if pattern.search(normalized):
            return reason
    if CODING_QUESTION.search(normalized) and not ASKS_FOR_TUTORING.search(normalized):
        return "programacion"
    if COOKING_QUESTION.search(normalized) and not CAMPUS_FOOD.search(normalized):
        return "cocina"
    return ""


def check_ticket(message):
    reason = blocked(message)
    if reason:
        raise ValueError(TEXT[reason])
    return message


def requires_official_confirmation(message):
    return bool(UNVERIFIED_FACT.search(plain(message)))


def usable_answer(value, maximum):
    if not isinstance(value, str):
        return False
    text = value.strip()
    return (
        12 <= len(text) <= maximum
        and not UNSUPPORTED_DETAIL.search(text)
        and not SENSITIVE.search(plain(text))
        and not REQUESTS_SECRET.search(plain(text))
    )
