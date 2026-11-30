"""TendenciaDiaria: seguir la tendencia larga con velas diarias (estar adentro en las subas, afuera en las bajas).

Idea, en criollo:
- COMPRA cuando el precio está arriba de la media rápida y la media rápida está arriba de la media de filtro
  (tendencia alcista confirmada).
- VENDE cuando el precio cierra debajo de la media rápida (la tendencia se debilitó).
- No tiene objetivo de ganancia: se queda adentro mientras dure la suba. Solo un stop de emergencia de -25%
  por si hay un desplome brusco.
- Pensada para usar TODA la billetera repartida entre las monedas (stake_amount "unlimited", 1 lugar por moneda),
  no 100 USDT sueltos: la estrategia anterior casi nunca tenía plata invertida y no aprovechaba las subas.

Tres variantes definidas ANTES de mirar resultados (no se ajustan después):
- TendenciaDiaria_Rapida:     media rápida 20 días, filtro 50 días   (reacciona antes, más falsas alarmas)
- TendenciaDiaria_Intermedia: media rápida 30 días, filtro 100 días
- TendenciaDiaria_Clasica:    media rápida 50 días, filtro 200 días  (llega tarde, menos falsas alarmas)
Se elige una con 2024 y 2025, y se confirma UNA vez en 2026.
"""
from pandas import DataFrame

import talib.abstract as ta
from freqtrade.strategy import IStrategy


class TendenciaDiaria(IStrategy):
    INTERFACE_VERSION = 3
    can_short = False
    timeframe = "1d"
    process_only_new_candles = True

    media_rapida = 50
    media_filtro = 200
    startup_candle_count = 210

    minimal_roi = {"0": 100}          # sin objetivo de ganancia: vende solo por señal o por el stop de emergencia
    stoploss = -0.25
    trailing_stop = False
    use_exit_signal = True
    exit_profit_only = False

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["media_rapida"] = ta.SMA(dataframe, timeperiod=self.media_rapida)
        dataframe["media_filtro"] = ta.SMA(dataframe, timeperiod=self.media_filtro)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        tendencia = ((dataframe["close"] > dataframe["media_rapida"])
                     & (dataframe["media_rapida"] > dataframe["media_filtro"]))
        dataframe.loc[tendencia & (dataframe["volume"] > 0), ["enter_long", "enter_tag"]] = (1, "tendencia_alcista")
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        debajo = dataframe["close"] < dataframe["media_rapida"]
        dataframe.loc[debajo & (dataframe["volume"] > 0), ["exit_long", "exit_tag"]] = (1, "debajo_de_la_media")
        return dataframe


class TendenciaDiaria_Rapida(TendenciaDiaria):
    media_rapida = 20
    media_filtro = 50
    startup_candle_count = 60


class TendenciaDiaria_Intermedia(TendenciaDiaria):
    media_rapida = 30
    media_filtro = 100
    startup_candle_count = 110


class TendenciaDiaria_Clasica(TendenciaDiaria):
    media_rapida = 50
    media_filtro = 200
    startup_candle_count = 210
