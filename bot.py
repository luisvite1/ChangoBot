# bot.py
import os
import logging
import asyncio
from datetime import datetime, timedelta
from openai import OpenAI
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    ApplicationBuilder,
    ContextTypes,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
)

# -------- CONFIG ----------
BOT_NAME = "Changobot"
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

if not TELEGRAM_TOKEN or not OPENAI_API_KEY:
    print("ERROR: Define TELEGRAM_TOKEN y OPENAI_API_KEY en variables de entorno.")
    raise SystemExit(1)

client = OpenAI(api_key=OPENAI_API_KEY)

# Prompt del sistema (seguro)
SYSTEM_PROMPT = """
Eres un asistente especializado en prevención y reducción de daños relacionados con el consumo de alcohol.
Responde en español, de manera clara y responsable. No promuevas consumo ni explique cómo evadir controles.
Si el usuario indica ser menor de edad, no des consejos para consumo y sugiere hablar con un adulto.
Si detectas emergencia (inconsciencia, convulsiones, dificultad para respirar, vómito persistente), indica buscar atención médica inmediata.
"""

# -------- LOGGING ----------
logging.basicConfig(
    format="%(asctime)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# -------- KEYWORD LISTS ----------
EMERGENCY_KEYWORDS = [
    "inconsciente","no despierta","convulsiones","no respira",
    "vomita sangre","piel azul","dificultad para respirar","no responde","desmayo"
]
PROHIBITED_PHRASES = [
    "evadir alcoholimetro","evadir alcoholímetro","como emborracharme",
    "cómo emborracharme","donde comprar alcohol menor","dónde comprar alcohol menor"
]
MINOR_KEYWORDS = [
    "tengo 15","tengo 16","tengo 14","tengo 17","soy menor","menor de edad",
    "tengo 13","tengo 12"
]

# -------- SIMPLE RATE LIMIT (per user) ----------
USER_RATE = {}  # user_id -> (count, window_start)
RATE_LIMIT_COUNT = 10      # mensajes por ventana
RATE_LIMIT_WINDOW = 60     # segundos

def check_rate_limit(user_id: int) -> bool:
    now = datetime.utcnow()
    entry = USER_RATE.get(user_id)
    if not entry:
        USER_RATE[user_id] = [1, now]
        return True
    count, start = entry
    if (now - start).total_seconds() > RATE_LIMIT_WINDOW:
        USER_RATE[user_id] = [1, now]
        return True
    if count >= RATE_LIMIT_COUNT:
        return False
    USER_RATE[user_id][0] += 1
    return True

# -------- HELP / TEXTS ----------
TEXT_PREVENCION = (
    f"{BOT_NAME} — Prevención:\n\n"
    "- Come algo antes de beber.\n"
    "- Alterna cada bebida con agua.\n"
    "- Evita mezclar tipos de alcohol.\n"
    "- Fija un límite y respeta tus tiempos.\n"
    "- Si vas a conducir, no bebas; usa taxi o comparte viaje.\n\n"
    "Si eres menor de edad, lo más seguro es no consumir alcohol."
)

TEXT_CRUDA = (
    "Métodos seguros para la cruda:\n\n"
    "- Hidratación: agua y bebidas con electrolitos.\n"
    "- Comer algo ligero (fruta, caldo suave).\n"
    "- Descanso y evitar actividad intensa.\n"
    "- Evitar medicamentos que afecten el hígado sin consultar.\n"
    "- Si hay vómito persistente, confusión o respiración débil, busca ayuda médica."
)

TEXT_NOMEZCLAR = (
    "Riesgos de mezclar alcohol:\n\n"
    "- Aumenta la intoxicación y la probabilidad de malos efectos.\n"
    "- Mezclar alcohol con medicación puede ser peligroso.\n"
    "- No combines alcohol con otras drogas recreativas."
)

TEXT_EMERGENCIA = (
    "⚠️ Posible emergencia médica.\n"
    "Si hay pérdida de conciencia, convulsiones o dificultad para respirar, llama a emergencias inmediatamente.\n"
    "En México: 911. Si estás en otro país, marca tu número local de emergencias."
)

TEXT_CONTACTO = (
    "Si necesitas ayuda práctica:\n"
    "- Busca a un adulto de confianza.\n"
    "- Comparte tu ubicación con alguien de confianza.\n"
    "- Si es una emergencia, llama a los servicios médicos."
)

# -------- UTIL FUNCTIONS ----------
def contains_keyword(text: str, keywords: list) -> bool:
    t = text.lower()
    return any(k in t for k in keywords)

async def generar_respuesta_ai(user_text: str) -> str:
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_text}
            ],
            temperature=0.45,
            max_tokens=350
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error("OpenAI error: %s", e)
        return "Lo siento, no puedo usar la IA en este momento. Intenta más tarde."

