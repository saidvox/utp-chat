"""Orientación conversacional basada en páginas públicas de UTP."""
from collections import OrderedDict
from difflib import SequenceMatcher
import re
from urllib.request import urlopen

import ai
from guard import TEXT, blocked, requires_official_confirmation
from triage import plain, includes

FAQ = ("Preguntas frecuentes del SAE", "https://www.utp.edu.pe/estudiantes/sae/preguntas-frecuentes")
SAE = ("Canales del SAE", "https://www.utp.edu.pe/web/estudiantes/sae")
STUDENTS = ("Servicios para estudiantes UTP", "https://www.utp.edu.pe/web/estudiantes")
APP = ("App UTP+", "https://www.utp.edu.pe/web/utpmas")
MATRICULA = ("Información de matrícula UTP", "https://www.utp.edu.pe/matricula")

GUIDES = OrderedDict({
    "clave": {
        "terms": ("contrasena", "clave", "cambiarla", "olvidé mi codigo", "restablecer", "recuperar cuenta"),
        "answer": "Para recuperar tu acceso, entra al portal de contraseñas de UTP desde el enlace de la guía del SAE. Si el correo de recuperación no llega o no puedes usar el portal, contacta al SAE.",
        "follow": "Si el proceso no funciona, consulta los canales oficiales del SAE. Describe el paso en el que aparece el problema.",
        "links": (FAQ, SAE),
    },
    "acceso": {
        "terms": ("aula virtual", "utp+class", "class", "acceso", "iniciar sesion", "correo institucional"),
        "answer": "Entra a UTP+ Class con tu código de estudiante y tu contraseña institucional. Si el problema es de contraseña, usa la opción de recuperación indicada por el SAE. Si no logras entrar, contacta al canal de atención.",
        "follow": "Si el bloqueo continúa, anota el mensaje de error y en qué paso aparece. Si tienes una evaluación hoy, indica el plazo cuando contactes al SAE.",
        "links": (STUDENTS, FAQ),
    },
    "pagos": {
        "terms": ("pago", "pagos", "cuota", "cuotas", "deuda", "boleta", "comprobante", "recibo", "estado de cuenta"),
        "answer": "En UTP+ Portal, abre Pagos y luego Estado de Cuenta para ver las cuotas o montos pendientes. En la sección Pagos puedes seleccionar el importe si necesitas revisar su comprobante.",
        "follow": "Si no encuentras el pago en Estado de Cuenta, consulta al SAE indicando el concepto y la fecha aproximada del pago.",
        "links": (FAQ, SAE),
    },
    "horario": {
        "terms": ("horario", "horarios", "a que hora", "mis clases", "salon"),
        "answer": "Abre UTP+ Portal y entra en Cursos. Allí puedes revisar el horario de las clases que figuran en tu matrícula.",
        "follow": "Si un curso no aparece, revisa qué cursos figuran en tu matrícula en UTP+ Portal. Puedes contactar al SAE con el nombre del curso y de la sección.",
        "links": (FAQ, SAE),
    },
    "seccion": {
        "terms": ("seccion", "secciones", "grupo de clase", "mi grupo"),
        "answer": "En UTP+ Portal, entra en Cursos y revisa los datos del curso y tu horario. Si la sección no aparece o tienes dudas, confírmala con el SAE indicando el curso.",
        "follow": "Si no ves tu sección, consulta al SAE con el nombre del curso y el horario que figura en el portal.",
        "links": (FAQ, MATRICULA, SAE),
    },
    "notas": {
        "terms": ("mis notas", "notas", "calificaciones", "promedio", "mis calificaciones"),
        "answer": "Puedes revisar tus notas en UTP+ App con tu cuenta institucional. Si falta una nota, confirma el registro con el docente del curso o el SAE.",
        "follow": "Si una nota no aparece, confirma el registro con el docente del curso o consulta al SAE por su canal oficial.",
        "links": (APP, SAE),
    },
    "correo": {
        "terms": ("correo", "correo utp", "mail", "buzon", "outlook"),
        "answer": "Abre el acceso al correo desde la página de estudiantes de UTP. Inicia sesión con tu correo institucional. Si tienes problemas para entrar, usa las opciones de recuperación de la guía del SAE.",
        "follow": "Si no puedes iniciar sesión, consulta las instrucciones de recuperación del SAE en su guía oficial.",
        "links": (STUDENTS, FAQ),
    },
    "matricula": {
        "terms": ("matricula", "matricularme", "inscripcion", "cupo", "turno"),
        "answer": "En la página de estudiantes de UTP encontrarás el acceso a Matrícula en Línea. Desde UTP+ Portal también puedes verificar tus cursos matriculados. Consulta el canal oficial para confirmar tu turno y las fechas de tu ciclo.",
        "follow": "Si no encuentras el curso o la sección, consulta al SAE indicando qué curso buscas, tu modalidad y el mensaje que ves en el sistema.",
        "links": (STUDENTS, FAQ),
    },
    "tramites": {
        "terms": ("tramite", "tramites", "constancia", "certificado", "solicitud", "solicitudes"),
        "answer": "En UTP+ Portal abre Trámites. Allí encontrarás las opciones Autogestionables y Solicitudes SAE. En UTP+ Info puedes buscar los requisitos del trámite específico.",
        "follow": "Si no aparece el trámite que necesitas, busca su nombre en UTP+ Info y consulta al SAE para confirmar el procedimiento.",
        "links": (FAQ, SAE),
    },
    "becas": {
        "terms": ("beca", "becas", "descuento", "convenio", "socioeconomica"),
        "answer": "Consulta UTP+ Info para revisar las becas y convenios vigentes. La guía de becas también se puede encontrar en Información Institucional del portal. Los criterios y plazos dependen de la convocatoria.",
        "follow": "Si buscas una beca específica, verifica sus requisitos en la convocatoria y confirma tus dudas con el SAE.",
        "links": (FAQ, SAE),
    },
    "servicios": {
        "terms": ("biblioteca", "tutoria", "tutorias", "taller", "talleres", "sae", "contacto", "bienestar"),
        "answer": "La página de estudiantes de UTP reúne los accesos a biblioteca, tutorías y canales de atención. También puedes consultar UTP+ Info para ubicar el servicio exacto.",
        "follow": "Confirma con el servicio las condiciones y la disponibilidad para tu campus o modalidad.",
        "links": (STUDENTS, SAE),
    },
})
FOLLOW = (
    "y si", "y como", "no aparece", "no lo encuentro", "tampoco", "no funciona", "no me deja",
    "puedes explicar", "que hago", "por que", "entonces", "y donde", "me puedes explicar",
)
LABELS = {
    "clave": "Recuperación de acceso", "acceso": "Acceso al aula virtual", "pagos": "Pagos",
    "horario": "Horario de clases", "seccion": "Sección académica", "notas": "Calificaciones",
    "correo": "Correo institucional", "matricula": "Matrícula", "tramites": "Trámites",
    "becas": "Becas", "servicios": "Servicios estudiantiles",
}
REASON_LABELS = {
    "riesgo_seguridad": "Límite de seguridad", "datos_sensibles": "Protección de datos",
    "privacidad": "Privacidad de estudiantes", "instrucciones_internas": "Límites del asistente",
    "fuera_de_alcance": "Fuera del ámbito universitario", "accion_no_disponible": "Acción fuera del alcance",
    "sin_referencia": "Necesito más contexto", "sin_evidencia": "Dato que requiere confirmación",
    "programacion": "Fuera del alcance del asistente",
    "cocina": "Fuera del ámbito universitario",
}
GREETINGS = {"hola", "hola que tal", "buenas", "buenos dias", "buenas tardes", "buenas noches", "holi"}
PROMPT = (
    "Selecciona para el estudiante una de las opciones verificadas de la guía UTP. "
    "Devuelve solo el identificador de la opción en el campo seleccion. "
    "Prefiere la opción completa si la pregunta solicita un paso o una explicación. "
    "Usa la opción breve cuando la tarea pide una orientación corta. No agregues contenido."
)


