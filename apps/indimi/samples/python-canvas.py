from tkinter import *

# Drag with the mouse or a finger to draw. The ball moves by itself.
root = Tk()
root.title("Canvas")

canvas = Canvas(root, width=300, height=260, bg="white")
canvas.pack(padx=8, pady=8)
canvas.create_rectangle(10, 200, 290, 250, fill="#1e8449", outline="")
canvas.create_text(150, 225, text="Draw here", fill="white", font=("Arial", 14, "bold"))
ball = canvas.create_oval(20, 20, 50, 50, fill="orange", outline="red", width=3)

last = None
speed = [3, 2]


def press(event):
    global last
    last = (event.x, event.y)


def drag(event):
    global last
    canvas.create_line(*last, event.x, event.y, width=3, fill="blue", capstyle=ROUND, tags="ink")
    last = (event.x, event.y)


def move_ball():
    canvas.move(ball, *speed)
    x1, y1, x2, y2 = canvas.coords(ball)
    if x1 < 0 or x2 > 300:
        speed[0] = -speed[0]
    if y1 < 0 or y2 > 200:
        speed[1] = -speed[1]
    root.after(30, move_ball)


canvas.bind("<Button-1>", press)
canvas.bind("<B1-Motion>", drag)
Button(root, text="Clear drawing", command=lambda: canvas.delete("ink")).pack(pady=(0, 8))

move_ball()
root.mainloop()
