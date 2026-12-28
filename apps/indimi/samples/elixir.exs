IO.puts("Muraho!")
squares = for n <- 1..5, do: n * n
Enum.each(squares, &IO.puts/1)
IO.puts("Sum: #{Enum.sum(squares)}")
