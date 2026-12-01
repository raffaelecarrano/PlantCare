from machine import Pin
from time import ticks_ms, ticks_diff, ticks_add


class Pompa:
    def __init__(self, pin_rele, attivo_alto=False, durata_auto_s=5, attesa_min_s=60, max_durata_s=30, portata_lh=240):
        self.livello_off = 0 if attivo_alto else 1
        self.livello_on = 1 - self.livello_off
        self.rele = Pin(pin_rele, Pin.OUT, value=self.livello_off)

        self.durata_auto_s = durata_auto_s     # durata irrigazione automatica
        self.attesa_min_s = attesa_min_s       # attesa minima tra le irrigazioni
        self.max_durata_s = max_durata_s       # limite massimo di tempo per singola irrgazione
        self.portata_lh = portata_lh           # litri/h per stimare quantità acqua 

        self.acceso = False
        self.inizio_ms = 0                     # inizio irrigazione
        self.scadenza_ms = None                # istante in cui l'irrigazione deve terminare
        self.ultima_fine_ms = None             

        self.ultimi_litri = 0.0
        self.totale_litri = 0.0
        self.numero_irrigazioni = 0
       
       
    def sta_irrigando(self):
        return self.acceso
    
    
    def attesa_rimanente_s(self):
        if self.acceso or self.ultima_fine_ms is None:
            return 0
        trascorsi = ticks_diff(ticks_ms(), self.ultima_fine_ms) // 1000
        return max(0, self.attesa_min_s - trascorsi)
    

    def irriga(self, secondi=None, ignora_attesa=False):
        if self.acceso:
            return
        if not ignora_attesa and self.attesa_rimanente_s() > 0:
            return

        durata = self.durata_auto_s if secondi is None else secondi
        durata = min(max(1, durata), self.max_durata_s)

        self.rele.value(self.livello_on)
        self.acceso = True
        self.inizio_ms = ticks_ms()
        self.scadenza_ms = ticks_add(self.inizio_ms, int(durata * 1000))
        


    def avvia_manuale(self, ignora_attesa=True):
        if self.acceso:
            return
        if not ignora_attesa and self.attesa_rimanente_s() > 0:
            return

        self.rele.value(self.livello_on)
        self.acceso = True
        self.inizio_ms = ticks_ms()
        self.scadenza_ms = None
        
    

    def ferma(self):
        now = ticks_ms()
        self.rele.value(self.livello_off)

        if self.acceso:
            durata_s = ticks_diff(now, self.inizio_ms) / 1000
            litri = durata_s * self.portata_lh / 3600
            self.ultimi_litri = litri
            self.totale_litri += litri
            self.numero_irrigazioni += 1
            self.ultima_fine_ms = now

        self.acceso = False
        self.scadenza_ms = None
        
        
    def aggiorna(self):
        now = ticks_ms()

        if self.acceso:
            if self.scadenza_ms is not None and ticks_diff(now, self.scadenza_ms) >= 0:
                self.ferma()
            elif ticks_diff(now, self.inizio_ms) >= self.max_durata_s * 1000:
                self.ferma()
                
        elif self.ultima_fine_ms is not None:
            if ticks_diff(now, self.ultima_fine_ms) >= self.attesa_min_s * 1000:
                self.ultima_fine_ms = None
                
                
                
    def statistiche_acqua(self):
        return {
            "ultimi_litri": round(self.ultimi_litri, 3),
            "totale_litri": round(self.totale_litri, 3),
            "numero_irrigazioni": self.numero_irrigazioni,
        }