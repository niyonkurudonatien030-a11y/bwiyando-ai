void main() {
  var total = 0;
  print('Muraho!');
  for (var n = 1; n <= 5; n++) {
    final square = n * n;
    print(square);
    total += square;
  }
  print('Sum: $total');
}
