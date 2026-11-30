"""Traduce al español los mensajes que Freqtrade manda por Telegram.

Se aplica justo antes de enviar cada mensaje. Solo cambia textos conocidos (etiquetas, frases y valores exactos);
lo que no reconoce lo deja como está. Nunca toca números, pares ni fechas. Si algo falla, devuelve el texto original.
"""
import re

# Etiquetas en negrita: *Etiqueta:* (Markdown) o <b>Etiqueta:</b> (HTML)
ETIQUETAS = {
    "Amount": "Cantidad",
    "Average Price": "Precio promedio",
    "Avg. Duration": "Duración promedio",
    "Best Performing": "Mejor par",
    "Bot started": "Bot iniciado",
    "Candle OHLC": "Vela OHLC",
    "Close Date": "Fecha de cierre",
    "Close Profit": "Ganancia al cierre",
    "Close Rate": "Precio de cierre",
    "Closest": "Más cercano",
    "Create Date": "Fecha de creación",
    "Cumulative Profit": "Ganancia acumulada",
    "Current Drawdown": "Caída actual",
    "Current Pair": "Par actual",
    "Current Rate": "Precio actual",
    "Current state": "Estado actual",
    "Direction": "Dirección",
    "Duration": "Duración",
    "ERROR": "ERROR",
    "Enter Tag": "Etiqueta de entrada",
    "Entry Tag Performance": "Rendimiento por etiqueta de entrada",
    "Entry strategy": "Estrategia de entrada",
    "Exchange": "Exchange",
    "Exit Rate": "Precio de salida",
    "Exit Reason": "Motivo de salida",
    "Exit Reason Performance": "Rendimiento por motivo de salida",
    "Exit strategy": "Estrategia de salida",
    "Expectancy (Ratio)": "Expectativa (ratio)",
    "Final Profit": "Ganancia final",
    "Initial Stoploss": "Stop loss inicial",
    "Key": "Clave",
    "Latest Trade opened": "Última operación abierta",
    "Liquidation": "Liquidación",
    "Liquidation Stop": "Stop de liquidación",
    "Market": "Mercado",
    "Max Drawdown": "Caída máxima",
    "Max enter position adjustment": "Máx. ajustes de entrada",
    "Max open Trades": "Máx. operaciones abiertas",
    "Minimum ROI": "ROI mínimo",
    "Mix Tag Performance": "Rendimiento combinado",
    "Mode": "Modo",
    "New Total": "Nuevo total",
    "Number of Entries": "Cantidad de entradas",
    "Number of Exits": "Cantidad de salidas",
    "Only trail above offset": "Seguir solo por encima del offset",
    "Open Date": "Fecha de apertura",
    "Open Order": "Orden abierta",
    "Open Rate": "Precio de entrada",
    "Order Filled": "Orden ejecutada",
    "Pair": "Par",
    "Performance": "Rendimiento",
    "Position adjustment": "Ajuste de posición",
    "Profit": "Ganancia",
    "Profit factor": "Factor de ganancia",
    "ROI": "ROI",
    "Realized Profit": "Ganancia realizada",
    "Remaining": "Restante",
    "Stake per trade": "Monto por operación",
    "Status": "Estado",
    "Stoploss": "Stop loss",
    "Stoploss distance": "Distancia al stop loss",
    "Strategy": "Estrategia",
    "Strategy version": "Versión de la estrategia",
    "Sub Profit": "Ganancia parcial",
    "Timeframe": "Temporalidad",
    "Total": "Total",
    "Total Profit": "Ganancia total",
    "Total Trade Count": "Total de operaciones",
    "Total invested": "Total invertido",
    "Trade ID": "ID de operación",
    "Trading volume": "Volumen operado",
    "Trailing Stoploss": "Stop loss móvil",
    "Trailing stop offset": "Offset del stop móvil",
    "Trailing stop positive": "Stop móvil positivo",
    "Type": "Tipo",
    "Unrealized Profit": "Ganancia no realizada",
    "Unrealized Sub Profit": "Ganancia parcial no realizada",
    "Update Date": "Fecha de actualización",
    "Value": "Valor",
    "Version": "Versión",
    "Warning": "Aviso",
    "Win / Loss": "Ganadas / Perdidas",
    "Winrate": "Tasa de acierto",
    "Protection": "Protección",
    "All pairs": "Todos los pares",
}

