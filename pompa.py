"""
Controllo pompa sommergibile brushless 12V (4.2W, 240L/H) con ESP32 + RELE' + MicroPython.

COLLEGAMENTI

    Modulo relè:  VCC -> 5V (o 3.3V, dipende dal modulo)   GND -> GND ESP32
                  IN  -> GPIO ESP32 (es. 26)

    Circuito pompa (contatti del relè, usa COM e NO = normalmente aperto):
        Alimentatore 12V (+) -> COM relè
        NO relè              -> Pompa (+, filo rosso)
        Pompa (-, filo nero) -> Alimentatore 12V (-)

    Bottone: un capo al GPIO (es. 27), l'altro a GND (si usa il pull-up interno).

NOTE
 - La maggior parte dei moduli relè e' ATTIVA BASSA (IN a livello basso = relè eccitato):
   e' il default di questa classe (attivo_alto=False). Se il tuo si comporta al contrario,
   metti attivo_alto=True.
 - Se il modulo relè richiede 5V sull'ingresso e con 3.3V non scatta, usa un modulo
   con optoaccoppiatore alimentato a 5V (di solito i 3.3V dell'ESP32 bastano comunque).
 - Un diodo di protezione (1N4007/SS14) in antiparallelo sulla pompa e' consigliato:
   catodo (lato con la striscia) sul +12V, anodo sul -.
 - I relè meccanici hanno un numero limitato di commutazioni: la classe impone un
   tempo minimo tra due accensioni per evitare di far "ballare" il relè.
 - Non far girare la pompa a secco: c'e' un timeout di sicurezza (max_secondi).
"""

from machine import Pin
import time


class PompaIrrigazione:
    def __init__(self, pin_rele, pin_bottone=None, attivo_alto=False,
                 max_secondi=300, antirimbalzo_ms=50, pausa_min_ms=500):
        """
        pin_rele       : GPIO collegato all'ingresso IN del modulo relè
        pin_bottone    : GPIO del bottone verso GND (opzionale)
        attivo_alto    : True se il livello alto sul pin attiva il relè
                         (False per i classici moduli relè attivi bassi)
        max_secondi    : limite di sicurezza per qualsiasi accensione continua
        antirimbalzo_ms: debounce del bottone
        pausa_min_ms   : tempo minimo tra uno spegnimento e la riaccensione successiva
        """
        self._attivo_alto = attivo_alto
        self._livello_off = 0 if attivo_alto else 1
        self._livello_on = 1 - self._livello_off

        # Il valore iniziale e' gia' "spento" per evitare scatti del relè all'avvio
        self._rele = Pin(pin_rele, Pin.OUT, value=self._livello_off)
        self._acceso = False

        self._max_ms = int(max_secondi * 1000)
        self._inizio_ms = 0
        self._pausa_min_ms = pausa_min_ms
        self._fine_ms = time.ticks_add(time.ticks_ms(), -pausa_min_ms)

        # irrigazione temporizzata
        self._scadenza_ms = None

        # bottone
        self._bottone = None
        self._debounce_ms = antirimbalzo_ms
        self._stato_bottone = False
        self._ultimo_cambio_ms = 0
        self._bottone_attivo = False  # pompa accesa a causa del bottone

        if pin_bottone is not None:
            self._bottone = Pin(pin_bottone, Pin.IN, Pin.PULL_UP)

    # ------------------------------------------------------------------
    # Controllo di base
    # ------------------------------------------------------------------
    def accendi(self):
        """Accende la pompa. Resta accesa fino a spegni() o al timeout di sicurezza
        (il timeout richiede che aggiorna() venga chiamata nel loop)."""
        if self._acceso:
            return True
        ora = time.ticks_ms()
        if time.ticks_diff(ora, self._fine_ms) < self._pausa_min_ms:
            return False  # troppo presto dall'ultimo spegnimento
        self._rele.value(self._livello_on)
        self._acceso = True
        self._inizio_ms = ora
        return True

    def spegni(self):
        self._rele.value(self._livello_off)
        if self._acceso:
            self._fine_ms = time.ticks_ms()
        self._acceso = False
        self._scadenza_ms = None
        self._bottone_attivo = False

    @property
    def acceso(self):
        return self._acceso

    # ------------------------------------------------------------------
    # Irrigazione temporizzata
    # ------------------------------------------------------------------
    def irriga(self, secondi):
        """Irrigazione NON bloccante: accende ora e si spegne dopo 'secondi'.
        Richiede di chiamare aggiorna() nel loop principale."""
        secondi = min(secondi, self._max_ms / 1000)
        if self.accendi():
            self._scadenza_ms = time.ticks_add(time.ticks_ms(), int(secondi * 1000))
            return True
        return False

    # ------------------------------------------------------------------
    # Irrigazione manuale con bottone
    # ------------------------------------------------------------------
    def _bottone_premuto(self):
        """Lettura con antirimbalzo. True se il bottone e' premuto."""
        letto = self._bottone.value() == 0  # premuto = GND
        ora = time.ticks_ms()
        if letto != self._stato_bottone:
            if time.ticks_diff(ora, self._ultimo_cambio_ms) >= self._debounce_ms:
                self._stato_bottone = letto
                self._ultimo_cambio_ms = ora
        return self._stato_bottone

    # ------------------------------------------------------------------
    # Da chiamare spesso nel loop principale
    # ------------------------------------------------------------------
    def aggiorna(self):
        """Gestisce: scadenza irrigazione temporizzata, bottone, timeout di sicurezza.
        Chiamala di continuo nel while True (ogni 10-50 ms va benissimo)."""
        ora = time.ticks_ms()

        # 1) bottone: pompa accesa solo finche' e' premuto
        if self._bottone is not None:
            premuto = self._bottone_premuto()
            if premuto and not self._acceso:
                if self.accendi():
                    self._bottone_attivo = True
            elif not premuto and self._bottone_attivo:
                self.spegni()

        # 2) fine irrigazione temporizzata
        if self._scadenza_ms is not None and time.ticks_diff(ora, self._scadenza_ms) >= 0:
            self.spegni()

        # 3) timeout di sicurezza (anti funzionamento a secco)
        if self._acceso and time.ticks_diff(ora, self._inizio_ms) >= self._max_ms:
            self.spegni()
"""
    def irriga_bloccante(self, secondi):
        secondi = min(secondi, self._max_ms / 1000)
        if not self.accendi():
            time.sleep_ms(self._pausa_min_ms)
            self.accendi()
        try:
            time.sleep_ms(int(secondi * 1000))
        finally:
            self.spegni()

    def ferma(self):
        
        self.spegni()
        """

"""
# Esempio d'uso

if __name__ == "__main__":
    pompa = PompaIrrigazione(pin_rele=26, pin_bottone=27, attivo_alto=False,
                             max_secondi=120)

    # Irrigazione temporizzata di 10 secondi (non bloccante)
    pompa.irriga(10)

    # Nel loop: il bottone (GPIO27) fa girare la pompa finche' lo tieni premuto,
    # mentre la temporizzata si spegne da sola dopo 10 s.
    while True:
        pompa.aggiorna()
        time.sleep_ms(20)
"""