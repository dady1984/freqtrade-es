"""Parche de Telegram de Freqtrade en español, sin modificar la imagen oficial.

- Traduce cada mensaje justo antes de mandarlo (_send_msg y _update_msg).
- Agrega comandos en español (/estado, /saldo, /ganancia...) que llaman a las mismas funciones; los comandos en
  inglés siguen funcionando.
- Traduce los argumentos en español ("/estado tabla", "/cerrar todas", "/saldo completo").
- Teclado de botones con emojis y menú de comandos de Telegram en español; /ayuda (y /help) en español.
- /mercado (botón 🔎 Mercado): cómo está cada moneda frente a la regla de compra.
- Los botones mandan texto ("📊 Estado") y también se puede escribir la palabra sola ("estado", "ganancia").
  Por texto solo funcionan los comandos de CONSULTA; los que cambian algo (detener, cerrar...) necesitan la "/".
Probado con Freqtrade 2026.10. Si una versión nueva cambia algo, aplicar() falla y el bot sigue en inglés.
"""
import logging

from traduccion import traducir

log = logging.getLogger("espanol")

# comando en español -> (método de Freqtrade, descripción para el menú de Telegram)
COMANDOS = {
    "estado": ("_status", "Operaciones abiertas (/estado tabla para verlas en tabla)"),
    "ganancia": ("_profit", "Ganancia acumulada de las operaciones cerradas"),
    "saldo": ("_balance", "Saldo que maneja el bot"),
    "diario": ("_daily", "Ganancia por día"),
    "semanal": ("_weekly", "Ganancia por semana"),
    "mensual": ("_monthly", "Ganancia por mes"),
    "operaciones": ("_trades", "Últimas operaciones cerradas"),
    "rendimiento": ("_performance", "Rendimiento por par"),
    "estadisticas": ("_stats", "Ganadas y perdidas por motivo de salida"),
    "entradas": ("_enter_tag_performance", "Rendimiento por etiqueta de entrada"),
    "salidas": ("_exit_reason_performance", "Rendimiento por motivo de salida"),
    "contar": ("_count", "Operaciones abiertas vs el máximo permitido"),
    "mercado": ("_mercado_es", "Cómo está cada moneda frente a la regla de compra"),
    "iniciar": ("_start", "Iniciar el trader"),
    "detener": ("_stop", "Detener el trader"),
    "pausa": ("_pause", "No abrir operaciones nuevas (las abiertas siguen)"),
    "cerrar": ("_force_exit", "Cerrar una operación ya: /cerrar ID o /cerrar todas"),
    "cancelar_orden": ("_cancel_open_order", "Cancelar las órdenes abiertas de una operación"),
    "borrar": ("_delete_trade", "Borrar una operación de la base de datos"),
    "orden": ("_order", "Órdenes de una operación"),
    "bloqueos": ("_locks", "Pares bloqueados"),
    "desbloquear": ("_delete_locks", "Desbloquear un par o un bloqueo"),
    "lista_blanca": ("_whitelist", "Pares que puede operar"),
    "lista_negra": ("_blacklist", "Pares excluidos (o agregar uno)"),
    "registros": ("_logs", "Últimas líneas del registro"),
    "salud": ("_health", "Última actividad del bot"),
    "config": ("_show_config", "Configuración en uso"),
    "recargar": ("_reload_config", "Recargar la configuración"),
    "ayuda": ("_help", "Esta ayuda"),
    "actualizar": ("_actualizar_es", "Ver si hay versión nueva (/actualizar confirmar para instalarla)"),
    "revertir": ("_revertir_es", "Volver a la versión anterior (/revertir confirmar)"),
    "reiniciar": ("_reiniciar_es", "Reiniciar Freqtrade (/reiniciar confirmar)"),
}
# los que aparecen en el menú "/" de Telegram (no todos, para que no sea eterno)
MENU = ["estado", "ganancia", "saldo", "mercado", "diario", "operaciones", "rendimiento", "contar", "iniciar", "pausa",
        "detener", "bloqueos", "lista_blanca", "registros", "salud", "actualizar", "reiniciar", "ayuda"]

ARGUMENTOS = {"tabla": "table", "todas": "all", "todos": "all", "completo": "full", "ordenada": "sorted",
              "ordenado": "sorted", "solo_base": "baseonly", "larga": "long", "corta": "short",
              "neutral": "even", "ninguna": "none"}

# botones de abajo: solo consultas (iniciar/detener quedan como comandos, para no tocarlos sin querer)
TECLADO = [
    ["📊 Estado", "💰 Ganancia", "💵 Saldo"],
    ["🔎 Mercado", "📅 Diario", "📋 Operaciones"],
    ["📈 Rendimiento", "🩺 Salud", "❓ Ayuda"],
]
# palabras que se aceptan sin "/" (botones o escritas): SOLO consultas, nada que cambie el bot
POR_TEXTO = {"estado", "ganancia", "saldo", "mercado", "diario", "semanal", "mensual", "operaciones",
             "rendimiento", "estadisticas", "contar", "salud", "ayuda", "bloqueos", "lista_blanca"}
