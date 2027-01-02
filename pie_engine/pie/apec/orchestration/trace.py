"""The record of what APEC did. Every line is something that happened, never something planned."""
import time


class Trace:
    def __init__(self, keep=True):
        self.events = []
        self.started = time.monotonic()
        self.keep = keep

    def add(self, stage, message, data=None):
        if not self.keep:
            return None
        event = {"stage": stage, "message": message, "ms": int((time.monotonic() - self.started) * 1000)}
        if data:
            event["data"] = data
        self.events.append(event)
        return event

    def as_list(self):
        return list(self.events)

    def text(self):
        return "\n".join(f"{i}. [{e['stage']}] {e['message']}  ({e['ms']} ms)" for i, e in enumerate(self.events, 1))
