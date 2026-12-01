from config import Config
from pompa import Pompa
import json, time

cfg = Config("config.json")

pompa = Pompa(pin_rele=26, attivo_alto=False,
              max_irrigazione_s=cfg["max_irrigazione_s"],
              attesa_min_s=cfg["attesa_min_s"],
              portata_lh=cfg["portata_lh"])

modalita = cfg["modalita"]          # sopravvive ai riavvii

def applica_modifiche(modificate):
    """Gira quando una config cambia, da qualunque fonte."""
    global modalita
    pompa.applica_config(modificate)    # ignora le chiavi che non la riguardano
    if "modalita" in modificate:
        modalita = modificate["modalita"]
    # se serve: aggiorna anche soglie, fascia notte, ecc.

# --- MQTT: arrivo di un comando di configurazione ---
def on_mqtt(topic, msg):
    if topic == b"plantcare/cmd/config":
        try:
            nuovi = json.loads(msg)
        except ValueError:
            return
        modificate, errori = cfg.imposta(nuovi)
        if modificate:
            applica_modifiche(modificate)
        # conferma all'app: valori effettivi + eventuali rifiuti
        mqtt.publish(b"plantcare/stato/config",
                     json.dumps({"config": cfg.pubblica(), "errori": errori}),
                     retain=True)

# --- bottone 2, pressione breve: cambio auto/manual ---
def cambia_modalita():
    nuova = "manual" if modalita == "auto" else "auto"
    modificate, _ = cfg.imposta({"modalita": nuova})
    applica_modifiche(modificate)

# --- loop principale ---
try:
    while True:
        pompa.aggiorna()
        # ... sensori, display, pulsanti, mqtt.check_msg() ...
        cfg.salva_se_necessario()       # <-- non dimenticarla
        time.sleep_ms(10)
finally:
    cfg.salva()                         # salva le modifiche in sospeso
    pompa.ferma()