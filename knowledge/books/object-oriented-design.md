# Object-oriented analysis and design
Notes written for Bwiyando AI. Further reading: Dathan and Ramnath, Object-Oriented Analysis, Design and Implementation (Springer).

## Analysis: from a problem to classes
Write use cases first: who does what, the normal steps, and what can go wrong. Nouns that have data or rules become candidate classes; verbs become operations. Drop nouns that are only attributes (a title) or outside the system. Give each class one clear responsibility, and keep a rule in the class that owns the data it checks. A CRC card lists a class, its responsibilities and its collaborators.

## Relationships and UML
Association: one object knows another. Aggregation: a whole holds parts that can live alone (team and players). Composition: the parts die with the whole (house and rooms). Inheritance: "is a kind of". Dependency: uses for a moment. Class diagrams show structure; sequence diagrams show the messages of one use case in time order; state diagrams show how one object changes state.

## Encapsulation, inheritance, polymorphism
Encapsulation hides data behind methods so rules cannot be bypassed. Polymorphism lets one call work on different classes. Prefer composition to inheritance: inherit only when the child can be used everywhere the parent can.

## SOLID principles
Single responsibility: one reason to change. Open/closed: add behaviour by adding classes, not editing working ones. Liskov substitution: a subclass keeps the parent's promises. Interface segregation: small interfaces. Dependency inversion: depend on abstractions, and pass collaborators in.

## Design patterns and when to use them
Factory: choose which class to build from data. Singleton: one shared object (use rarely; it makes testing harder). Observer: tell many objects when one changes. Strategy: swap an algorithm. Adapter: make an old interface fit a new one. Facade: one simple door to a complex part. Decorator: add behaviour around an object. Command: turn an action into an object, for undo. State: behaviour depends on state. Iterator: walk a collection without knowing its insides. MVC: keep data, screen and input handling apart.

## Testing and refactoring
Test each class through its public methods, including the failure cases. Refactor in small steps with tests passing: rename, extract a method, move a method to the data it uses, replace a long if chain with polymorphism.

## From a problem statement to classes
1. Write the use cases: who does what, and what happens when it goes wrong.
2. Underline the nouns (candidate classes) and verbs (candidate methods).
3. Drop nouns that are only values (a name, a price) and make them attributes.
4. Give each class one responsibility, and put the method where the data it needs already is.
5. Walk one use case through the objects (a sequence diagram). Missing methods show up here.
Example for a library: Library, Member, Book, Loan. The due date belongs to Loan, not to Book or Member.

## SOLID principles with a warning sign for each
- Single responsibility: one reason to change. Warning sign: a class that saves, prints and calculates.
- Open/closed: add behaviour by adding a class. Warning sign: a growing if/elif on a type name.
- Liskov substitution: a subclass works wherever the parent is expected. Warning sign: a method that raises "not supported".
- Interface segregation: small interfaces. Warning sign: classes with empty methods.
- Dependency inversion: depend on an abstraction passed in. Warning sign: a class that creates its own database.

## Inheritance or composition
Use inheritance only for a true "is a" relation whose whole interface stays valid. Use composition ("has a") when behaviour can change at run time or when you only want to reuse code. A Car has an Engine; an ElectricCar does not need a new Car hierarchy for a new engine.

## Choosing a design pattern
- Many objects must react to one change: Observer.
- Swap an algorithm: Strategy.
- Create objects by name: Factory.
- Old interface does not fit new code: Adapter.
- Add features in layers: Decorator.
- Undo, queue or log actions: Command.
- Treat one item and a group alike (files and folders): Composite.
- Same steps, different details: Template method.
- Behaviour depends on a mode: State.
Do not add a pattern until the plain code has the problem the pattern solves.