# Contenido exacto entre `comillas invertidas` (valores)
VALORES = {
    "Long": "Larga (compra)",
    "Short": "Corta (venta en corto)",
    "long": "larga (compra)",
    "short": "corta (venta en corto)",
    "running": "en marcha",
    "stopped": "detenido",
    "paused": "en pausa",
    "Off": "No",
    "On": "Sí",
    "roi": "ROI (objetivo de ganancia)",
    "stop_loss": "stop loss",
    "stoploss_on_exchange": "stop loss en el exchange",
    "trailing_stop_loss": "stop loss móvil",
    "exit_signal": "señal de salida",
    "force_exit": "salida forzada",
    "emergency_exit": "salida de emergencia",
    "custom_exit": "salida personalizada",
    "liquidation": "liquidación",
    "No closed trade": "Ninguna operación cerrada",
    "Dry run is enabled. All trades are simulated.":
        "El modo simulación (dry run) está activado. Todas las operaciones son simuladas.",
}

# Frases (regex -> reemplazo), en orden. Van fuera de los bloques de código.
FRASES = [
    (r"Dry run is enabled\. All trades are simulated\.",
     "El modo simulación (dry run) está activado. Todas las operaciones son simuladas."),
    (r"Searching for (\S+) pairs to buy and sell based on ",
     r"Buscando pares en \1 para comprar y vender según "),
    (r"VolumePairList - top (\d+) volume pairs\.?", r"VolumePairList: los \1 pares con más volumen"),
    (r"Using Protections:", "Protecciones activas:"),
    (r"\bno active trade\b", "No hay operaciones abiertas"),
    (r"No open trade found\.", "No encontré operaciones abiertas."),
    (r"No trades yet\.", "Todavía no hay operaciones."),
    (r"Simulated balances in Dry Mode\.", "Saldos simulados (modo simulación)."),
    (r"(^|\n)Warning: ", r"\1Aviso: "),
    (r"\(profit: ", "(ganancia: "),
    (r"\(loss: ", "(pérdida: "),
    (r"Starting capital:", "Capital inicial:"),
    (r"\(Bot managed assets only\)", "(solo lo que maneja el bot)"),
    (r"Estimated Value", "Valor estimado"),
    (r"`Available: ", "`Disponible: "),
    (r"`Balance: ", "`Saldo: "),
    (r"`Pending: ", "`Pendiente: "),
    (r"`Bot Owned: ", "`Del bot: "),
    (r"\bAvailable: ", "Disponible: "),
    (r"\bBalance: ", "Saldo: "),
    (r"\bPending: ", "Pendiente: "),
    (r"\bBot Owned: ", "Del bot: "),
    (r"\bstarting trader \.\.\.", "iniciando el trader..."),
    (r"\balready running\b", "ya estaba en marcha"),
    (r"\bstopping trader \.\.\.", "deteniendo el trader..."),
    (r"\balready stopped\b", "ya estaba detenido"),
    (r"Reloading config \.\.\.", "Recargando la configuración..."),
    (r"paused, no more entries will occur from now\. Run /start to enable entries\.",
     "en pausa: no va a abrir operaciones nuevas. Usá /iniciar para reanudar."),
    (r"Reloaded from orders from exchange", "Recargado con las órdenes del exchange"),
    (r"(\d+) open trades active\.", r"\1 operaciones abiertas."),
    (r"\bNew Trade filled\b", "Operación nueva ejecutada"),
    (r"\bNew Trade\b", "Operación nueva"),
    (r"\bPosition increase filled\b", "Aumento de posición ejecutado"),
    (r"\bIncreasing position\b", "Aumentando posición"),
    (r"\bPartially exited\b", "Cerró parcialmente"),
    (r"\bPartially exiting\b", "Cerrando parcialmente"),
    (r"(:\*?\s)Exited\b", r"\1Cerró"),
    (r"(:\*?\s)Exiting\b", r"\1Cerrando"),
    (r"Cancelling partial enter Order for (\S+) \(#(\d+)\)\. Reason: ",
     r"Cancelando la orden parcial de entrada de \1 (#\2). Motivo: "),
    (r"Cancelling partial exit Order for (\S+) \(#(\d+)\)\. Reason: ",
     r"Cancelando la orden parcial de salida de \1 (#\2). Motivo: "),
    (r"Cancelling enter Order for (\S+) \(#(\d+)\)\. Reason: ",
     r"Cancelando la orden de entrada de \1 (#\2). Motivo: "),
    (r"Cancelling exit Order for (\S+) \(#(\d+)\)\. Reason: ",
     r"Cancelando la orden de salida de \1 (#\2). Motivo: "),
    (r" triggered due to ", " activada por "),
    (r" will be locked until ", " queda bloqueado hasta "),
    (r"Force exit canceled\.", "Salida forzada cancelada."),
    (r"Force enter canceled\.", "Entrada forzada cancelada."),
    (r"Manually exiting Trade #", "Cerrando manualmente la operación #"),
    (r"Manually entering ", "Entrando manualmente "),
    (r"Which trade\?", "¿Qué operación?"),
    (r"Which pair\?", "¿Qué par?"),
    (r"No active locks\.", "No hay bloqueos activos."),
    (r"Open order canceled\.", "Orden abierta cancelada."),
    (r"Trade-id not set\.", "Falta el ID de la operación."),
    (r"Last process: ", "Último proceso: "),
    (r"Initial bot start: ", "Primer arranque del bot: "),
    (r"Last bot restart: ", "Último reinicio del bot: "),
    (r"Showing Profit since", "Ganancia desde"),
    (r"Using whitelist ", "Lista blanca en uso "),
    (r"Blacklist contains ", "La lista negra tiene "),
    (r"Daily Profit over the last (\d+) days", r"Ganancia diaria de los últimos \1 días"),
    (r"Weekly Profit over the last (\d+) weeks \(starting from Monday\)",
     r"Ganancia semanal de las últimas \1 semanas (desde el lunes)"),
    (r"Monthly Profit over the last (\d+) months", r"Ganancia mensual de los últimos \1 meses"),
    (r"(\d+) recent trades", r"\1 operaciones recientes"),
    (r"\bClosed trades\b", "Operaciones cerradas"),
    (r"\bAll trades\b", "Todas las operaciones"),
    (r"\(incl\. realized Profits\)", "(incluye ganancias realizadas)"),
    (r"Please make sure to take care of this asset on the exchange manually\.",
     "Revisá este activo a mano en el exchange."),
    (r"Currently set market direction: ", "Dirección de mercado actual: "),
    (r"Successfully updated market direction from ", "Dirección de mercado actualizada de "),
    (r"\bvalid commands are: ", "comandos válidos: "),
    # tiempos relativos ("2 hours ago")
    (r"\bjust now\b", "recién"),
    (r"\ba moment ago\b", "hace un momento"),
    (r"\ban? second ago\b", "hace un segundo"),
    (r"\ban? minute ago\b", "hace un minuto"),
    (r"\ban? hour ago\b", "hace una hora"),
    (r"\ba day ago\b", "hace un día"),
    (r"\ba week ago\b", "hace una semana"),
    (r"\ba month ago\b", "hace un mes"),
    (r"\ba year ago\b", "hace un año"),
    (r"\b(\d+) seconds ago\b", r"hace \1 segundos"),
    (r"\b(\d+) minutes ago\b", r"hace \1 minutos"),
    (r"\b(\d+) hours ago\b", r"hace \1 horas"),
    (r"\b(\d+) days ago\b", r"hace \1 días"),
    (r"\b(\d+) weeks ago\b", r"hace \1 semanas"),
    (r"\b(\d+) months ago\b", r"hace \1 meses"),
    (r"\b(\d+) years ago\b", r"hace \1 años"),
    (r"\bin (\d+) minutes\b", r"en \1 minutos"),
    (r"\bin (\d+) hours\b", r"en \1 horas"),
]
_FRASES = [(re.compile(p), r) for p, r in FRASES]

