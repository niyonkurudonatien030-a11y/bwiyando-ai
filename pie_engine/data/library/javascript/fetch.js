async function loadUser(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

loadUser("data:application/json,%7B%22name%22%3A%22Aline%22%7D")
  .then((user) => console.log(user.name))
  .catch((error) => console.error(error.message));
