import turtle

pen = turtle.Turtle()
pen.speed(0)
pen.width(2)

colours = ["red", "orange", "gold", "green", "blue"]
for step in range(60):
    pen.color(colours[step % 5])
    pen.forward(step * 3)
    pen.left(91)

turtle.done()
