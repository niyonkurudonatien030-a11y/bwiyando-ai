class Add:
    def __init__(self, items, value):
        self.items, self.value = items, value
    def do(self):
        self.items.append(self.value)
    def undo(self):
        self.items.pop()

class File:
    def __init__(self, size):
        self.size = size
    def total(self):
        return self.size

class Folder:
    def __init__(self, *children):
        self.children = children
    def total(self):
        return sum(c.total() for c in self.children)

items, history = [], []
for word in ("one", "two", "three"):
    command = Add(items, word)
    command.do()
    history.append(command)
history.pop().undo()
print(items)
print(Folder(File(3), Folder(File(4), File(5))).total())
