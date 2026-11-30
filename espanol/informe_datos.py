"""Junta los datos del informe semanal. Corre ADENTRO del contenedor de Freqtrade y solo LEE:
la base de datos de operaciones, la configuración (sin tokens ni claves) y los precios públicos de Binance.
Imprime un JSON por pantalla. No compra, no vende y no toca nada.

    docker compose exec -T freqtrade python3 /freqtrade/user_data/freqtrade-es/espanol/informe_datos.py
"""
import glob
import importlib.util
import json
import os
import re
import sqlite3
import sys
from datetime import datetime, timedelta, timezone

USER_DATA = "/freqtrade/user_data"


def _num(x, dec=2, signo=False):
    """Formato argentino: 60.013,02 (con signo opcional: +5,80)."""
    if x is None:
        return "-"
    t = f"{abs(x):,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    if x < 0 and t.strip("0,.") != "":
        return "-" + t
    return ("+" + t) if signo else t


def _pct(x):
    return _num(x * 100, 1, signo=True) + "%"


def _precio(x):
    return _num(x, 2 if x >= 100 else 4)


def _argumentos():
    """Argumentos con los que se inició Freqtrade (estrategia, configs, base de datos)."""
    for ruta in ["/proc/1/cmdline"] + sorted(glob.glob("/proc/[0-9]*/cmdline")):
        try:
            with open(ruta, "rb") as f:
                args = [a.decode("utf-8", "replace") for a in f.read().split(b"\0") if a]
        except OSError:
            continue
        if "--strategy" in args or "-s" in args:
            return args
    return []


def _valor(args, *nombres):
    vals = []
    for i, a in enumerate(args):
        for n in nombres:
            if a == n and i + 1 < len(args):
                vals.append(args[i + 1])
            elif a.startswith(n + "="):
                vals.append(a.split("=", 1)[1])
    return vals


