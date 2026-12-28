console.log("Muraho!");
let total = 0;
for (let n = 1; n <= 5; n++) {
  const square = n * n;
  console.log(square);
  total += square;
}
console.log(`Sum: ${total}`);
