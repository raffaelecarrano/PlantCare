import time
import ubinascii
import machine
import network
import esp
import gc
import framebuf
from oled_display import OledDisplay
from umqttsimple import MQTTClient

try:
    esp.osdebug(0)
except Exception:
    pass

gc.collect()

# ==============================================================================
# IMPOSTAZIONI WI-FI E MQTT
# ==============================================================================
ssid = 'vincenzo'
password = 'vincenzowifi'

mqtt_server = 'broker.hivemq.com'

client_id = ubinascii.hexlify(machine.unique_id())

#Topic a cui l'esp si iscrive
topic_pump = b'plantcare/comando/pompa'
topic_mode = b'plantcare/comando/mode'
topic_night = b'plantcare/comando/notte'
topic_set_duration = b'plantcare/comando/setduration'
topic_set_humidity = b'plantcare/comando/sethumidity'

#Topic su cui l'esp pubblica
topic_telemetry = b'plantcare/stato'
topic_ir = b'plantcare/ir'
topic_stats = b'plantcare/stats'

# ==============================================================================
# LOGO E MESSAGGI DI AVVIO SU OLED
# ==============================================================================
LOGO_W = 128
LOGO_H = 64
LOGO_BYTES = bytearray(LOGO_W * LOGO_H // 8)

oled_boot = None
try:
    oled_boot = OledDisplay(sda_pin=21, scl_pin=22)
    oled_boot.draw_logo(LOGO_BYTES, w=LOGO_W, h=LOGO_H, fmt=framebuf.MONO_HLSB, delay_ms=1000)
except Exception as e:
    print("Errore init/logo OLED boot:", e)
    oled_boot = None

# ==============================================================================
# 1. CONNESSIONE WI-FI
# ==============================================================================
print("Tentativo di connessione wifi...")
if oled_boot is not None:
    try:
        oled_boot.show_boot_status(["Tentativo di", "connessione", "wifi..."])
    except Exception as e:
        print("Errore OLED Wi-Fi:", e)

station = network.WLAN(network.STA_IF)
station.active(True)

if not station.isconnected():
    station.connect(ssid, password)
    timeout_s = 10
    start_t = time.time()
    while not station.isconnected() and (time.time() - start_t) < timeout_s:
        time.sleep(0.4)

# ==============================================================================
# 2. SE WI-FI OK -> TENTATIVO MQTT, ALTRIMENTI AVVIO MAIN
# ==============================================================================
mqtt_client = None
mqtt_connected = False

if station.isconnected():
    print("Wi-Fi connesso:", station.ifconfig())
    print("Tentativo di connessione mqtt...")
    if oled_boot is not None:
        try:
            oled_boot.show_boot_status(["Wi-Fi connesso!", "Connessione", "MQTT..."])
        except Exception as e:
            print("Errore OLED MQTT:", e)

    try:
        mqtt_client = MQTTClient(client_id, mqtt_server)
        mqtt_client.connect()
        mqtt_client.subscribe(topic_night)
        mqtt_client.subscribe(topic_mode)
        mqtt_client.subscribe(topic_pump)
        mqtt_client.subscribe(topic_set_duration)
        mqtt_client.subscribe(topic_set_humidity)
        mqtt_connected = True
        print("MQTT connesso!")
        if oled_boot is not None:
            oled_boot.show_boot_status(["Wi-Fi OK", "MQTT connesso!", "Avvio..."], delay_ms=700)
    except Exception as e:
        print("Errore connessione MQTT al boot:", e)
        if mqtt_client is not None:
            try:
                mqtt_client.disconnect()
            except Exception:
                pass
        mqtt_client = None
        mqtt_connected = False
        if oled_boot is not None:
            oled_boot.show_boot_status(["Wi-Fi OK", "MQTT non disp.", "Avvio..."], delay_ms=700)
else:
    print("Wi-Fi non connesso al boot -> avvio main")
    if oled_boot is not None:
        try:
            oled_boot.show_boot_status(["Wi-Fi non disp.", "Avvio..."], delay_ms=700)
        except Exception as e:
            print("Errore OLED no-Wi-Fi:", e)

# Libera l'istanza temporanea dell'OLED prima di avviare main.py
try:
    del oled_boot
except NameError:
    pass
gc.collect()