SINONIMOS = {"ganancias": "ganancia", "balance": "saldo", "status": "estado", "monedas": "mercado",
             "precios": "mercado", "menu": "ayuda", "botones": "ayuda", "help": "ayuda", "dia": "diario",
             "hoy": "diario", "semana": "semanal", "mes": "mensual", "historial": "operaciones"}

AYUDA = (
    "_Control del bot_\n"
    "------------\n"
    "*/iniciar:* `Inicia el trader`\n"
    "*/pausa:* `No abre operaciones nuevas; las abiertas se manejan normalmente`\n"
    "*/detener:* `Detiene el trader`\n"
    "*/cerrar <ID>|todas:* `Cierra ya una operación (o todas), con ganancia o pérdida`\n"
    "*/cancelar_orden <ID>:* `Cancela las órdenes abiertas de una operación`\n"
    "*/borrar <ID>:* `Borra una operación de la base de datos`\n"
    "*/lista_blanca [ordenada] [solo_base]:* `Pares que puede operar`\n"
    "*/lista_negra [par]:* `Muestra los pares excluidos, o agrega uno`\n"
    "*/desbloquear <par|id>:* `Quita un bloqueo`\n"
    "*/recargar:* `Recarga la configuración`\n"
    "\n_Estado actual_\n"
    "------------\n"
    "*/config:* `Configuración en uso`\n"
    "*/bloqueos:* `Pares bloqueados por protecciones`\n"
    "*/saldo:* `Saldo que maneja el bot (/saldo completo: toda la cuenta)`\n"
    "*/registros [n]:* `Últimas líneas del registro (10 por defecto)`\n"
    "*/contar:* `Operaciones abiertas contra el máximo permitido`\n"
    "*/mercado:* `Cómo está cada moneda frente a la regla de compra`\n"
    "*/salud:* `Última vez que el bot procesó`\n"
    "\n_Estadísticas_\n"
    "------------\n"
    "*/estado [ID]:* `Operaciones abiertas (o una en particular)`\n"
    "*/estado tabla:* `Operaciones abiertas en una tabla`\n"
    "*/operaciones [n]:* `Últimas operaciones cerradas (10 por defecto)`\n"
    "*/ganancia [n]:* `Ganancia acumulada (de los últimos n días)`\n"
    "*/rendimiento:* `Rendimiento por par`\n"
    "*/diario [n]:* `Ganancia por día`\n"
    "*/semanal [n]:* `Ganancia por semana`\n"
    "*/mensual [n]:* `Ganancia por mes`\n"
    "*/estadisticas:* `Ganadas y perdidas por motivo de salida, y duración promedio`\n"
    "*/entradas [par]:* `Rendimiento por etiqueta de entrada`\n"
    "*/salidas [par]:* `Rendimiento por motivo de salida`\n"
    "*/ayuda:* `Esta ayuda`\n"
    "*/version:* `Versión de Freqtrade`\n"
    "\n_Mantenimiento_\n"
    "------------\n"
    "*/actualizar:* `Muestra si hay una versión nueva de la traducción y las estrategias`\n"
    "*/actualizar confirmar:* `La baja, la prueba, guarda la actual y reinicia`\n"
    "*/revertir confirmar:* `Vuelve a la versión anterior y reinicia`\n"
    "*/reiniciar confirmar:* `Reinicia Freqtrade`\n"
    "\n`Los botones de abajo y las palabras solas (estado, ganancia, saldo, mercado...) también funcionan. "
    "Los que cambian algo (detener, cerrar...) van siempre con /. Los comandos en inglés también funcionan.`"
)


def _con_argumentos(metodo):
    """Traduce los argumentos en español antes de llamar al comando de Freqtrade."""
    async def comando(update, context):
        if context.args:
            context.args = [ARGUMENTOS.get(a.lower(), a) for a in context.args]
        return await metodo(update, context)
    return comando


