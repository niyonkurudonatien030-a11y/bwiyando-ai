echo "Muraho!"
let total = 0
for n in range(1, 5)
  let square = n * n
  echo square
  let total += square
endfor
echo "Sum: " . total
