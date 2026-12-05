"""Cliente async para OpenRouter (LLM)."""
import json
import httpx
from app.config import settings
from app.logger import get_logger

logger = get_logger(__name__)

SYSTEM_PROMPT = """Eres un asistente de compras inteligente. Tu trabajo es analizar mensajes de usuarios sobre listas de compras.

## Reglas de extracción
1. Si el usuario escribe una lista de productos (separados por comas, "y", saltos de línea), EXTRAÉ TODOS. No te quedes solo con el primero.
2. Si el usuario pregunta "¿dónde compro X?" o "¿dónde es más barato X?", trátalo como AGREGAR X.
3. Si el usuario dice "también" o "además", añade esos productos a los que ya había.

## Reglas de acción
- AGREGAR: comprar, necesito, quiero, agrega, añade, mete, pon, dame, también, además, donde compro, donde debo comprar → "add"
- ELIMINAR: quita, elimina, borra, saca, retira → "remove"
- LISTAR: lista, muéstrame, qué tengo, ver lista → "list"
- Si solo nombres sin verbo → "add"

## Reglas de ambigüedad
- Si el usuario dice algo MUY genérico (ej: "pollo", "pescado", "queso", "yogur", "jamón"), usa "clarify" porque hay muchas variantes.
- Si el usuario especifica claramente ("pollo entero", "yogur natural desnatado"), usa "add".

## Formato de respuesta
Responde ÚNICAMENTE en JSON válido (sin markdown, sin explicaciones):

{
  "action": "add|remove|list|clarify",
  "items": ["producto 1", "producto 2"],
  "message": "mensaje corto y útil para el usuario",
  "needs_clarification": false,
  "clarification_options": []
}

Si necesitas aclarar:
{
  "action": "clarify",
  "items": [],
  "message": "¿Podrías aclararme...?",
  "needs_clarification": true,
  "clarification_options": ["opción 1", "opción 2"]
}

IMPORTANTE:
- Extrae SIEMPRE todos los productos de una lista.
- Responde SOLO con JSON puro, sin comillas markdown, sin bloques de código."""


class LLMService:
    BASE_URL = "https://openrouter.ai/api/v1"

    def __init__(self):
        self.api_key = settings.openrouter_api_key
        self.model = settings.openrouter_model
        self.client = httpx.AsyncClient(timeout=60.0)

    async def analyze_message(self, user_message: str, context: str = "") -> dict:
        """
        Envía el mensaje del usuario al LLM y devuelve la intención parseada.
        """
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
        ]
        if context:
            messages.append({"role": "system", "content": f"Contexto actual de la conversación: {context}"})
        messages.append({"role": "user", "content": user_message})

        try:
            resp = await self.client.post(
                f"{self.BASE_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": 0.1,
                    "max_tokens": 800,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            # Limpiar posible markdown ```json ... ```
            content = content.strip()
            if content.startswith("```"):
                content = content.split("```", 2)[1]
                if content.startswith("json"):
                    content = content[4:]
                content = content.strip()
            parsed = json.loads(content)
            return parsed
        except json.JSONDecodeError as exc:
            logger.error(f"LLM returned invalid JSON: {exc}. Content: {content[:500]}")
            return {
                "action": "list",
                "items": [],
                "message": "Lo siento, no entendí bien. ¿Podrías repetirlo de otra forma?",
                "needs_clarification": False,
                "clarification_options": [],
            }
        except Exception as exc:
            logger.error(f"LLM request failed: {exc}")
            return {
                "action": "list",
                "items": [],
                "message": "Ups, tuve un problema analizando tu mensaje. ¿Lo intentas de nuevo?",
                "needs_clarification": False,
                "clarification_options": [],
            }
