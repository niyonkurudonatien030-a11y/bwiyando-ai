echo "Muraho!"
total=0
for n in 1 2 3 4 5; do
  square=$((n * n))
  echo "$square"
  total=$((total + square))
done
echo "Sum: $total"