def _config(args):
    """Une las configs en el mismo orden que Freqtrade. Solo se usan claves sin secretos."""
    cfg = {}
    for ruta in _valor(args, "--config", "-c") or [f"{USER_DATA}/config.json"]:
        try:
            with open(ruta, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        for k, v in d.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    ex = cfg.get("exchange", {})
    return {"dry_run": cfg.get("dry_run", True), "billetera": float(cfg.get("dry_run_wallet", 1000) or 1000),
            "moneda": cfg.get("stake_currency", "USDT"), "estrategia_cfg": cfg.get("strategy", ""),
            "ruta_estrategias": cfg.get("strategy_path", ""),
            "pares": ex.get("pair_whitelist", []), "lista_negra": ex.get("pair_blacklist", []),
            "db": cfg.get("db_url", ""), "fee": cfg.get("fee")}


def _parametros(nombre, rutas):
    """media_rapida / media_filtro de la estrategia (si las tiene)."""
    for carpeta in rutas:
        for archivo in sorted(glob.glob(os.path.join(carpeta, "*.py"))):
            try:
                with open(archivo, encoding="utf-8") as f:
                    if not re.search(rf"^class {re.escape(nombre)}\(", f.read(), re.M):
                        continue
                spec = importlib.util.spec_from_file_location("estrategia_informe", archivo)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                clase = getattr(mod, nombre)
                return {"timeframe": getattr(clase, "timeframe", ""),
                        "media_rapida": getattr(clase, "media_rapida", None),
                        "media_filtro": getattr(clase, "media_filtro", None)}
            except Exception:                                      # noqa: BLE001
                continue
    return {}


def _operaciones(db_url):
    ruta = db_url.replace("sqlite:///", "", 1) if db_url.startswith("sqlite:///") else ""
    if not ruta or not os.path.isfile(ruta):
        return None
    con = sqlite3.connect(f"file:{ruta}?mode=ro", uri=True)        # solo lectura
    con.row_factory = sqlite3.Row
    filas = [dict(r) for r in con.execute("SELECT * FROM trades ORDER BY id")]
    con.close()
    return filas


def _fecha(t):
    if not t:
        return None
    d = datetime.fromisoformat(str(t).replace("Z", ""))
    return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d


def main():
    args = _argumentos()
    cfg = _config(args)
    estrategia = (_valor(args, "--strategy", "-s") or [cfg["estrategia_cfg"]])[0]
    db_url = (_valor(args, "--db-url") or [cfg["db"]])[0] or f"sqlite:///{USER_DATA}/tradesv3.dryrun.sqlite"
    rutas = _valor(args, "--strategy-path") + ([cfg["ruta_estrategias"]] if cfg["ruta_estrategias"] else []) + [
        f"{USER_DATA}/strategies", f"{USER_DATA}/freqtrade-es/estrategias"]
    param = _parametros(estrategia, rutas)
    negra = [re.compile(p) for p in cfg["lista_negra"]]
    pares = [p for p in cfg["pares"] if not any(n.fullmatch(p) for n in negra)]

    import ccxt                                                     # viene con Freqtrade
    ex = ccxt.binance()
    ahora = datetime.now(timezone.utc)
    hace7 = ahora - timedelta(days=7)
    rapida, filtro = param.get("media_rapida"), param.get("media_filtro")
    mercado, precios = [], {}
    for par in pares:
        try:
            velas = ex.fetch_ohlcv(par, "1d", limit=max(60, (filtro or 0) + 10))[:-1]   # sin la vela de hoy
        except Exception as e:                                      # noqa: BLE001
            mercado.append({"moneda": par, "error": str(e)[:120]})
            continue
        c = [v[4] for v in velas]
        precio = c[-1]
        precios[par] = precio
        fila = {"moneda": par, "precio": _precio(precio), "cambio_7_dias": _pct(precio / c[-8] - 1)}
        if rapida and filtro and len(c) >= filtro:
            mr, mf = sum(c[-rapida:]) / rapida, sum(c[-filtro:]) / filtro
            fila.update({
                f"media_{rapida}_dias": _precio(mr), f"media_{filtro}_dias": _precio(mf),
                f"precio_vs_media_{rapida}": _pct(precio / mr - 1),
                f"media_{rapida}_vs_media_{filtro}": _pct(mr / mf - 1),
                "cumple_precio_arriba_de_media": precio > mr,
                "cumple_media_rapida_arriba_de_lenta": mr > mf,
                "compraria_hoy": precio > mr and mr > mf})
        mercado.append(fila)

    # comisión: la misma que usa Freqtrade en la simulación (config "fee" o, si no está, la de Binance para el par)
    comision = cfg["fee"]
    if comision is None and pares:
        try:
            ex.load_markets()
            comision = ex.market(pares[0]).get("taker")
        except Exception:                                           # noqa: BLE001
            comision = None

    ops = _operaciones(db_url)
    resumen = {"base_de_datos_encontrada": ops is not None}
    if ops is not None:
        cerradas = [o for o in ops if not o.get("is_open")]
        abiertas = [o for o in ops if o.get("is_open")]
        ganancia_total = sum(o.get("close_profit_abs") or 0 for o in cerradas)
        sin_realizar = 0.0
        lista_abiertas = []
        for o in abiertas:
            p = precios.get(o["pair"])
            g = (p / o["open_rate"] - 1) if p and o.get("open_rate") else None
            if g is not None:
                sin_realizar += g * (o.get("stake_amount") or 0)
            lista_abiertas.append({"id": o["id"], "moneda": o["pair"], "desde": str(o.get("open_date"))[:10],
                                   "precio_compra": _precio(o["open_rate"]),
                                   "ganancia_aprox": _pct(g) if g is not None else "-"})
        comisiones = sum((o.get("fee_open_cost") or 0) + (o.get("fee_close_cost") or 0) for o in ops)
        cerradas_sem = [o for o in cerradas if _fecha(o.get("close_date")) and _fecha(o["close_date"]) >= hace7]
        resumen.update({
            "operaciones_totales": len(ops), "abiertas_ahora": len(abiertas),
            "abiertas_esta_semana": sum(1 for o in ops if _fecha(o.get("open_date")) and _fecha(o["open_date"]) >= hace7),
            "cerradas_esta_semana": [{"id": o["id"], "moneda": o["pair"], "motivo": o.get("exit_reason"),
                                      "resultado": _pct(o.get("close_profit") or 0),
                                      "resultado_usdt": _num(o.get("close_profit_abs") or 0, 2, True)}
                                     for o in cerradas_sem],
            "detalle_abiertas": lista_abiertas,
            "ganancia_cerradas_usdt": _num(ganancia_total, 2, True),
            "comisiones_pagadas_usdt": _num(comisiones, 2),
            "ganancia_abiertas_aprox_usdt": _num(sin_realizar, 2, True),
            "saldo_inicial_simulado": _num(cfg["billetera"], 2),
            "saldo_aprox_hoy": _num(cfg["billetera"] + ganancia_total + sin_realizar, 2),
            "resultado_total_aprox": _pct((ganancia_total + sin_realizar) / cfg["billetera"]),
            "primera_operacion": str(ops[0].get("open_date"))[:10] if ops else "ninguna todavía"})

    print(json.dumps({
        "fecha": ahora.strftime("%d/%m/%Y"), "simulacion": bool(cfg["dry_run"]), "estrategia": estrategia,
        "temporalidad": param.get("timeframe", ""),
        "regla_de_compra": (f"precio arriba de la media de {rapida} días y media de {rapida} arriba de la de {filtro}"
                            if rapida and filtro else ""),
        "regla_de_venta": (f"cierre debajo de la media de {rapida} días" if rapida else ""),
        "comision_binance": (f"{_num(comision * 100, 2)}% al comprar y {_num(comision * 100, 2)}% al vender, "
                             "ya descontada de los resultados" if comision else "desconocida"),
        "monedas": pares, "mercado": mercado, "bot": resumen}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:                                          # noqa: BLE001
        print(json.dumps({"error": f"{type(e).__name__}: {e}"[:300]}))
        sys.exit(1)