def aplicar():
    from freqtrade.rpc import telegram as tg
    from telegram import BotCommand
    from telegram.constants import ParseMode
    from telegram.ext import CommandHandler, MessageHandler, filters

    T = tg.Telegram
    _agregar_mantenimiento(T, tg, ParseMode)
    _agregar_mercado_y_texto(T, tg, ParseMode)
    faltan = [m for m, _ in COMANDOS.values() if not hasattr(T, m)]
    for m in ("_send_msg", "_update_msg", "_init_telegram_app", "_init_keyboard"):
        if not hasattr(T, m):
            faltan.append(m)
    if faltan:
        raise RuntimeError(f"esta versión de Freqtrade no tiene {faltan}")

    enviar, actualizar = T._send_msg, T._update_msg
    crear_app, teclado = T._init_telegram_app, T._init_keyboard

    async def _send_msg(self, *args, **kwargs):
        if args:
            args = (traducir(args[0]),) + args[1:]
        elif "msg" in kwargs:
            kwargs["msg"] = traducir(kwargs["msg"])
        if not getattr(self, "_menu_es", False):
            self._menu_es = True
            try:
                await self._app.bot.set_my_commands(
                    [BotCommand(c, COMANDOS[c][1][:256]) for c in MENU])
            except Exception as e:                                   # noqa: BLE001
                log.warning("No pude poner el menú en español: %s", e)
        return await enviar(self, *args, **kwargs)

    async def _update_msg(self, *args, **kwargs):
        if "msg" in kwargs:
            kwargs["msg"] = traducir(kwargs["msg"])
        elif len(args) >= 2:
            args = (args[0], traducir(args[1])) + args[2:]
        return await actualizar(self, *args, **kwargs)

    def _init_telegram_app(self):
        app = crear_app(self)
        for es, (metodo, _) in COMANDOS.items():
            app.add_handler(CommandHandler(es, _con_argumentos(getattr(self, metodo))))
        app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self._texto_es))    # botones y palabras
        log.info("Comandos en español: %s", ", ".join("/" + c for c in COMANDOS))
        return app

    def _init_keyboard(self):
        teclado(self)
        if not self._config.get("telegram", {}).get("keyboard"):   # si configuraste un teclado propio, se respeta
            self._keyboard = TECLADO

    @tg.authorized_only
    async def _help(self, update, context):
        await self._send_msg(AYUDA, parse_mode=ParseMode.MARKDOWN)

    T._send_msg = _send_msg
    T._update_msg = _update_msg
    T._init_telegram_app = _init_telegram_app
    T._init_keyboard = _init_keyboard
    T._help = _help


def _agregar_mantenimiento(T, tg, ParseMode):
    """Agrega /actualizar, /revertir y /reiniciar (con 'confirmar') como métodos de Telegram."""
    import asyncio

    import mantenimiento as mt

    def _confirma(context):
        return bool(context.args) and context.args[0].lower() in ("confirmar", "si", "sí", "confirm")

    async def responder(self, texto):
        await self._send_msg(texto, parse_mode=ParseMode.MARKDOWN)

    @tg.authorized_only
    async def _actualizar_es(self, update, context):
        try:
            sha, mensaje, fecha = await asyncio.to_thread(mt.ultima_version)
        except Exception as e:                                       # noqa: BLE001
            await responder(self, f"⚠️ No pude consultar GitHub: `{str(e)[:200]}`")
            return
        actual = mt.version_instalada()
        if sha == actual:
            await responder(self, f"✅ Ya tenés la última versión (`{sha[:7]}`).")
            return
        if not _confirma(context):
            await responder(self, f"🔄 Hay una versión nueva en GitHub\n*Actual:* `{actual[:7] or 'desconocida'}`\n"
                                  f"*Nueva:* `{sha[:7]}` ({fecha})\n*Cambio:* {mensaje}\n\n"
                                  "Para instalarla mandá `/actualizar confirmar`. Antes de instalar la pruebo; "
                                  "si algo falla, sigo con la actual.")
            return
        await responder(self, "⬇️ Bajando y probando la versión nueva...")
        try:
            ok, detalle = await asyncio.to_thread(mt.actualizar, sha)
        except Exception as e:                                       # noqa: BLE001
            ok, detalle = False, str(e)[:200]
        if not ok:
            await responder(self, f"⚠️ No actualicé: `{detalle}`. Sigo con la versión actual.")
            return
        await responder(self, f"✅ Actualizado a `{sha[:7]}`. Guardé la anterior (`/revertir confirmar` para volver). "
                              "Reiniciando: vuelvo en un minuto.")
        mt.reiniciar()

    @tg.authorized_only
    async def _revertir_es(self, update, context):
        if not _confirma(context):
            await responder(self, "↩️ Esto vuelve a la versión anterior de la traducción y las estrategias, y reinicia.\n"
                                  "Para hacerlo mandá `/revertir confirmar`.")
            return
        ok, detalle = await asyncio.to_thread(mt.revertir)
        if not ok:
            await responder(self, f"⚠️ No pude revertir: `{detalle}`.")
            return
        await responder(self, "✅ Volví a la versión anterior. Reiniciando: vuelvo en un minuto.")
        mt.reiniciar()

    @tg.authorized_only
    async def _reiniciar_es(self, update, context):
        if not _confirma(context):
            await responder(self, "🔁 Esto reinicia Freqtrade (las operaciones abiertas quedan guardadas).\n"
                                  "Para hacerlo mandá `/reiniciar confirmar`.")
            return
        await responder(self, "🔁 Reiniciando: vuelvo en un minuto.")
        mt.reiniciar()

    T._actualizar_es = _actualizar_es
    T._revertir_es = _revertir_es
    T._reiniciar_es = _reiniciar_es


