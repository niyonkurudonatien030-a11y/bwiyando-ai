class Node:
    def __init__(self, key):
        self.key, self.left, self.right = key, None, None


def insert(root, key):
    if root is None:
        return Node(key)
    side = "left" if key < root.key else "right"
    setattr(root, side, insert(getattr(root, side), key))
    return root


def walk(root):
    if root:
        yield from walk(root.left)
        yield root.key
        yield from walk(root.right)


def height(root):
    return 0 if root is None else 1 + max(height(root.left), height(root.right))


root = None
for key in [50, 30, 70, 20, 40, 60]:
    root = insert(root, key)
print(list(walk(root)), height(root))
