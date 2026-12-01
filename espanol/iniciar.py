"""Arranca Freqtrade con Telegram en español.

En docker-compose.yml:  entrypoint: ["python3", "/freqtrade/user_data/freqtrade-es/espanol/iniciar.py"]
(el resto del comando queda igual: trade --config ... --strategy ...)
Si el parche no se puede aplicar, Freqtrade arranca igual, en inglés.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def ajustar_coingecko():
    """Que un pedido a coingecko no deje a Telegram trabado.

    /saldo, /ganancia, /diario, etc. muestran el equivalente en dólares, que Freqtrade pide a coingecko.
    La librería deja la conexión abierta para reusarla; horas después el router ya la cortó en silencio,
    el pedido se va a la nada y Freqtrade espera 120 s (y reintenta: hasta 4 min). Mientras tanto Telegram
    atiende los comandos de a uno, así que todos los que mandaste quedan en fila sin respuesta y sin error
    en el log (en el log solo aparece "Retrying ... ReadTimeoutError ... api.coingecko.com").
    Arreglo: conexión nueva en cada pedido (Connection: close) y espera máxima de 15 s (peor caso 30 s).
    Probado en el 2º bot (freqtrade-15) el 2026-12-01.
    """
    from freqtrade.util import coin_gecko
    original = coin_gecko.FtCoinGeckoApi.__init__
    if getattr(original, "_coingecko_es", False):
        return

    def __init__(self, *args, **kwargs):
        original(self, *args, **kwargs)
        self.request_timeout = 15
        self.session.headers["Connection"] = "close"

    __init__._coingecko_es = True
    coin_gecko.FtCoinGeckoApi.__init__ = __init__


def main():
    try:
        import parche
        parche.aplicar()
        print("[espanol] Telegram en español activado", flush=True)
    except Exception as e:                                           # noqa: BLE001
        print(f"[espanol] No pude activar el español, sigo en inglés: {e}", flush=True)
    try:
        import salud
        salud.aplicar()
        print("[espanol] Estoy vivo activado (healthchecks si está configurado)", flush=True)
    except Exception as e:                                           # noqa: BLE001
        print(f"[espanol] No pude activar el estoy vivo: {e}", flush=True)
    try:
        ajustar_coingecko()
        print("[espanol] coingecko: conexión nueva en cada pedido, espera máx. 15 s", flush=True)
    except Exception as e:                                           # noqa: BLE001
        print(f"[espanol] No pude ajustar coingecko: {e}", flush=True)
    from freqtrade.main import main as freqtrade_main
    freqtrade_main(sys.argv[1:])


if __name__ == "__main__":
    main()
