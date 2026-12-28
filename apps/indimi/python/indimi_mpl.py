"""A matplotlib backend that shows figures as windows in Indimi."""

import base64
import io

from matplotlib import _api  # noqa: F401  (fails early if matplotlib is broken)
from matplotlib._pylab_helpers import Gcf
from matplotlib.backend_bases import FigureManagerBase, TimerBase
from matplotlib.backends.backend_agg import FigureCanvasAgg

import indimi_loop as loop

_running_timers = set()
_open = {}


def picture(figure):
    data = io.BytesIO()
    figure.savefig(data, format="png", dpi=figure.dpi,
                   facecolor=figure.get_facecolor())
    return "data:image/png;base64," + base64.b64encode(data.getvalue()).decode()


class TimerIndimi(TimerBase):
    _number = None

    def _timer_start(self):
        self._timer_stop()
        _running_timers.add(self)
        self._number = loop.after(self.interval, self._fire)

    def _timer_stop(self):
        _running_timers.discard(self)
        if self._number is not None:
            loop.cancel(self._number)
            self._number = None

    def _fire(self):
        self._number = None
        self._on_timer()
        if self.callbacks and not self.single_shot and self in _running_timers:
            self._number = loop.after(self.interval, self._fire)
        else:
            _running_timers.discard(self)


class FigureManager(FigureManagerBase):
    _title = None

    def show(self):
        _open[self.num] = self
        loop.send("figure", self.num, self._title or f"Figure {self.num}",
                  picture(self.canvas.figure))
        loop.flush()

    def set_window_title(self, title):
        self._title = title

    def destroy(self):
        _open.pop(self.num, None)
        self.canvas.stop_event_loop()

    @classmethod
    def pyplot_show(cls, *, block=None):
        show(block=block)


class FigureCanvas(FigureCanvasAgg):
    manager_class = FigureManager
    supports_blit = False

    def draw_idle(self, *args, **kwargs):
        if self.manager and self.manager.num in _open:
            self.manager.show()

    def new_timer(self, interval=None, callbacks=None):
        return TimerIndimi(interval, callbacks=callbacks)

    def flush_events(self):
        loop.update()

    def start_event_loop(self, timeout=0):
        loop.sleep(timeout or 0.01)

    def stop_event_loop(self):
        pass


def close(number):
    """The visitor closed a figure window."""
    manager = _open.pop(number, None)
    if manager:
        manager.canvas.callbacks.process("close_event", None)
        Gcf.figs.pop(number, None)
    if not _open:
        for timer in list(_running_timers):
            timer.stop()


def show(*args, block=None, **kwargs):
    managers = Gcf.get_all_fig_managers()
    for manager in managers:
        manager.show()
        # Animations start when a figure is drawn for the first time.
        manager.canvas.callbacks.process("draw_event", _Drawn(manager.canvas))
    if block is not False:
        if _running_timers:
            loop.run(lambda: bool(_running_timers and _open))
        else:
            for manager in managers:
                Gcf.figs.pop(manager.num, None)


class _Drawn:
    name = "draw_event"

    def __init__(self, canvas):
        self.canvas = canvas
        self.renderer = canvas.get_renderer()
