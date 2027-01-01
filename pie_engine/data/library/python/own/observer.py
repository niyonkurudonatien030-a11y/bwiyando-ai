class Sensor:
    def __init__(self):
        self.watchers = []

    def subscribe(self, watcher):
        self.watchers.append(watcher)

    def read(self, value):
        for watcher in self.watchers:
            watcher(value)


log = []
sensor = Sensor()
sensor.subscribe(lambda v: print(f"Display: {v} C"))
sensor.subscribe(log.append)
sensor.read(24)
sensor.read(31)
print("Logged:", log)