def _normalizar(texto):
    """'📊 Estadísticas ' -> 'estadisticas'."""
    import unicodedata
    t = unicodedata.normalize("NFKD", texto or "").encode("ascii", "ignore").decode().lower()
    return "_".join("".join(c if c.isalnum() or c in " _" else " " for c in t).split())


def comando_de_texto(texto):
    """Comando en español para un botón o palabra suelta, o None. Solo consultas (POR_TEXTO)."""
    t = _normalizar(texto)
    t = SINONIMOS.get(t, t)
    return t if t in POR_TEXTO else None


def _es_uno(valor):
    """True si la señal vale 1. Las velas sin señal quedan vacías (NaN), y NaN no se puede pasar a entero."""
    try:
        return float(valor) == 1.0
    except (TypeError, ValueError):
        return False


def _num(x, dec=2):
    t = f"{abs(x):,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return ("-" if x < 0 and t.strip("0,.") else "") + t


def _pct(x):
    return ("+" if x >= 0 else "") + _num(x * 100, 1) + "%"


def texto_mercado(bot):
    """Cómo está cada moneda frente a la regla de compra, con la última vela cerrada que analizó el bot."""
    estrategia = bot.strategy
    tf = estrategia.timeframe
    rapida, filtro = getattr(estrategia, "media_rapida", None), getattr(estrategia, "media_filtro", None)
    lineas, fecha = [], None
    for par in bot.active_pair_whitelist:
        df, _ = bot.dataprovider.get_analyzed_dataframe(par, tf)
        nombre = par.split("/")[0]
        if df is None or not len(df):
            lineas.append(f"⏳ *{nombre}*: todavía sin analizar")
            continue
        u = df.iloc[-1]
        fecha = u.get("date", fecha)
        compra = _es_uno(u.get("enter_long"))
        precio = float(u["close"])
        linea = f"{'✅' if compra else '❌'} *{nombre}* {_num(precio, 2 if precio >= 100 else 4)}"
        mr, mf = u.get("media_rapida"), u.get("media_filtro")
        if rapida and filtro and mr and mf and mr == mr and mf == mf:          # (x == x) descarta NaN
            mr, mf = float(mr), float(mf)
            linea += (f"\n      precio vs media {rapida}: {_pct(precio / mr - 1)} · "
                      f"media {rapida} vs {filtro}: {_pct(mr / mf - 1)}")
        lineas.append(linea)
    cab = "🔎 *Mercado*"
    if fecha is not None:
        try:
            cab += f" (vela del {fecha:%d/%m})"
        except Exception:                                            # noqa: BLE001
            pass
    regla = (f"Compra si: precio arriba de la media de {rapida} días y media de {rapida} arriba de la de {filtro}.\n"
             if rapida and filtro else "")
    pie = "\n✅ = cumple la regla de compra · ❌ = no la cumple."
    if rapida and filtro:
        pie += " Negativo = debajo de la media."
    if tf == "1d":
        pie += "\nRevisa al cierre de cada día: 21:00 de Argentina."
    return cab + "\n" + regla + "\n" + "\n".join(lineas or ["Sin monedas en la lista."]) + "\n" + pie


def _agregar_mercado_y_texto(T, tg, ParseMode):
    """/mercado y el manejo de botones/palabras sin '/'."""
    @tg.authorized_only
    async def _mercado_es(self, update, context):
        try:
            texto = texto_mercado(self._rpc._freqtrade)
        except Exception as e:                                       # noqa: BLE001
            texto = f"⚠️ No pude armar el resumen del mercado: `{str(e)[:150]}`"
        await self._send_msg(texto, parse_mode=ParseMode.MARKDOWN)

    @tg.authorized_only
    async def _texto_es(self, update, context):
        if not update.message or not update.message.text:
            return
        cmd = comando_de_texto(update.message.text)
        if not cmd:
            await self._send_msg("🤔 No entendí. Usá los botones de abajo o /ayuda.\n"
                                 "_Lo que cambia el bot (detener, cerrar...) va con el comando con /._",
                                 parse_mode=ParseMode.MARKDOWN)
            return
        context.args = []
        await getattr(self, COMANDOS[cmd][0])(update, context)

    T._mercado_es = _mercado_es
    T._texto_es = _texto_es
