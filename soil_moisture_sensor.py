import time
from machine import ADC, Pin


class SoilMoistureSensor:
    """
    Gestisce un sensore di umidita del suolo resistivo (con uscita analogica AO)
    collegato a un pin ADC dell'ESP32.

    Logica del sensore resistivo:
    - Terreno asciutto -> resistenza alta -> tensione/valore ADC piu alto
    - Terreno bagnato -> resistenza piu bassa -> tensione/valore ADC piu basso
    """
    def __init__(self, pin, dry_value=3200, wet_value=1200, interval_ms=10000):
        self.adc = ADC(Pin(pin))
        self.adc.atten(ADC.ATTN_11DB)  # Range ~0-3.3V su ESP32

        self.dry_value = dry_value
        self.wet_value = wet_value
        self.interval_ms = interval_ms

        self.humidity = 0.0
        self.last_read = time.ticks_ms()

    def read_raw(self):
        return self.adc.read()

    def read_moisture(self):
        now = time.ticks_ms()

        if time.ticks_diff(now, self.last_read) >= self.interval_ms:
            self.last_read = now
            raw = self.adc.read()
            span = self.dry_value - self.wet_value
            
            # Converte raw in percentuale (0-100%) lungo l'intervallo [wet_value, dry_value]:
            # se raw == dry_value -> 0%; se raw == wet_value -> 100%
            if span == 0:
                pct = 0.0
            else:
                pct = (self.dry_value - raw) * 100.0 / span
                pct = max(0.0, min(100.0, pct))
                
            self.humidity = round(pct, 1)

        return self.humidity