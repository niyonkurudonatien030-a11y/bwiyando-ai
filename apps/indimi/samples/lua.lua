print("Muraho!")
local total = 0
for n = 1, 5 do
  local square = n * n
  print(square)
  total = total + square
end
print("Sum: " .. total)
