import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

# A wave that travels to the right. Close the figure to stop.
x = np.linspace(0, 4 * np.pi, 200)
figure, axes = plt.subplots(figsize=(5, 3))
line, = axes.plot(x, np.sin(x), color="green", linewidth=3)
axes.set(title="Travelling wave", ylim=(-1.3, 1.3))


def update(frame):
    line.set_ydata(np.sin(x - frame / 5))
    return line,


animation = FuncAnimation(figure, update, interval=100, cache_frame_data=False)
plt.show()
