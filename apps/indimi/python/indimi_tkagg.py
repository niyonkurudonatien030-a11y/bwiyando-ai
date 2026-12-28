"""Puts matplotlib charts inside tkinter windows (FigureCanvasTkAgg)."""

import tkinter

import indimi_mpl
from indimi_mpl import FigureCanvas, FigureManager, show  # noqa: F401  (for matplotlib)


class FigureCanvasTkAgg(FigureCanvas):
    manager_class = FigureManager

    def __init__(self, figure=None, master=None):
        super().__init__(figure)
        self._image = tkinter.PhotoImage()
        self._label = tkinter.Label(master, image=self._image, borderwidth=0)

    def draw(self):
        super().draw()
        width, height = self.get_width_height()
        self._image._size = (width, height)
        if not getattr(self, "_busy", False):
            self._busy = True       # saving the picture draws it once more
            try:
                self._image._send(indimi_mpl.picture(self.figure))
            finally:
                self._busy = False

    def draw_idle(self, *args, **kwargs):
        self.draw()

    def get_tk_widget(self):
        return self._label


class NavigationToolbar2Tk(tkinter.Frame):
    """An empty bar: zoom and pan are not available in Indimi."""

    def __init__(self, canvas, window=None, *, pack_toolbar=True):
        super().__init__(window)
        if pack_toolbar:
            self.pack(side="bottom", fill="x")

    def update(self):
        pass


FigureCanvasTk, NavigationToolbar2TkAgg = FigureCanvasTkAgg, NavigationToolbar2Tk
