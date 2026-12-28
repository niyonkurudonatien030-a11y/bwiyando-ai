say "Muraho!";
my @squares = (1..5).map({ $_ ** 2 });
.say for @squares;
say "Sum: ", @squares.sum;
