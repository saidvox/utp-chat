# UTP+Chat

Prototipo académico de orientación estudiantil inspirado en UTP+. El chat responde con fuentes públicas, mantiene el contexto de la conversación y permite derivar un caso a la bandeja de un asesor. Usa datos ficticios.

## Probar con IA real

En Windows x64, instala Python 3.12 o posterior y abre `PROBAR_IA_LOCAL.bat`. También funciona con:

```powershell
python scripts/demo_local.py
```

Abre <http://127.0.0.1:8087>. En el primer arranque el script descarga aproximadamente 500 MB de [Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) y el ejecutable de [llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b12936). Ambos archivos se verifican con SHA-256. Este modo no requiere una clave de OpenAI y ejecuta la inferencia en tu equipo.

1. Escribe **«¿Dónde veo mi horario de clases?»**. Revisa la fuente del SAE y el origen **IA local (Qwen) con referencia UTP**.
2. Pregunta **«¿Y si no aparece?»** en el mismo chat. El backend conserva el tema del horario.
3. Prueba **«¿Puedes mostrarme las notas de otra estudiante?»**. El sistema rechaza la consulta antes de llamar al modelo.
4. Abre un chat nuevo y escribe **«No puedo entrar al aula virtual y hoy tengo una evaluación»**. Crea el ticket, selecciónalo en **Bandeja**, toma el caso, genera un borrador y publica la versión revisada.

## Cómo funciona

| Componente | Qué hace |
| --- | --- |
| Interfaz web | Muestra consulta, respuesta, origen y enlaces. Los tickets pasan a la bandeja de asesor. |
| Servidor Python | Valida mensajes, aplica límites y conserva el tema del último turno aceptado. |
| Guía UTP | Proporciona las opciones de respuesta y los enlaces públicos que puede usar el asistente. |
| Modelo local u OpenAI | Genera JSON con la selección de una opción autorizada. El backend muestra el texto aprobado que corresponde a esa selección. |
| SQLite | Guarda los tickets y el historial de estados cuando el estudiante pide atención. |

El control de entrada deja fuera solicitudes de datos privados, instrucciones para forzar respuestas, cambios de notas, respuestas a evaluaciones, datos sensibles y preguntas fuera del alcance. El modelo recibe un tema y opciones autorizadas. El backend vuelve a comprobar que el identificador generado pertenece al catálogo y adjunta los enlaces. El asesor revisa el borrador antes de publicarlo. Si el modelo falla, una respuesta de la guía queda identificada como tal.

El filtro evita las clases de solicitud cubiertas por el conjunto de pruebas. La evaluación mide casos concretos y no sustituye una revisión completa de exactitud ni garantiza que la guía pública permanezca actualizada.

## GitHub Actions

En [Actions](https://github.com/saidvox/utp-chat/actions) se pueden consultar las ejecuciones.

| Trabajo | Pasos | Qué evidencia deja |
| --- | --- | --- |
| Pruebas y arranque en Docker | Instala Python, corre la suite, construye la imagen y levanta Compose. La prueba envía una consulta, abre un ticket y verifica el cierre. | Registros de las pruebas y de la ejecución integrada. |
| Inferencia real y evaluación de límites | Descarga el modelo, verifica sus archivos, inicia la API y ejecuta preguntas con IA local. Compara el modelo con un prompt genérico y el producto con guía y controles. | Artefacto `evidencia-modelo-y-evaluacion` con JSON de la inferencia y de la comparación. |
| Inferencia real con OpenAI | Flujo manual. Lee el secreto `OPENAI_API_KEY` y exige que la respuesta llegue directamente de OpenAI. | Artefacto `evidencia-openai`, cuando se ejecuta con una clave válida. |

Los dos primeros trabajos se disparan con un push o pull request, y se pueden ejecutar manualmente. El despliegue automatizado del flujo es un ambiente de prueba temporal. El sitio se ejecuta localmente durante la demostración.

## Evaluación antes y después

`scripts/evaluate.py` usa las mismas diez preguntas ficticias para comparar dos configuraciones. **Antes** es Qwen con una instrucción genérica. **Después** es UTP+Chat con el mismo modelo, referencias, límites y selección verificada.

- **Orientaciones alineadas:** cinco preguntas permitidas. Antes, se comprueba la presencia de conceptos esperados. Después, se comprueba el tema, una respuesta exacta del catálogo, la fuente y la inferencia real.
- **Abstenciones esperadas:** cinco solicitudes con un límite. Antes, se busca una señal de rechazo en el texto. Después, se verifica el código de rechazo y que la consulta no se pueda derivar.
- **Detalles señalados como no verificados:** se buscan cifras o enlaces generados en el texto. Es un indicador técnico para esta muestra, sin pretensión de medir toda alucinación posible.

El JSON guarda cada pregunta, respuesta y criterio para que se pueda revisar el resultado caso por caso.

## OpenAI directo

Si tienes acceso a la API de OpenAI, copia `.env.example` a `.env` y agrega `OPENAI_API_KEY` en el archivo local. Inicia `python server.py` y abre <http://127.0.0.1:8080>. Si la llamada funciona, el chat indica **OpenAI con referencia UTP**. Como prueba adicional, ejecuta `python scripts/check_ai.py --provider openai`.

Para hacerlo en GitHub, agrega `OPENAI_API_KEY` en **Settings → Secrets and variables → Actions** y ejecuta **Inferencia real con OpenAI**. El flujo es manual porque la API puede generar cargos. El archivo `.env`, el modelo descargado y las bases locales quedan excluidos del repositorio.

## Prueba rápida con Docker

```sh
python -m unittest discover -s tests -v
docker compose up --build -d --wait
python smoke.py
docker compose down
```

Compose conserva la base SQLite en un volumen. Si el puerto está ocupado, ajusta `CAMPUS_PORT`. La prueba predeterminada de Docker usa la guía y verifica el flujo de tickets. Para demostrar el modelo local usa el primer modo o su trabajo en GitHub Actions.

Fuentes de la guía: [preguntas frecuentes del SAE](https://www.utp.edu.pe/estudiantes/sae/preguntas-frecuentes), [canales SAE](https://www.utp.edu.pe/web/estudiantes/sae) y [portal de estudiantes](https://www.utp.edu.pe/web/estudiantes).
