const wait = (ms, value) => new Promise((resolve) => setTimeout(() => resolve(value), ms));

async function main() {
  const [a, b] = await Promise.all([wait(20, "first"), wait(10, "second")]);
  console.log(a, b);
}

main();
