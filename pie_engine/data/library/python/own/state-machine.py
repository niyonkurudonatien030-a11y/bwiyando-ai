MOVES = {("red", "timer"): "green", ("green", "timer"): "yellow", ("yellow", "timer"): "red",
         ("green", "button"): "yellow"}

state = "red"
for event in ["timer", "button", "timer", "button"]:
    state = MOVES.get((state, event), state)
    print(event, "->", state)
