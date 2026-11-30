# Freqtrade en español (Telegram)

Capa de traducción para el bot de Telegram de Freqtrade, **sin modificar la imagen oficial de Docker**.
Probado con Freqtrade 2026.10.

- Traduce los mensajes justo antes de mandarlos (avisos, operaciones, saldo, ganancias, tablas, tiempos).
- Comandos en español: `/estado`, `/estado tabla`, `/ganancia`, `/saldo`, `/diario`, `/semanal`, `/mensual`,
  `/operaciones`, `/rendimiento`, `/contar`, `/iniciar`, `/pausa`, `/detener`, `/cerrar <ID>|todas`, `/bloqueos`,
  `/lista_blanca`, `/lista_negra`, `/registros`, `/salud`, `/config`, `/recargar`, `/estadisticas`, `/ayuda`...
  Los comandos en inglés siguen funcionando.
- Teclado de botones y menú `/` de Telegram en español.
- Si una versión nueva de Freqtrade cambia algo, el bot arranca igual, en inglés (lo dice en el log).

## Archivos
- `espanol/traduccion.py`: diccionario de etiquetas, frases y valores. Para traducir algo más, se agrega acá.
- `espanol/parche.py`: engancha la traducción, los comandos, el teclado y la ayuda.
- `espanol/iniciar.py`: arranca Freqtrade con el parche.
- `estrategias/TendenciaDiaria.py`: seguir la tendencia larga en velas diarias (variantes Rapida 20/50, Intermedia 30/100, Clasica 50/200).
- `estrategias/TendenciaRSI.py`: estrategia propia (compra retrocesos dentro de una tendencia alcista, 1h).
- `espanol/mantenimiento.py`: /actualizar, /revertir y /reiniciar.
- `espanol/probar.py`: prueba con el código real de Freqtrade, sin Telegram ni exchange.

## Instalación (Pi, carpeta ~/trading)
1. `git clone https://github.com/dady1984/freqtrade-es ~/trading/user_data/freqtrade-es`
2. En `~/trading/docker-compose.yml`, dentro de `freqtrade:`, agregar:
   `entrypoint: ["python3", "/freqtrade/user_data/freqtrade-es/espanol/iniciar.py"]`
3. Probar: `docker compose run --rm --entrypoint python3 freqtrade /freqtrade/user_data/freqtrade-es/espanol/probar.py`
4. Aplicar: `docker compose up -d` y mirar `docker compose logs --tail 20 freqtrade`
   (tiene que decir `[espanol] Telegram en español activado`).

## Actualizar desde Telegram
- `/actualizar`: muestra si hay una versión nueva en GitHub y qué cambió.
- `/actualizar confirmar`: la baja, la prueba con `probar.py`, guarda la actual en `.anterior/` y reinicia.
- `/revertir confirmar`: vuelve a la versión anterior y reinicia.
- `/reiniciar confirmar`: reinicia Freqtrade (se apaga ordenadamente y Docker lo levanta solo).

Solo se actualiza lo nuestro (`espanol/`, `estrategias/`); `config.json`, la base de datos y la imagen de Freqtrade no
se tocan. Una vez que usás `/actualizar`, no hagas `git pull` en la Pi (los archivos ya no coinciden con git);
si alguna vez hace falta: `git -C ~/trading/user_data/freqtrade-es fetch && git -C ~/trading/user_data/freqtrade-es reset --hard origin/main`.

Para volver al inglés: borrar la línea `entrypoint` y `docker compose up -d`.
