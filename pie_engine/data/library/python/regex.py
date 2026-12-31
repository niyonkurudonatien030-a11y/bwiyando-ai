import re

text = "Write to aline@example.com or eric@example.org."
print(re.findall(r"[\w.+-]+@[\w-]+\.[a-z]+", text))
