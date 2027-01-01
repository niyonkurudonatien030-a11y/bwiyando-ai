from collections import Counter

text = "the drum calls and the hills answer the drum"
print(Counter(text.split()).most_common(2))
print("vowels:", sum(c in "aeiou" for c in text))
print(sorted("listen") == sorted("silent"))
print(" ".join(w.capitalize() for w in text.split()[:3]))
