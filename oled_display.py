from machine import Pin, I2C
import ssd1306


class OledDisplay:
    def __init__(self, sda, scl, width=128, height=64):
        i2c = I2C(sda=Pin(sda), scl=Pin(scl))
        self.width = width
        self.oled = ssd1306.SSD1306_I2C(width, height, i2c)
        

    def show_status(self, mode_label, temp, hum, light, vent, curtain, alarm_text):
        o = self.oled
        o.fill(0)     # colore scritte default: 1 (bianco)
        # intestazione: nome a sinistra, modalita'/ALARM a destra
        o.text("SERRA", 0, 0)
        o.text(mode_label, self.width - 8 * len(mode_label), 0)
        o.hline(0, 10, self.width, 1)    # linea bianca
        
        # dati ambientali e stato dispositivi
        if temp is None:
            o.text("TEMP: --", 0, 16)     # dimensione riga 8px
        else:
            o.text("TEMP: {:.1f} C".format(temp), 0, 16)
        if hum is None:
            o.text("UMID: --", 0, 24)
        else:
            o.text("UMID: {:.0f} %".format(hum), 0, 24)
            
        o.text("LUCE: {:.0f} %".format(light), 0, 32)
        o.text("VENT: " + vent, 0, 40)
        o.text("TENDA: " + curtain, 0, 48)
        
        # riga di stato / causa dell'allarme
        if alarm_text:
            o.text("ALLARME: " + alarm_text, 0, 56)
        else:
            o.text("SISTEMA OK", 0, 56)
        o.show()
