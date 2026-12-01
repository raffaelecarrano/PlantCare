from machine import Pin
from time import ticks_ms, ticks_diff
import time


class Button:
    def __init__(self, pin, debounce_ms=50, min_press_ms=200, long_press_ms=3000):
        self.pin = Pin(pin, Pin.IN, Pin.PULL_DOWN)
        self.debounce_ms = debounce_ms
        self.min_press_ms = min_press_ms
        self.long_press_ms = long_press_ms

        self.last_on = time.ticks_ms()
        self.last_state = 0
        self.press_start = None

        self.pressione = False
        self.pressione_lunga = False


    def update(self):
        now = time.ticks_ms()

        valore_attuale = self.pin.value()

        if valore_attuale != self.last_state and time.ticks_diff(now, self.last_on) > self.debounce_ms:
            self.last_on = now
            self.last_state = valore_attuale

            if valore_attuale == 1:
                self.press_start = now
            elif self.press_start is not None:
                durata = time.ticks_diff(now, self.press_start)
                self.press_start = None
                
                if durata >= self.long_press_ms:
                    self.pressione_lunga = True
                elif durata > self.min_press_ms:
                    self.pressione = True

    def press(self):
        """Restituisce True una sola volta se c'e' stata una pressione breve."""
        if self.pressione:
            self.pressione = False
            return True
        return False


    def long_press(self):
        """Restituisce True una sola volta se c'e' stata una pressione lunga."""
        if self.pressione_lunga:
            self.pressione_lunga = False
            return True
        return False