from machine import Pin, ADC


class Photoresistor:
    def __init__(self, pin):
        self.adc = ADC(Pin(pin))
        self.adc.atten(ADC.ATTN_11DB)     # range 0 - 3.3 V

    def read(self):
        return self.adc.read()

    def read_percent(self):
        """Luminosita' da 0 a 100 %."""
        return self.read() * 100 / 4095
