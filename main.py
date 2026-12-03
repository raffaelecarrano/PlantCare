from time import ticks_ms, ticks_diff
from us import HCSR04
from ir import IR
from button import Button
from dht22_sensor import DHT22Sensor
from led_rgb import LedRGB
from photoresistor import Photoresistor
from soil_moisture import SoilMoistureSensor
from buzzer import Buzzer
from pompa import Pompa
from oled_display import OledDisplay


# ==============================================================================
# CONFIGURAZIONE E COSTANTI LOCALI
# ==============================================================================
OFFLINE = True

PIN_US_TRIG = 5
PIN_US_ECHO = 18
PIN_IR = 27
PIN_BTN_1 = 32          # breve: schermata OLED | lunga: reset
PIN_BTN_2 = 33          # breve: AUTO/MANUAL    | lunga: pompa in MANUAL
PIN_DHT = 4
PIN_LED_R = 25
PIN_LED_G = 26
PIN_LED_B = 14
PIN_LDR = 34
PIN_SOIL = 35
PIN_BUZZER = 12
PIN_POMPA_RELE = 16
PIN_OLED_SDA = 21
PIN_OLED_SCL = 22

INTERVAL_US_MS = 1500
INTERVAL_REPORT_MS = 2000
INTERVAL_OLED_MS = 1000
NIGHT_LIGHT_MAX_PCT = 15.0     # luminosita' massima per considerare modalita' notte
SOIL_DRY_THRESHOLD = 35.0      # sotto questa soglia il terreno chiede acqua in AUTO
WATER_MIN_LEVEL_PCT = 15.0     # livello minimo acqua nel serbatoio
AUTO_IRRIGATE_SECONDS = 3
WAIT_AFTER_WATER_MS = 15000    # pausa dopo l'irrigazione prima di rivalutare lo stato
OLED_SCREENS_COUNT = 6


# ==============================================================================
# INIZIALIZZAZIONE
# ==============================================================================

us = HCSR04(PIN_US_TRIG, PIN_US_ECHO)
ir = IR(PIN_IR, hold_ms=10000)
btn1 = Button(PIN_BTN_1)
btn2 = Button(PIN_BTN_2)
dht_sensor = DHT22Sensor(PIN_DHT, interval_ms=2500)
led = LedRGB(PIN_LED_R, PIN_LED_G, PIN_LED_B)
ldr = Photoresistor(PIN_LDR)
soil = SoilMoistureSensor(PIN_SOIL, dry_value=3200, wet_value=1200, interval_ms=5000)
buzzer = Buzzer(PIN_BUZZER)
pompa = Pompa(PIN_POMPA_RELE, attivo_alto=False, durata_auto_s=AUTO_IRRIGATE_SECONDS, attesa_min_s=60, max_durata_s=30, portata_lh=240)
oled = OledDisplay(PIN_OLED_SDA, PIN_OLED_SCL)


# ==============================================================================
# VARIABILI DI STATO
# ==============================================================================
mode = "AUTO"
night_mode = False
oled_screen = 0
water_pct = None
last_us_ms = None
last_water_ms = None
last_oled_ms = None
last_report_ms = None


# ==============================================================================
# FUNZIONI DI SUPPORTO (SENSORE US, BOTTONI, IRRIGAZIONE, FEEDBACK, REPORT)
# ==============================================================================

def update_water_level(now):
    global water_pct, last_us_ms
    if last_us_ms is None or ticks_diff(now, last_us_ms) >= INTERVAL_US_MS:
        last_us_ms = now
        lettura = us.level_pct()
        if lettura is not None:
            water_pct = lettura


def handle_buttons(now):
    global mode, oled_screen, last_water_ms

    if btn1.long_press():
        pompa.ferma()
        mode = "AUTO"
        oled_screen = 0
        last_water_ms = None
        if not night_mode:
            buzzer.beep(500)
        print("[BTN1] Reset locale eseguito")

    elif btn1.press():
        oled_screen = (oled_screen + 1) % OLED_SCREENS_COUNT
        print("[BTN1] Schermata OLED:", oled_screen)

    if btn2.press():
        if mode == "AUTO":
            mode = "MANUAL"
        else:
            pompa.ferma()
            mode = "AUTO"
        if not night_mode:
            buzzer.beep(100)
        print("[BTN2] Modalita':", mode)

    if btn2.long_press() and mode == "MANUAL":
        if pompa.sta_irrigando():
            pompa.ferma()
            
        elif water_pct is not None and water_pct > WATER_MIN_LEVEL_PCT:
            if pompa.attesa_rimanente_s() == 0:
                pompa.avvia_manuale()
                last_water_ms = now
                print("[PUMP] Avvio MANUALE")
            else:
                print("[PUMP] In attesa:", pompa.attesa_rimanente_s(), "s")
        else:
            print("[PUMP] Bloccata: livello acqua troppo basso")


