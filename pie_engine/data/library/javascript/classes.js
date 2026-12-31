class Counter {
  #value = 0;
  add(step) {
    if (!Number.isFinite(step)) throw new TypeError("step must be a number");
    this.#value += step;
    return this.#value;
  }
}

const counter = new Counter();
console.log(counter.add(2));
try {
  counter.add("x");
} catch (error) {
  console.log(error.message);
}
