NEXT = {"S0": ("S0", "S1"), "S1": ("S2", "S1"), "S2": ("S0", "S3"), "S3": ("S2", "S1")}

state, out = "S0", ""
for bit in "1011011":
    out += "1" if state == "S3" and bit == "1" else "0"
    state = NEXT[state][int(bit)]
print("input  1011011")
print("output", out)
