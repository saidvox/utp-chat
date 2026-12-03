"""Borradores de atención, con uso opcional de OpenAI Responses."""
from urllib.request import urlopen

import ai

TEMPLATES = {
    "Acceso y aula virtual": (
        "Gracias por reportar el inconveniente con el acceso. Revisa si puedes entrar desde otra ventana del navegador. Si el error continúa, indica el mensaje que aparece sin compartir tu contraseña.",
        "Confirmar el error de acceso para orientar la revisión de Soporte TI.",
    ),
    "Matrícula": (
        "Gracias por escribirnos. Indica el curso y la sección para que el área pueda revisar tu consulta de matrícula.",
        "Confirmar el curso y la sección solicitados.",
    ),
    "Pagos": (
        "Recibimos tu consulta. Indica el concepto de pago y la fecha aproximada. Evita enviar números de tarjeta u otros datos bancarios.",
        "Identificar el concepto de pago que debe revisar Tesorería.",
    ),
    "Consulta general": (
        "Gracias por escribirnos. Cuéntanos qué trámite o servicio deseas consultar para poder orientarte.",
        "Pedir una aclaración sobre el asunto.",
    ),
}

PROMPT = (
    "Elige un borrador de atención estudiantil y un siguiente paso para el asesor. "
    "Usa literalmente una de las opciones verificadas por campo. Para prioridad alta, prefiere el mensaje "
    "más directo. No inventes confirmaciones ni afirmes que el problema está resuelto."
)
SHORT_DRAFTS = {
    "Acceso y aula virtual": "Indica en qué paso aparece el error de acceso. Evita compartir tu contraseña.",
    "Matrícula": "Comparte el nombre del curso y de la sección para orientar la revisión de matrícula.",
    "Pagos": "Indica el concepto y la fecha aproximada del pago. Evita compartir datos bancarios.",
    "Consulta general": "Indica el trámite o servicio que necesitas consultar para orientarte.",
}


def generate(item, request=urlopen):
    draft, step = TEMPLATES[item["category"]]
    alternatives = {"borrador": (draft, SHORT_DRAFTS[item["category"]]), "siguiente_paso": (step,)}
    context = {"categoria": item["category"], "area": item["area"],
               "prioridad": item["priority"], "orientacion": step, "opciones": alternatives}
    result = ai.generate(PROMPT, context, {"borrador": 520, "siguiente_paso": 220},
                         "respuesta_estudiantil", request, choices=alternatives)
    if result:
        name = "OpenAI" if result.provider == "openai" else "IA local (Qwen)"
        return {"origen": name, "detalle": result.model, "provider": result.provider, **result.values}
    return {"origen": "Guía local", "detalle": "Plantilla revisable", "provider": "guia",
            "borrador": draft, "siguiente_paso": step}
