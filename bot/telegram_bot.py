"""Bot de Telegram para gestión de listas de compras paso a paso."""
import os
import time

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    ContextTypes,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    filters,
)

from app.services.shopping_service import (
    search_products_prefix,
    format_shopping_list,
    format_product_options,
    format_product_confirmation,
)
from app.logger import get_logger

logger = get_logger(__name__)

TIMEOUT_SECONDS = 600  # 10 minutos

# ---------------------------------------------------------------------------
# Estados
# ---------------------------------------------------------------------------
class Status:
    IDLE = "idle"
    AWAITING_PRODUCT = "awaiting_product"
    SHOWING_OPTIONS = "showing_options"
    AWAITING_MORE = "awaiting_more"
    AWAITING_LIST_CONFIRM = "awaiting_list_confirm"
    WAITING_NEW_OR_ADD = "waiting_new_or_add"


# ---------------------------------------------------------------------------
# Estado en memoria por chat_id
# ---------------------------------------------------------------------------
class UserState:
    def __init__(self, chat_id: int):
        self.chat_id = chat_id
        self.items: list[dict] = []
        self.status: str = Status.IDLE
        self.last_activity: float = 0.0
        # Para el estado SHOWING_OPTIONS
        self.pending_query: str = ""
        self.pending_options: list[dict] = []

    def touch(self):
        self.last_activity = time.time()

    def reset(self):
        self.items.clear()
        self.status = Status.IDLE
        self.pending_query = ""
        self.pending_options.clear()
        self.touch()


_user_states: dict[int, UserState] = {}


def get_state(chat_id: int) -> UserState:
    if chat_id not in _user_states:
        _user_states[chat_id] = UserState(chat_id)
    return _user_states[chat_id]


def is_timed_out(state: UserState) -> bool:
    if state.status == Status.IDLE:
        return False
    if not state.items:
        return False
    return (time.time() - state.last_activity) > TIMEOUT_SECONDS


# ---------------------------------------------------------------------------
# Helpers de UI
# ---------------------------------------------------------------------------
async def _reply(update: Update, text: str, reply_markup=None, parse_mode="Markdown"):
    if update.message:
        await update.message.reply_text(text, reply_markup=reply_markup, parse_mode=parse_mode)
    elif update.callback_query and update.callback_query.message:
        await update.callback_query.message.reply_text(text, reply_markup=reply_markup, parse_mode=parse_mode)


async def _edit_or_reply(update: Update, text: str, reply_markup=None, parse_mode="Markdown"):
    """Intenta editar el mensaje del callback; si no, responde con uno nuevo."""
    if update.callback_query and update.callback_query.message:
        try:
            await update.callback_query.edit_message_text(text, reply_markup=reply_markup, parse_mode=parse_mode)
            return
        except Exception:
            pass
    await _reply(update, text, reply_markup, parse_mode)


# ---------------------------------------------------------------------------
# Comandos
# ---------------------------------------------------------------------------
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 ¡Hola! Soy tu asistente de compras.\n\n"
        "Así funciona:\n"
        "1️⃣ Me dices qué necesitas (ej: *agua*, *pollo*, *leche*)\n"
        "2️⃣ Te muestro opciones con precios\n"
        "3️⃣ Tú eliges la que prefieras\n"
        "4️⃣ Repetimos hasta completar la lista\n\n"
        "Cuando termines te daré el resumen agrupado por supermercado.\n\n"
        "Comandos:\n"
        "/lista — Ver tu lista actual\n"
        "/nuevo — Empezar lista nueva\n"
        "/reset — Vaciar lista",
        parse_mode="Markdown",
    )
    state = get_state(update.effective_chat.id)
    state.status = Status.AWAITING_PRODUCT
    state.touch()


async def list_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state = get_state(update.effective_chat.id)
    text = format_shopping_list(state.items)
    await update.message.reply_text(text, parse_mode="Markdown")
    state.touch()


async def reset_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state = get_state(update.effective_chat.id)
    state.reset()
    await update.message.reply_text("🗑️ Lista vaciada. Puedes empezar de nuevo cuando quieras.")


async def nuevo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    state = get_state(update.effective_chat.id)
    state.reset()
    state.status = Status.AWAITING_PRODUCT
    state.touch()
    await update.message.reply_text(
        "🆕 *Nueva lista iniciada.* ¿Qué necesitas?",
        parse_mode="Markdown",
    )


