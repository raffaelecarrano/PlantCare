from machine import Pin
from time import ticks_ms, ticks_diff


class LedRGB:
    def __init__(self, pin_r, pin_g, pin_b):
        self.r = Pin(pin_r, Pin.OUT)
        self.g = Pin(pin_g, Pin.OUT)
        self.b = Pin(pin_b, Pin.OUT)

        self.blink_ms = 0
        self.last_toggle = ticks_ms()
        self.off()

    def on(self, r, g, b):
        self.blink_ms = 0
        self.r.value(1 if r else 0)
        self.g.value(1 if g else 0)
        self.b.value(1 if b else 0)

    def off(self):
        self.blink_ms = 0
        self.r.value(0)
        self.g.value(0)
        self.b.value(0)
        

    def blink(self, r, g, b, period_ms=300):
        self.blink_ms = period_ms
        now = ticks_ms()
        
        if ticks_diff(now, self.last_toggle) >= self.blink_ms:
            self.last_toggle = now
            
            if self.r.value() or self.g.value() or self.b.value():
                self.r.value(0)
                self.g.value(0)
                self.b.value(0)
            else:
                self.r.value(1 if r else 0)
                self.g.value(1 if g else 0)
                self.b.value(1 if b else 0)