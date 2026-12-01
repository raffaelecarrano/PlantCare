from machine import Pin
from time import ticks_ms, ticks_diff


class Buzzer:
    def __init__(self, pin):
        self.pin = Pin(pin, Pin.OUT)
        self.pin.value(0)

        self.active = False
        self.start_ms = None
        self.duration_ms = 0


    def beep(self, duration_ms=150):
        now = ticks_ms()
        
        self.duration_ms = duration_ms
        self.start_ms = now
        self.active = True
        self.pin.value(1)


    def off(self):
        self.active = False
        self.start_ms = None
        self.pin.value(0)


    def update(self):
        if not self.active or self.start_ms is None:
            return
        
        now = ticks_ms()
        
        if ticks_diff(now, self.start_ms) >= self.duration_ms:
            self.off()