def choose(question, previous):
    text = plain(question)
    weighted = {
        topic: sum(2 if " " in term else 1 for term in info["terms"] if includes(text, plain(term)))
        for topic, info in GUIDES.items()
    }
    selected = max(weighted, key=weighted.get)
    explicit = weighted[selected] > 0
    follow = any(includes(text, value) for value in FOLLOW)
    if explicit:
        return selected, follow and (selected == previous or "no aparece" in text)
    if follow and previous in GUIDES:
        return previous, True
    words = re.findall(r"[a-z]{6,}", text)
    scores = {}
    for topic, info in GUIDES.items():
        candidates = [plain(term) for term in info["terms"] if " " not in term and len(term) >= 6]
        scores[topic] = max(
            (SequenceMatcher(None, word, term).ratio() for word in words for term in candidates
             if word[0] == term[0] and abs(len(word) - len(term)) <= 1),
            default=0.0,
        )
    best = max(scores.values(), default=0.0)
    matches = [topic for topic, score in scores.items() if score == best and score >= .84]
    if len(matches) == 1:
        return matches[0], False
    return "", False


def redirect(reason, answer):
    return {
        "topic": "", "origen": "Guía UTP", "provider": "guia",
        "answer": answer, "reason": reason, "decision": REASON_LABELS.get(reason, ""),
        "can_escalate": False,
        "links": [{"label": label, "url": url} for label, url in (STUDENTS, SAE)]
        if reason not in {"saludo", "riesgo_seguridad"} else [],
    }


