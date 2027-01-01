from collections import deque


def balanced(text):
    stack, pairs = [], {")": "(", "]": "[", "}": "{"}
    for ch in text:
        if ch in "([{":
            stack.append(ch)
        elif ch in pairs and (not stack or stack.pop() != pairs[ch]):
            return False
    return not stack


print(balanced("a[(b+c)*2]"), balanced("(]"))
queue = deque(["Aline", "Eric"])
queue.append("Keza")
while queue:
    print("serving", queue.popleft())