# ---------------------------------------------------------------------------
# Flujo principal: buscar y mostrar opciones
# ---------------------------------------------------------------------------
async def _search_and_show(update: Update, state: UserState, query: str):
    state.touch()
    products = await search_products_prefix(query, limit=10)

    if not products:
        await _reply(
            update,
            f'❌ No encontré nada para "{query}".\n\n'
            "¿Quieres intentar con otra palabra?",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("Sí, quiero algo más", callback_data="more:yes")],
                [InlineKeyboardButton("No, ya está todo", callback_data="more:no")],
            ]),
            parse_mode="Markdown",
        )
        state.status = Status.AWAITING_MORE
        return

    state.pending_query = query
    state.pending_options = products
    state.status = Status.SHOWING_OPTIONS

    text = format_product_options(query, products)
    keyboard = []
    row = []
    for i, p in enumerate(products[:10], start=1):
        row.append(InlineKeyboardButton(str(i), callback_data=f"sel:{p['id']}"))
        if len(row) == 5:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
    keyboard.append([InlineKeyboardButton("❌ Ninguno", callback_data="sel:none")])

    await _reply(update, text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")


# ---------------------------------------------------------------------------
# Preguntar si quiere algo más
# ---------------------------------------------------------------------------
async def _ask_for_more(update: Update, state: UserState):
    state.touch()
    state.status = Status.AWAITING_MORE
    await _reply(
        update,
        "¿Necesitas algo más?",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ Sí", callback_data="more:yes")],
            [InlineKeyboardButton("❌ No", callback_data="more:no")],
        ]),
        parse_mode="Markdown",
    )


# ---------------------------------------------------------------------------
# Preguntar si quiere ver la lista
# ---------------------------------------------------------------------------
async def _ask_for_list(update: Update, state: UserState):
    state.touch()
    state.status = Status.AWAITING_LIST_CONFIRM
    await _reply(
        update,
        "¿Quieres ver tu lista de compras?",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("🛍️ Ver lista", callback_data="list:yes")],
            [InlineKeyboardButton("👋 No, gracias", callback_data="list:no")],
        ]),
        parse_mode="Markdown",
    )


# ---------------------------------------------------------------------------
# Timeout: preguntar nueva lista o añadir
# ---------------------------------------------------------------------------
async def _ask_timeout_new_or_add(update: Update, state: UserState):
    state.touch()
    state.status = Status.WAITING_NEW_OR_ADD
    count = len(state.items)
    await _reply(
        update,
        f"⏳ Han pasado más de 10 minutos.\n"
        f"Tienes una lista en curso con *{count}* producto(s).\n\n"
        f"¿Quieres añadir a esa lista o empezar una nueva?",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("➕ Añadir a existente", callback_data="timeout:add")],
            [InlineKeyboardButton("🆕 Nueva lista", callback_data="timeout:new")],
        ]),
        parse_mode="Markdown",
    )


# ---------------------------------------------------------------------------
# Handler de mensajes de texto
# ---------------------------------------------------------------------------
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user_text = update.message.text.strip()
    state = get_state(chat_id)

    # Comprobar timeout antes de procesar
    if is_timed_out(state):
        await _ask_timeout_new_or_add(update, state)
        return

    if state.status in (Status.IDLE, Status.AWAITING_PRODUCT):
        state.status = Status.AWAITING_PRODUCT
        await _search_and_show(update, state, user_text)
        return

    if state.status == Status.SHOWING_OPTIONS:
        await _reply(
            update,
            "👆 Selecciona una opción del mensaje de arriba, por favor.",
        )
        return

    if state.status == Status.AWAITING_MORE:
        text_lower = user_text.lower()
        if text_lower in ("sí", "si", "yes", "s"):
            state.status = Status.AWAITING_PRODUCT
            await _reply(update, "¿Qué necesitas?")
        elif text_lower in ("no", "n"):
            await _ask_for_list(update, state)
        else:
            await _reply(
                update,
                "Responde *Sí* o *No*, o usa los botones de arriba 👆",
                parse_mode="Markdown",
            )
        return

    if state.status == Status.AWAITING_LIST_CONFIRM:
        text_lower = user_text.lower()
        if text_lower in ("sí", "si", "yes", "s"):
            await _show_list(update, state)
        elif text_lower in ("no", "n"):
            state.status = Status.IDLE
            await _reply(update, "¡Perfecto! Cuando necesites algo más, solo escríbeme.")
        else:
            await _reply(
                update,
                "Responde *Sí* o *No*, o usa los botones de arriba 👆",
                parse_mode="Markdown",
            )
        return

    if state.status == Status.WAITING_NEW_OR_ADD:
        await _reply(
            update,
            "👆 Selecciona una opción del mensaje de arriba, por favor.",
        )
        return

    # Fallback para cualquier otro estado
    state.status = Status.AWAITING_PRODUCT
    await _search_and_show(update, state, user_text)