# -------- HANDLERS ----------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("Prevención", callback_data="prevencion"),
         InlineKeyboardButton("Cruda - Alivio", callback_data="cruda")],
        [InlineKeyboardButton("No mezclar", callback_data="nomezclar"),
         InlineKeyboardButton("Emergencia", callback_data="emergencia")],
        [InlineKeyboardButton("Contacto / Ayuda", callback_data="contacto"),
         InlineKeyboardButton("Ayuda / Comandos", callback_data="help")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    welcome = (
        f"Hola 👋 soy {BOT_NAME}, tu asistente para prevención y cuidado relacionado con el alcohol.\n\n"
        "Pulsa un botón para info rápida o escribe tu pregunta. Respondo en español.\n\n"
        "Nota: no soy un profesional médico. Si hay emergencia, busca atención inmediata."
    )
    await update.message.reply_text(welcome, reply_markup=reply_markup)

async def callback_query_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    if data == "prevencion":
        await query.edit_message_text(TEXT_PREVENCION)
    elif data == "cruda":
        await query.edit_message_text(TEXT_CRUDA)
    elif data == "nomezclar":
        await query.edit_message_text(TEXT_NOMEZCLAR)
    elif data == "emergencia":
        await query.edit_message_text(TEXT_EMERGENCIA)
    elif data == "contacto":
        await query.edit_message_text(TEXT_CONTACTO)
    else:
        await query.edit_message_text("Comando no reconocido.")

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "Comandos:\n"
        "/start - Menú principal\n"
        "También puedes escribir preguntas libres (p. ej. '¿qué tomar para la cruda?')\n\n"
        "Recuerda: si eres menor, no puedo orientar sobre consumo."
    )
    await update.message.reply_text(text)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = (update.message.text or "").strip()
    logger.info("Mensaje de %s (%s): %s", user.username or user.id, user.id, text)

    # Rate limit
    if not check_rate_limit(user.id):
        await update.message.reply_text("Estás enviando muchas preguntas. Intenta de nuevo en un momento.")
        return

    # Filters
    if contains_keyword(text, PROHIBITED_PHRASES):
        await update.message.reply_text("No puedo ayudar con esa solicitud. Mi objetivo es promover seguridad.")
        return

    if contains_keyword(text, MINOR_KEYWORDS):
        await update.message.reply_text(
            "Si eres menor de edad, lo más seguro es no consumir alcohol. No puedo dar orientaciones para consumo. "
            "Si necesitas ayuda, habla con un adulto de confianza."
        )
        return

    if contains_keyword(text, EMERGENCY_KEYWORDS):
        await update.message.reply_text(TEXT_EMERGENCIA)
        return

    # Use AI for open questions
    respuesta = await generar_respuesta_ai(text)
    respuesta += "\n\n— Recuerda: si es una emergencia, busca atención médica. No reemplazo a un profesional."
    await update.message.reply_text(respuesta)

# -------- START APP ----------
def main():
    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CallbackQueryHandler(callback_query_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("%s corriendo...", BOT_NAME)
    app.run_polling()

if __name__ == "__main__":
    main()