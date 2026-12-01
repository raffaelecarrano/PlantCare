from time import ticks_ms, ticks_diff
from machine import Pin


class US:
    def __init__(self, trig_pin, echo_pin, empty_cm=20.0, full_cm=4.0, interval_ms=1000, timeout_ms=30):
        self.trig = Pin(trig_pin, Pin.OUT)
        self.echo = Pin(echo_pin, Pin.IN)
        self.trig.value(0)
        self.empty_cm = float(empty_cm)
        self.full_cm = float(full_cm)
        self.interval_ms = int(interval_ms)
        self.timeout_ms = int(timeout_ms)
        self.last_ms = None
        self.state = "IDLE"
        self.step_ms = None
        self.echo_start_ms = None
        self.distance_cm = None
        self.level_pct = None
        self.valid = False

    def reset_cycle(self, valid=False):
        self.trig.value(0)
        self.state = "IDLE"
        self.step_ms = None
        self.echo_start_ms = None
        self.valid = valid

    def to_pct(self, dist):
        span = self.empty_cm - self.full_cm
        if span <= 0:
            return 0.0
        
        pct = ((self.empty_cm - dist) / span) * 100.0
        if pct < 0.0:
            return 0.0
        if pct > 100.0:
            return 100.0
        return round(pct, 1)



    def read(self):
        now = ticks_ms()

        # "IDLE": sensore a riposo in attesa del prossimo ciclo di misura.
        if self.state == "IDLE":
            self.trig.value(0)
            self.trig.value(1)
            self.step_ms = now
            self.state = "TRIG_HIGH"
            
        # "TRIG_HIGH": impulso di trigger attivo; attende che trascorra il tempo minimo prima di abbassarlo.
        elif self.state == "TRIG_HIGH":
            if ticks_diff(now, self.step_ms) >= 1:
                self.trig.value(0)
                self.step_ms = now
                self.state = "WAIT_ECHO_START"
                
        # "WAIT_ECHO_START": trigger inviato; attende che ECHO vada a 1 (inizio dell'eco) o scada il timeout.
        elif self.state == "WAIT_ECHO_START":
            if self.echo.value() == 1:
                self.echo_start_ms = now
                self.state = "WAIT_ECHO_END"
            elif ticks_diff(now, self.step_ms) >= self.timeout_ms:
                self.valid = False
                self.reset_cycle(False)
                
        # "WAIT_ECHO_END": eco iniziato; attende che ECHO torni a 0 per calcolare la durata, o scada il timeout.
        elif self.state == "WAIT_ECHO_END":
            if self.echo.value() == 0:
                dur_ms = ticks_diff(now, self.echo_start_ms)
                dist = (dur_ms * 34.3) / 2.0
                if dist >= 2 and dist <= 400.0:
                    self.distance_cm = round(dist, 2)
                    self.level_pct = self.to_pct(self.distance_cm)
                    self.reset_cycle(True)
                else:
                    self.reset_cycle(False)
                    
            elif ticks_diff(now, self.step_ms) >= self.timeout_ms:
                self.reset_cycle(False)

        return self.distance_cm, self.level_pct



    def update(self):
        now = ticks_ms()
        if self.state != "IDLE":
            self.read()
        elif self.last_ms is None or ticks_diff(now, self.last_ms) >= self.interval_ms:
            self.last_ms = now
            self.read()
            
        return self.level_pct