"""TendenciaRSI: comprar retrocesos dentro de una tendencia alcista (velas de 1 hora).

Idea, en criollo:
1. Solo compra si el mercado viene SUBIENDO: el precio está arriba de su media de 200 horas y la media de 50 arriba
   de la de 200. Si viene cayendo, no compra (fue lo que más le dolió a la estrategia de ejemplo en oct/nov).
2. Dentro de esa suba, espera un RETROCESO: que el RSI baje de 40 y vuelva a subir. Es comprar "en una bajadita"
   de algo que viene subiendo, no perseguir el precio.
3. Vende si:
   - llega al objetivo de ganancia (10% enseguida; 5% después de 1 día; 2% después de 2 días),
   - el stop móvil la protege: cuando gana 3%, acompaña la suba y vende si retrocede 1.5% desde el máximo,
   - el stop loss corta la pérdida en -5% (antes era -10%: una pérdida se comía 5 ganancias),
   - el RSI pasa 75 (sobrecompra) o el precio rompe hacia abajo la media de 200 (se terminó la tendencia).
4. Protecciones: espera 2 horas antes de volver a operar el mismo par; si salta el stop loss 2 veces en un día,
   pausa todo 1 día; si la caída de la cuenta pasa 8% en 3 días, pausa 1 día.

Nada de esto garantiza ganancias: hay que probarlo con backtests en distintos períodos y en simulación.
"""
from pandas import DataFrame

import talib.abstract as ta
from freqtrade.strategy import IStrategy
from technical import qtpylib


class TendenciaRSI(IStrategy):
    INTERFACE_VERSION = 3
    can_short = False                     # solo compra (spot): nunca vende en corto
    timeframe = "1h"
    startup_candle_count = 210            # necesita 200 velas para la media de 200
    process_only_new_candles = True

    # Objetivo de ganancia según cuántos minutos lleva abierta la operación
    minimal_roi = {"0": 0.10, "1440": 0.05, "2880": 0.02}
    stoploss = -0.05

    # Stop móvil: se activa al ganar 3% y vende si retrocede 1.5% desde el máximo
    trailing_stop = True
    trailing_stop_positive = 0.015
    trailing_stop_positive_offset = 0.03
    trailing_only_offset_is_reached = True

    use_exit_signal = True
    exit_profit_only = False

    # Parámetros de la estrategia (para cambiarlos fácil)
    rsi_compra = 40
    rsi_venta = 75
    usar_fin_tendencia = True     # vender si el precio cae debajo de la media de 200
    margen_fin = 0.0              # ...pero recién cuando cae este % por debajo (0.02 = 2%)
    margen_entrada = 0.0          # comprar solo si el precio está este % arriba de la media de 200

    @property
    def protections(self):
        return [
            {"method": "CooldownPeriod", "stop_duration_candles": 2},
            {"method": "StoplossGuard", "lookback_period_candles": 24, "trade_limit": 2,
             "stop_duration_candles": 24, "only_per_pair": False},
            {"method": "MaxDrawdown", "calculation_mode": "equity", "lookback_period_candles": 72,
             "trade_limit": 6, "stop_duration_candles": 24, "max_allowed_drawdown": 0.08},
        ]

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["ema50"] = ta.EMA(dataframe, timeperiod=50)
        dataframe["ema200"] = ta.EMA(dataframe, timeperiod=200)
        dataframe["rsi"] = ta.RSI(dataframe, timeperiod=14)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        tendencia_alcista = ((dataframe["close"] > dataframe["ema200"] * (1 + self.margen_entrada))
                             & (dataframe["ema50"] > dataframe["ema200"]))
        retroceso_terminado = qtpylib.crossed_above(dataframe["rsi"], self.rsi_compra)
        dataframe.loc[tendencia_alcista & retroceso_terminado & (dataframe["volume"] > 0),
                      ["enter_long", "enter_tag"]] = (1, "retroceso_en_tendencia")
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        sobrecompra = qtpylib.crossed_above(dataframe["rsi"], self.rsi_venta)
        dataframe.loc[sobrecompra & (dataframe["volume"] > 0), ["exit_long", "exit_tag"]] = (1, "rsi_sobrecompra")
        if self.usar_fin_tendencia:
            fin_tendencia = qtpylib.crossed_below(dataframe["close"], dataframe["ema200"] * (1 - self.margen_fin))
            dataframe.loc[fin_tendencia & (dataframe["volume"] > 0), ["exit_long", "exit_tag"]] = (1, "fin_de_tendencia")
        return dataframe


# Variantes para comparar en backtests (diagnóstico: "fin_de_tendencia" perdía en el 100% de los casos por falsas
# alarmas: el precio tocaba la media de 200 y volvía a subir).
class TendenciaRSI_SinFin(TendenciaRSI):
    """Sin la venta por fin de tendencia: la pérdida la limita el stop loss de -5%."""
    usar_fin_tendencia = False


class TendenciaRSI_Margen(TendenciaRSI):
    """Fin de tendencia solo si cae 2% debajo de la media de 200; compra solo si está 1% arriba."""
    margen_fin = 0.02
    margen_entrada = 0.01
