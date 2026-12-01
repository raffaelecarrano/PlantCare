import dht
from machine import Pin
from time import ticks_ms, ticks_diff


class DHT22Sensor:
    def __init__(self, pin, interval_ms=2500):
        self.sensor = dht.DHT22(Pin(pin))
        self.interval_ms = interval_ms
        self.last = ticks_ms()
        self.temperature = None
        self.humidity = None

    def update(self):
        """Misura solo se è passato l'intervallo. Ritorna True se c'e' una nuova misura valida."""
        now = ticks_ms()
        if ticks_diff(now, self.last) < self.interval_ms:
            return
        
        self.last = now
        
        try:
            self.sensor.measure()  # Inizializza nuova misura
            self.temperature = self.sensor.temperature()
            self.humidity = self.sensor.humidity()
            return True
        except Exception:
            return False
        
        