# ---------------------------------------------------------------------------
# Mostrar lista
# ---------------------------------------------------------------------------
async def _show_list(update: Update, state: UserState):
    state.touch()
    text = format_shopping_list(state.items)
    await _reply(update, text, parse_mode="Markdown")
    state.status = Status.IDLE


# ---------------------------------------------------------------------------
# Handler de callbacks (botones inline)
# ---------------------------------------------------------------------------
async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    chat_id = query.message.chat.id
    state = get_state(chat_id)
    data = query.data

    # Comprobar timeout
    if is_timed_out(state) and not data.startswith("timeout:"):
        await _ask_timeout_new_or_add(update, state)
        return

    state.touch()

    # ------------------------------------------------------------------
    # Selección de producto
    # ------------------------------------------------------------------
    if data.startswith("sel:"):
        choice = data.split(":", 1)[1]

        if choice == "none":
            await _edit_or_reply(update, f'❌ Saltaste "{state.pending_query}".')
            await _ask_for_more(update, state)
            return

        selected = None
        for p in state.pending_options:
            if str(p["id"]) == choice:
                selected = p
                break

        if selected:
            state.items.append(selected)
            # Evitar duplicados exactos (misma id)
            unique_items = {i["id"]: i for i in state.items}
            state.items = list(unique_items.values())

            msg = format_product_confirmation(selected)
            if selected.get("image_url"):
                await query.message.reply_photo(
                    photo=selected["image_url"],
                    caption=msg,
                    parse_mode="Markdown",
                )
            else:
                await _edit_or_reply(update, msg, parse_mode="Markdown")
            await _ask_for_more(update, state)
        else:
            await _edit_or_reply(update, "⚠️ Opción no encontrada. Intenta de nuevo.")
            await _ask_for_more(update, state)
        return

    # ------------------------------------------------------------------
    # ¿Algo más?
    # ------------------------------------------------------------------
    if data == "more:yes":
        state.status = Status.AWAITING_PRODUCT
        await _edit_or_reply(update, "¿Qué necesitas?")
        return

    if data == "more:no":
        await _ask_for_list(update, state)
        return

    # ------------------------------------------------------------------
    # Ver lista / terminar
    # ------------------------------------------------------------------
    if data == "list:yes":
        await _show_list(update, state)
        return

    if data == "list:no":
        state.status = Status.IDLE
        await _edit_or_reply(update, "¡Perfecto! Cuando necesites algo más, solo escríbeme.")
        return

    # ------------------------------------------------------------------
    # Timeout: nueva lista o añadir
    # ------------------------------------------------------------------
    if data == "timeout:add":
        state.status = Status.AWAITING_PRODUCT
        await _edit_or_reply(update, "De acuerdo. ¿Qué necesitas añadir?")
        return

    if data == "timeout:new":
        state.reset()
        state.status = Status.AWAITING_PRODUCT
        await _edit_or_reply(
            update,
            "🆕 *Nueva lista iniciada.* ¿Qué necesitas?",
            parse_mode="Markdown",
        )
        return


# ---------------------------------------------------------------------------
# Lifecycle (FastAPI lifespan)
# ---------------------------------------------------------------------------
_app = None


async def start_bot():
    global _app
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        logger.error("TELEGRAM_BOT_TOKEN no configurado.")
        return

    _app = (
        ApplicationBuilder()
        .token(token)
        .concurrent_updates(True)
        .build()
    )

    _app.add_handler(CommandHandler("start", start))
    _app.add_handler(CommandHandler("lista", list_command))
    _app.add_handler(CommandHandler("reset", reset_command))
    _app.add_handler(CommandHandler("nuevo", nuevo_command))
    _app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    _app.add_handler(CallbackQueryHandler(handle_callback))

    await _app.initialize()
    await _app.start()
    await _app.updater.start_polling(drop_pending_updates=True)
    logger.info("Bot de Telegram iniciado.")


async def stop_bot():
    global _app
    if _app:
        await _app.updater.stop()
        await _app.stop()
        await _app.shutdown()
        logger.info("Bot de Telegram detenido.")
