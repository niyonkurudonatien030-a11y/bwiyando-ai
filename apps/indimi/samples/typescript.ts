function square(n: number): number {
  return n * n;
}

console.log("Muraho!");
let total: number = 0;
for (let n = 1; n <= 5; n++) {
  console.log(square(n));
  total += square(n);
}
console.log(`Sum: ${total}`);
