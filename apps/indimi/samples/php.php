<?php
echo "Muraho!\n";
$total = 0;
for ($n = 1; $n <= 5; $n++) {
    $square = $n * $n;
    echo $square, "\n";
    $total += $square;
}
echo "Sum: $total\n";