def handle_irrigation(soil_pct, now):
    global last_water_ms

    if pompa.sta_irrigando() and water_pct is not None and water_pct <= WATER_MIN_LEVEL_PCT:
        pompa.ferma()
        print("[PUMP] Stop sicurezza: serbatoio basso")

    elif mode == "AUTO" and not pompa.sta_irrigando():
        in_wait = last_water_ms is not None and ticks_diff(now, last_water_ms) < WAIT_AFTER_WATER_MS
        water_ok = water_pct is None or water_pct > WATER_MIN_LEVEL_PCT

        if not in_wait and soil_pct < SOIL_DRY_THRESHOLD and water_ok:
            if pompa.attesa_rimanente_s() == 0:
                pompa.irriga(AUTO_IRRIGATE_SECONDS)
                last_water_ms = now
                print("[AUTO] Irrigazione avviata per", AUTO_IRRIGATE_SECONDS, "s")
            else:
                print("[AUTO] In attesa:", pompa.attesa_rimanente_s(), "s")



def update_feedback(soil_pct):
    if water_pct is not None and water_pct <= WATER_MIN_LEVEL_PCT:
        led.blink(1, 0, 0, period_ms=400)
    elif pompa.sta_irrigando():
        led.on(0, 0, 1)
    elif soil_pct < SOIL_DRY_THRESHOLD:
        led.on(1, 1, 0)
    else:
        led.on(0, 1, 0)



def update_oled(ir_active, soil_pct, light_pct, water_pct, now):
    global last_oled_ms

    if not ir_active:
        oled.oled.fill(0)
        oled.oled.show()
    elif last_oled_ms is None or ticks_diff(now, last_oled_ms) >= INTERVAL_OLED_MS:
        last_oled_ms = now

        # 1. Schermata errore
        if water_pct is not None and water_pct <= WATER_MIN_LEVEL_PCT:
            oled.set_error("ACQUA BASSA")
        elif soil_pct < SOIL_DRY_THRESHOLD:
            oled.set_error("SUOLO SECCO")
        else:
            oled.set_error("Nessun Errore")

        # 2. Determinazione stato piantina per screen 0
        in_wait = (
            last_water_ms is not None
            and ticks_diff(now, last_water_ms) < WAIT_AFTER_WATER_MS
        )

        if night_mode:
            plant_state = "SLEEPING"
        elif pompa.sta_irrigando():
            plant_state = "DRINKING"
        elif in_wait:
            plant_state = "HAPPY"
        elif soil_pct < SOIL_DRY_THRESHOLD:
            plant_state = "THIRSTY"
        else:
            plant_state = "HAPPY"

        # 3. Render OLED
        water_ok = water_pct is None or water_pct > WATER_MIN_LEVEL_PCT

        oled.render(
            screen_id=oled_screen,
            plant_state=plant_state,
            wifi_ok=not OFFLINE,
            mqtt_ok=False,  # Cambialo quando colleghi il broker MQTT
            is_night=night_mode,
            water_ok=water_ok,
            is_auto=(mode == "AUTO"),
            temp=dht_sensor.temperature,
            hum=dht_sensor.humidity,
            soil_pct=soil_pct,
            light_pct=light_pct,
            water_pct=water_pct,
        )


def report_status(soil_pct, light_pct, now):
    global last_report_ms
    if last_report_ms is None or ticks_diff(now, last_report_ms) >= INTERVAL_REPORT_MS:
        last_report_ms = now
        stats = pompa.statistiche_acqua()
        print(
            "[report] mode={} pump={} soil={:.1f}% water={} light={:.1f}% stats={}".format(
                mode,
                "ON" if pompa.sta_irrigando() else "OFF",
                soil_pct,
                "--" if water_pct is None else "{:.1f}%".format(water_pct),
                light_pct,
                stats,
            )
        )


# ==============================================================================
# LOOP PRINCIPALE
# ==============================================================================

while True:
    now = ticks_ms()

    pompa.aggiorna()
    update_water_level(now)
    handle_buttons(now)

    soil_pct = soil.read_pct()
    light_pct = ldr.read_pct()
    night_mode = light_pct <= NIGHT_LIGHT_MAX_PCT
    ir_active = ir.is_active()

    handle_irrigation(soil_pct, now)
    update_feedback(soil_pct)
    update_oled(ir_active, soil_pct, light_pct, now)
    report_status(soil_pct, light_pct, now)