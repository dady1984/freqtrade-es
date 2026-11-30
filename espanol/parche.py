"""Parche de Telegram de Freqtrade en español, sin modificar la imagen oficial.

- Traduce cada mensaje justo antes de mandarlo (_send_msg y _update_msg).
- Agrega comandos en español (/estado, /saldo, /ganancia...) que llaman a las mismas funciones; los comandos en
  inglés siguen funcionando.
- Traduce los argumentos en español ("/estado tabla", "/cerrar todas", "/saldo completo").
- Teclado de botones y menú de comandos de Telegram en español; /ayuda (y /help) en español.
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
}
# los que aparecen en el menú "/" de Telegram (no todos, para que no sea eterno)
MENU = ["estado", "ganancia", "saldo", "diario", "operaciones", "rendimiento", "contar", "iniciar", "pausa",
        "detener", "bloqueos", "lista_blanca", "registros", "salud", "ayuda"]

ARGUMENTOS = {"tabla": "table", "todas": "all", "todos": "all", "completo": "full", "ordenada": "sorted",
              "ordenado": "sorted", "solo_base": "baseonly", "larga": "long", "corta": "short",
              "neutral": "even", "ninguna": "none"}

TECLADO = [
    ["/diario", "/ganancia", "/saldo"],
    ["/estado", "/estado tabla", "/rendimiento"],
    ["/contar", "/iniciar", "/detener", "/ayuda"],
]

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
    "\n`Los comandos en inglés (/status, /profit, /balance...) también funcionan.`"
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
    from telegram.ext import CommandHandler

    T = tg.Telegram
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