# Encabezados de tablas (dentro de bloques de código): se reemplazan por textos del MISMO largo o más cortos,
# rellenados con espacios, para no desalinear las columnas.
ENCABEZADOS = {
    "Close Date": "Cierre",
    "Pair (ID L/S)": "Par (ID L/S)",
    "Pair (ID)": "Par (ID)",
    "Pair": "Par",
    "Since": "Desde",
    "Profit %": "Gan. %",
    "Profit": "Gan.",
    "Trades": "Ops.",
    "Day (count)": "Día (ops)",
    "Monday (count)": "Lunes (ops)",
    "Month (count)": "Mes (ops)",
    "Exit Reason": "Motivo",
    "Exits": "Sal.",
    "Wins": "Gan.",
    "Losses": "Perd.",
    "Avg. Duration": "Dur. promedio",
    "Until": "Hasta",
    "Reason": "Motivo",
    "current": "actual",
    "max": "máx",
    "total stake": "monto total",
    "Currency": "Moneda",
    "# Entries": "# Entr.",
}
_RE_ETIQ_MD = re.compile(r"\*([^*\n`]{1,45}?)(:?)\s?\*")
_RE_ETIQ_HTML = re.compile(r"<b>([^<\n]{1,45}?)(:?)</b>")
_RE_VALOR = re.compile(r"`([^`\n]{1,80})`")
_RE_CODIGO = re.compile(r"(```.*?```|<pre>.*?</pre>)", re.S)
_RE_SEPARADOR = re.compile(r"^\s*-{2,}(\s+-{2,})*\s*$")


