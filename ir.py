from machine import Pin
from time import ticks_ms, ticks_diff


class IR:
    def __init__(self, pin, hold_ms=10000):
        self.pin = Pin(pin, Pin.IN)
        self.hold_ms = hold_ms
        self.detected = False
        self.last_seen = None

    def is_detected(self):
        return self.pin.value() == 0

    def update(self):
        now = ticks_ms()

        if self.is_detected():
            self.last_seen = now
            self.detected = True
            return True

        if self.detected and self.last_seen is not None:
            if ticks_diff(now, self.last_seen) >= self.hold_ms:
                self.detected = False

        return self.detected