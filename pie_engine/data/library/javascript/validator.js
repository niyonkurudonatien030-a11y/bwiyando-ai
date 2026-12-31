function validate({ name, email, password }) {
  const errors = {};
  if (!name || !name.trim()) errors.name = "Name is required";
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email || "")) errors.email = "Enter a valid email";
  if (!password || password.length < 8) errors.password = "Use at least 8 characters";
  return errors;
}

// In a page: form.addEventListener("submit", (e) => { e.preventDefault(); ... })
console.log(Object.keys(validate({ name: "", email: "a@b", password: "123" })));
console.log(Object.keys(validate({ name: "Aline", email: "a@b.rw", password: "long-enough" })));
