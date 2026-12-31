const button = document.querySelector("#hello");
const output = document.querySelector("#output");
let clicks = 0;

button.addEventListener("click", () => {
  clicks += 1;
  output.textContent = `Clicked ${clicks} times`;
});
