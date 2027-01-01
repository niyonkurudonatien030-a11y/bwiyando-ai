class OldSensor:
    def read_fahrenheit(self):
        return 77.0

class CelsiusAdapter:
    def __init__(self, old):
        self.old = old
    def read(self):
        return (self.old.read_fahrenheit() - 32) * 5 / 9

class Logged:
    def __init__(self, sensor):
        self.sensor, self.log = sensor, []
    def read(self):
        value = self.sensor.read()
        self.log.append(value)
        return value

s = Logged(CelsiusAdapter(OldSensor()))
print(s.read())
print(s.log)
