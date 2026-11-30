"""Arranca Freqtrade con Telegram en español.

En docker-compose.yml:  entrypoint: ["python3", "/freqtrade/user_data/freqtrade-es/espanol/iniciar.py"]
(el resto del comando queda igual: trade --config ... --strategy ...)
Si el parche no se puede aplicar, Freqtrade arranca igual, en inglés.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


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
        print("[espanol] Estoy vivo activado (latido diario 21:15 y healthchecks si está configurado)", flush=True)
    except Exception as e:                                           # noqa: BLE001
        print(f"[espanol] No pude activar el estoy vivo: {e}", flush=True)
    from freqtrade.main import main as freqtrade_main
    freqtrade_main(sys.argv[1:])


if __name__ == "__main__":
    main()