def _etiqueta_md(m):
    nombre, dos_puntos = m.group(1).strip(), m.group(2)
    es = ETIQUETAS.get(nombre)
    if es is None:
        return m.group(0)
    return f"*{es}{dos_puntos}*" if dos_puntos else f"*{es}*"


def _etiqueta_html(m):
    es = ETIQUETAS.get(m.group(1).strip())
    return f"<b>{es}{m.group(2)}</b>" if es else m.group(0)


def _valor(m):
    es = VALORES.get(m.group(1).strip())
    return f"`{es}`" if es else m.group(0)


def _encabezado(linea):
    """Traduce los títulos de una fila de encabezado sin cambiar el ancho de las columnas."""
    for en, es in sorted(ENCABEZADOS.items(), key=lambda x: -len(x[0])):
        if len(es) > len(en):
            continue
        linea = re.sub(rf"(?<![\w(]){re.escape(en)}(?![\w)])", es.ljust(len(en)), linea)
    return linea


def _bloque_codigo(bloque):
    """En una tabla, solo se traduce la fila que está justo arriba de la línea de guiones."""
    lineas = bloque.split("\n")
    for i in range(1, len(lineas)):
        if _RE_SEPARADOR.match(lineas[i]):
            lineas[i - 1] = _encabezado(lineas[i - 1])
    return "\n".join(lineas)


def _texto(t):
    t = _RE_ETIQ_MD.sub(_etiqueta_md, t)
    t = _RE_ETIQ_HTML.sub(_etiqueta_html, t)
    for rx, rep in _FRASES:
        t = rx.sub(rep, t)
    return _RE_VALOR.sub(_valor, t)


def traducir(texto):
    """Devuelve el mensaje en español. Si algo sale mal, devuelve el original."""
    if not isinstance(texto, str) or not texto:
        return texto
    try:
        partes = _RE_CODIGO.split(texto)
        return "".join(_bloque_codigo(p) if i % 2 else _texto(p) for i, p in enumerate(partes))
    except Exception:                                                # noqa: BLE001
        return texto
