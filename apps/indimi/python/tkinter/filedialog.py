"""Programs in Indimi cannot see the files on your device, so these explain why."""

from . import TclError


def _unavailable(*args, **options):
    raise TclError("File windows are not available in Indimi. Run this program on your computer.")


askopenfilename = askopenfilenames = asksaveasfilename = _unavailable
askopenfile = askopenfiles = asksaveasfile = askdirectory = _unavailable
