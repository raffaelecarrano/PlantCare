"""
Classe Pompa per progetto Plant Care (ESP32 + relè + pompa sommergibile 12V brushless).

Responsabilità della classe (e SOLO queste):
 - comandare il relè
 - far rispettare i limiti di sicurezza: durata massima e attesa minima tra irrigazioni
 - stimare l'acqua erogata

NON legge sensori e NON gestisce pulsanti o modalità auto/manuale:
queste decisioni spettano al Controller / main, che chiama avvia(), irriga(), ferma().

Va chiamata aggiorna() a ogni giro del loop principale.

COLLEGAMENTI
    Modulo relè:  VCC -> 5V   GND -> GND ESP32   IN -> GPIO (es. 26)
    Contatti:     +12V -> COM,  NO -> pompa (+),  pompa (-) -> -12V
    Diodo 1N4007 in antiparallelo sulla pompa (striscia sul +12V).
    Moduli relè tipici: ATTIVI BASSI (attivo_alto=False).
"""

from machine import Pin
import time


class Pompa:
    # motivi di arresto (leggibili da ultimo_stop)
    STOP_MANUALE = "manuale"
    STOP_TIMER = "timer"
    STOP_TIMEOUT = "timeout"

    def __init__(self, pin_rele, attivo_alto=False,
                 max_irrigazione_s=60, attesa_min_s=3600,
                 portata_lh=240, pausa_rele_ms=500):
        """
        pin_rele          : GPIO collegato a IN del modulo relè
        attivo_alto       : True se il livello alto attiva il relè
        max_irrigazione_s : durata massima di UNA irrigazione (sicurezza)
        attesa_min_s      : tempo minimo tra la fine di un'irrigazione e l'inizio
                            della successiva (anti-allagamento, impostabile da app)
        portata_lh        : portata stimata in litri/ora (calibrala sul tuo impianto!)
        pausa_rele_ms     : pausa minima tra due commutazioni (protezione relè)
        """
        self._livello_off = 0 if attivo_alto else 1
        self._livello_on = 1 - self._livello_off
        # parte già nello stato "spento" per evitare scatti all'avvio
        self._rele = Pin(pin_rele, Pin.OUT, value=self._livello_off)

        self._max_irrigazione_s = max_irrigazione_s
        self._attesa_min_s = attesa_min_s
        self._portata_lh = portata_lh
        self._pausa_rele_ms = pausa_rele_ms

        self._acceso = False
        self._inizio_ms = 0
        self._scadenza_ms = None          # None = nessun timer (es. avvio manuale)
        self._ultima_fine_ms = None       # None = nessuna irrigazione recente
        self._ultima_commutazione_ms = time.ticks_add(time.ticks_ms(), -pausa_rele_ms)

        # statistiche
        self.ultimo_errore = None         # motivo dell'ultimo rifiuto di avvio
        self.ultimo_stop = None           # motivo dell'ultimo arresto
        self.ultima_durata_s = 0.0
        self.ultimi_litri = 0.0
        self.totale_secondi = 0.0
        self.totale_litri = 0.0
        self.numero_irrigazioni = 0

    # ------------------------------------------------------------------
    # Configurazione a runtime (es. da app via MQTT)
    # ------------------------------------------------------------------
    def imposta_attesa_min(self, secondi):
        self._attesa_min_s = max(0, int(secondi))

    def imposta_max_irrigazione(self, secondi):
        self._max_irrigazione_s = max(1, int(secondi))

    def imposta_portata(self, litri_ora):
        self._portata_lh = max(0.0, float(litri_ora))

    def applica_config(self, cfg):
        """Applica un dict (es. letto dal file config o dal JSON MQTT).
        Chiavi riconosciute: attesa_min_s, max_irrigazione_s, portata_lh."""
        if "attesa_min_s" in cfg:
            self.imposta_attesa_min(cfg["attesa_min_s"])
        if "max_irrigazione_s" in cfg:
            self.imposta_max_irrigazione(cfg["max_irrigazione_s"])
        if "portata_lh" in cfg:
            self.imposta_portata(cfg["portata_lh"])

    @property
    def attesa_min_s(self):
        return self._attesa_min_s

    @property
    def max_irrigazione_s(self):
        return self._max_irrigazione_s

    # ------------------------------------------------------------------
    # Stato
    # ------------------------------------------------------------------
    @property
    def acceso(self):
        return self._acceso

    @property
    def secondi_attesa_rimanenti(self):
        """Secondi che mancano prima di poter irrigare di nuovo (0 = subito)."""
        if self._acceso or self._ultima_fine_ms is None:
            return 0
        trascorsi = time.ticks_diff(time.ticks_ms(), self._ultima_fine_ms) // 1000
        return max(0, self._attesa_min_s - trascorsi)

    @property
    def puo_irrigare(self):
        return (not self._acceso) and self.secondi_attesa_rimanenti == 0

    @property
    def secondi_in_corso(self):
        """Da quanti secondi sta girando (0 se spenta)."""
        if not self._acceso:
            return 0.0
        return time.ticks_diff(time.ticks_ms(), self._inizio_ms) / 1000

    @property
    def litri_in_corso(self):
        return self._litri(self.secondi_in_corso)

    def _litri(self, secondi):
        return secondi * self._portata_lh / 3600

    # ------------------------------------------------------------------
    # Comandi
    # ------------------------------------------------------------------
    def _puo_avviare(self, ignora_attesa):
        if self._acceso:
            self.ultimo_errore = "gia_accesa"
            return False
        if time.ticks_diff(time.ticks_ms(), self._ultima_commutazione_ms) < self._pausa_rele_ms:
            self.ultimo_errore = "pausa_rele"
            return False
        if not ignora_attesa and self.secondi_attesa_rimanenti > 0:
            self.ultimo_errore = "attesa_minima"
            return False
        self.ultimo_errore = None
        return True

    def _accendi_rele(self):
        ora = time.ticks_ms()
        self._rele.value(self._livello_on)
        self._acceso = True
        self._inizio_ms = ora
        self._ultima_commutazione_ms = ora

    def irriga(self, secondi, ignora_attesa=False):
        """Irrigazione temporizzata NON bloccante (la durata è limitata a
        max_irrigazione_s). Ritorna True se è partita, False se rifiutata
        (vedi ultimo_errore: 'gia_accesa', 'attesa_minima', 'pausa_rele')."""
        if not self._puo_avviare(ignora_attesa):
            return False
        secondi = min(secondi, self._max_irrigazione_s)
        self._accendi_rele()
        self._scadenza_ms = time.ticks_add(self._inizio_ms, int(secondi * 1000))
        return True

    def avvia(self, ignora_attesa=False):
        """Avvio senza durata prefissata (es. pulsante tenuto premuto in manuale).
        Va fermata con ferma(); in ogni caso si spegne dopo max_irrigazione_s."""
        if not self._puo_avviare(ignora_attesa):
            return False
        self._accendi_rele()
        self._scadenza_ms = None
        return True

    def ferma(self):
        """Arresto manuale, sempre permesso."""
        self._spegni(self.STOP_MANUALE)

    def _spegni(self, motivo):
        ora = time.ticks_ms()
        self._rele.value(self._livello_off)
        if self._acceso:
            durata = time.ticks_diff(ora, self._inizio_ms) / 1000
            litri = self._litri(durata)
            self.ultima_durata_s = durata
            self.ultimi_litri = litri
            self.totale_secondi += durata
            self.totale_litri += litri
            self.numero_irrigazioni += 1
            self._ultima_fine_ms = ora
            self._ultima_commutazione_ms = ora
            self.ultimo_stop = motivo
        self._acceso = False
        self._scadenza_ms = None

    # ------------------------------------------------------------------
    # Da chiamare a OGNI giro del loop principale
    # ------------------------------------------------------------------
    def aggiorna(self):
        ora = time.ticks_ms()

        if self._acceso:
            # fine timer
            if self._scadenza_ms is not None and time.ticks_diff(ora, self._scadenza_ms) >= 0:
                self._spegni(self.STOP_TIMER)
            # timeout di sicurezza (anti funzionamento a secco / allagamento)
            elif time.ticks_diff(ora, self._inizio_ms) >= self._max_irrigazione_s * 1000:
                self._spegni(self.STOP_TIMEOUT)
        elif self._ultima_fine_ms is not None:
            # attesa trascorsa: azzero il riferimento, così ticks_ms()
            # non va in overflow dopo molti giorni di inattività
            if time.ticks_diff(ora, self._ultima_fine_ms) >= self._attesa_min_s * 1000:
                self._ultima_fine_ms = None

    # ------------------------------------------------------------------
    # Dati pronti per MQTT / OLED
    # ------------------------------------------------------------------
    def stato(self):
        return {
            "acceso": self._acceso,
            "attesa_rimanente_s": self.secondi_attesa_rimanenti,
            "ultima_durata_s": round(self.ultima_durata_s, 1),
            "ultimi_litri": round(self.ultimi_litri, 3),
            "totale_litri": round(self.totale_litri + self.litri_in_corso, 3),
            "irrigazioni": self.numero_irrigazioni,
        }


# ----------------------------------------------------------------------
# Esempio / test
# ----------------------------------------------------------------------
if __name__ == "__main__":
    pompa = Pompa(pin_rele=26, attivo_alto=False,
                  max_irrigazione_s=30, attesa_min_s=60)

    print("Parte?", pompa.irriga(5), pompa.ultimo_errore)

    inizio = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), inizio) < 15000:
        pompa.aggiorna()
        time.sleep_ms(20)

    print(pompa.stato())
    print("Seconda irrigazione subito?", pompa.irriga(5), pompa.ultimo_errore)
    pompa.ferma()