use strict;
use warnings;

print "Muraho!\n";
my $total = 0;
for my $n (1 .. 5) {
    my $square = $n * $n;
    print "$square\n";
    $total += $square;
}
print "Sum: $total\n";
