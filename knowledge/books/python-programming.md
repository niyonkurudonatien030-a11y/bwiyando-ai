# Python programming
Notes written for Bwiyando AI.

## Core ideas
Types: int, float, str, bool, list (changeable, ordered), tuple (fixed), dict (key to value), set (unique). Indentation makes blocks. Use for over a collection, while for a condition. Functions take arguments and return values; never use a list or dict as a default argument (use None). Comprehensions build collections: [x*x for x in data if x > 0]. Use "with open(...)" so files close.

## Errors and debugging
Read the last line of a traceback first: it names the error; the lines above say where. NameError: misspelt or not yet defined. TypeError: wrong kind of value. IndexError and KeyError: missing position or key. Catch only the errors you can handle. Print or assert the values just before the failing line.

## Organising programs
Put reusable code in functions and modules and start with "if __name__ == '__main__':". Use classes when data and rules belong together. Test with small known answers, including empty and wrong input.

## Safe input: how to check what a user types
Wrap the conversion in try and except ValueError, and ask again in a loop. Check the range after converting. Never run eval on user input.

## Choosing a data structure
List: ordered, changeable, fast at the end. Tuple: fixed record. Set: unique items, fast membership. Dict: look up by key. collections.deque: fast at both ends. heapq: always take the smallest. collections.Counter: count things.

## Functions and comprehensions
A function should do one thing and return a value instead of printing it, so it can be tested. Never use a list or dict as a default argument; use None and create it inside. A comprehension builds a list, set or dict in one line: [x * x for x in nums if x % 2 == 0].

## Files and errors
Open files with "with" so they close themselves, and give encoding="utf-8". Catch the specific error you expect (FileNotFoundError, KeyError), not a bare except. Use raise to reject bad values early.

## How to find a bug
Read the last line of the traceback, then the line it points to. Make the smallest input that fails. Print or assert the values just before the failure. Change one thing at a time, then run the old tests again.

## How fast is the algorithm
Looking through a list once is O(n). A loop inside a loop is O(n^2). Sorting is O(n log n). Binary search on sorted data is O(log n). Looking up a dict or set is O(1) on average.