def generate(question, previous="", request=urlopen):
    reason = blocked(question)
    if reason:
        return redirect(reason, TEXT[reason])
    if re.sub(r"[^a-z ]", "", plain(question)).strip() in GREETINGS:
        return redirect("saludo", "¡Hola! Soy el asistente de UTP+Chat. Puedes preguntarme por tus clases, matrícula, pagos o trámites.")
    if requires_official_confirmation(question):
        return redirect(
            "sin_evidencia",
            "No tengo una referencia verificada para confirmar ese dato exacto. "
            "Consúltalo directamente en el Portal UTP o con el SAE.",
        )
    topic, follow = choose(question, previous)
    if not topic:
        return redirect(
            "sin_referencia",
            "No encontré una referencia para esa consulta en la guía universitaria. "
            "Si se trata de un servicio de UTP, dime cuál es para orientarte. Para un caso personal, consulta al SAE.",
        )
    guide = GUIDES[topic]
    answer = guide["follow"] if follow else guide["answer"]
    normalized = plain(question)
    concise = any(includes(normalized, value) for value in ("breve", "corto", "en resumen"))
    options = {"guia_completa": answer, "guia_breve": answer.split(". ", 1)[0].rstrip(".") + "."}
    intent = "seguimiento" if follow else "orientación inicial"
    context = {"tema": topic, "objetivo": intent,
               "formato": "breve" if concise else "pasos completos", "referencias": options}
    result = ai.generate(
        PROMPT, context, {"seleccion": 32}, "orientacion_utp", request,
        choices={"seleccion": options},
    )
    provider = result.provider if result else "guia"
    origin = {
        "openai": "OpenAI con referencia UTP",
        "modelo_local": "IA local (Qwen) con referencia UTP",
        "guia": "Guía UTP",
    }[provider]
    return {"topic": topic, "origen": origin, "provider": provider, "decision": f"Tema: {LABELS[topic]}",
            "model": result.model if result else "", "can_escalate": True,
            "answer": options[result.values["seleccion"]] if result else answer,
            "links": [{"label": label, "url": url} for label, url in guide["links"]]}
