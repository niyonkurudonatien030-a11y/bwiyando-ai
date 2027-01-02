"""Request phrasings per APEC task family: the seed labels for the classifier and the eval set.

English rows are ready to use. Kinyarwanda and French rows are written for the shapes the engine
already knows (pie/builtin/natural.py), but a fluent speaker should read them before they are used to
train words — they are marked lang_draft, exactly the way your Kirundi lines are marked rn_draft.
"""

# family -> {"en": [...], "rw": [...], "fr": [...], "signals": [...], "language": default}
REQUESTS = {
    "marks_analysis": {
        "en": ["write a python program that calculates the average of five students marks and identifies those who passed",
               "read 40 marks and print the class average and how many students passed",
               "create a program that takes marks from the keyboard and says who passed and who failed",
               "a program to compute the average of 60 students and count passes out of them",
               "make a program that reports the average mark and the number of students below the pass mark",
               "read student marks and show the mean, the passed list and the failed list"],
        "rw": ["andika porogaramu ibara impuzandengo y'amanota y'abanyeshuri batanu ikerekana abatsinze",
               "kora porogaramu isoma amanota igaragaza impuzandengo n'abanyeshuri barengeje amanota yo gucika"],
        "fr": ["écris un programme qui calcule la moyenne de cinq notes et indique les élèves admis",
               "programme qui lit des notes et affiche la moyenne et le nombre de reçus"],
        "signals": ["average", "pass", "marks", "students"], "language": "python"},
    "average": {
        "en": ["write a program that calculates the average of five numbers",
               "find the mean of numbers typed by the user",
               "a program to compute an average of ten values",
               "read values and print their average only",
               "calculate the average mark without passing or failing"],
        "rw": ["andika porogaramu ibara impuzandengo y'imibare itanu",
               "kora program ihuza imibare ikayigaragaza mu mpuzandengo"],
        "fr": ["écris un programme qui calcule la moyenne de cinq nombres", "calculer la moyenne de valeurs saisies"],
        "signals": ["average", "mean"], "language": "python"},
    "statistics": {
        "en": ["write a program that finds the total, smallest, largest and average of five numbers",
               "read numbers and report count, sum, minimum, maximum and mean",
               "a statistics program: sum, min, max and average of a list of numbers"],
        "rw": ["kora porogaramu igaragaza igiteranyo, umubare muto, munini n'impuzandengo",
               "bara igiteranyo, inkecke n'impuzandengo y'imibare"],
        "fr": ["programme qui affiche la somme, le minimum, le maximum et la moyenne",
               "calculer le total, la plus petite et la plus grande valeur"],
        "signals": ["total", "sum", "smallest", "largest"], "language": "python"},
    "factorial": {
        "en": ["create a C program to calculate factorial", "write a program that computes n factorial",
               "a program to find the factorial of a number entered by the user",
               "recursive factorial program", "compute factorial using a loop"],
        "rw": ["andika porogaramu ibara faktoriye y'umubare", "kora program ya factorial mu rurimi rwa C"],
        "fr": ["écris un programme qui calcule la factorielle d'un nombre", "programme récursif de factorielle"],
        "signals": ["factorial"], "language": "c"},
    "fibonacci": {
        "en": ["write a program that prints the first 10 fibonacci numbers",
               "generate the fibonacci series up to n terms", "print the fibonacci sequence with a loop"],
        "rw": ["andika porogaramu itanga imibare ya fibonacci icumi ya mbere",
               "kora program yerekana urutonde rwa fibonacci"],
        "fr": ["affiche les dix premiers nombres de fibonacci", "programme qui génère la suite de fibonacci"],
        "signals": ["fibonacci"], "language": "python"},
    "primes": {
        "en": ["write a program that prints all prime numbers up to 100", "find prime numbers using the sieve",
               "a program that tells whether a number is prime", "list primes below n"],
        "rw": ["andika porogaramu itanga imibare y'umwimerere iri munsi ya ijana",
               "shaka imibare y'umwimerere"],
        "fr": ["affiche tous les nombres premiers jusqu'à 100", "programme pour trouver les nombres premiers"],
        "signals": ["prime"], "language": "python"},
    "number_checks": {
        "en": ["write a program to check whether a number is even or odd", "a program that checks if a number is a palindrome",
               "determine whether a number is a perfect number", "check if a number is armstrong"],
        "rw": ["andika program yerekana niba umubare ari pair cyangwa impair", "genzura niba umubare ari palindromu"],
        "fr": ["programme qui vérifie si un nombre est pair ou impair", "vérifier si un nombre est palindrome"],
        "signals": ["even", "odd", "palindrome", "perfect"], "language": "python"},
    "search_sort": {
        "en": ["write a program that sorts numbers and searches for a value with binary search",
               "sort a list using bubble sort and print the sorted list",
               "implement linear search and binary search on an array"],
        "rw": ["andika program itondeka imibare ikayishakamo umubare", "kora gahunda yo gushakisha no gutondeka"],
        "fr": ["programme de tri et de recherche binaire dans un tableau", "trier une liste avec le tri à bulles"],
        "signals": ["sort", "binary search", "bubble sort"], "language": "python"},
    "string_tools": {
        "en": ["write a program that counts the words in a string and reverses it",
               "count vowels and consonants in a text", "reverse a string and report its length"],
        "rw": ["andika program ibara amagambo mu nteruro ikayihindura ku rundi ruhande",
               "bara inyamajwi ziri mu nyuguti"],
        "fr": ["programme qui compte les mots d'une phrase et l'inverse", "compter les voyelles d'un texte"],
        "signals": ["string", "words", "reverse", "vowels"], "language": "python"},
    "matrix": {
        "en": ["write a program to add two matrices", "multiply two matrices and print the result",
               "find the transpose of a matrix", "compute the determinant of a 3x3 matrix"],
        "rw": ["andika program y'imibare igira matrix ebyiri", "kora matrix kubaka izindi"],
        "fr": ["programme qui additionne deux matrices", "calculer la transposée d'une matrice"],
        "signals": ["matrix", "transpose", "determinant"], "language": "python"},
    "number_base": {
        "en": ["convert a decimal number to binary, octal and hexadecimal",
               "write a program that changes base 10 into base 2", "number base conversion program in C"],
        "rw": ["hindura umubare uri ku ishuri rya cumi ujye ku wa kabiri", "kora program ihindura imibare mu buryo bwa hexadecimal"],
        "fr": ["convertis un nombre décimal en binaire, octal et hexadécimal", "programme de conversion de base"],
        "signals": ["binary", "hexadecimal", "base"], "language": "c"},
    "file_records": {
        "en": ["write a program that saves student records to a file and reads them back",
               "store contacts in a text file and list them", "read a csv file of marks and report the average",
               "a file handling program to write and read records"],
        "rw": ["andika amanota y'abanyeshuri mu idosiye uyasome nk'uko bari",
               "kora program ibika amakuru mu idosiye ikayagarura"],
        "fr": ["programme qui enregistre des fiches dans un fichier puis les relit",
               "sauvegarder des étudiants dans un fichier et les afficher"],
        "signals": ["file", "records", "save", "read"], "language": "python"},
    "oop_class": {
        "en": ["write a Student class with marks and an average method",
               "create a class BankAccount with deposit and withdraw methods",
               "define a class with constructor and methods in C++"],
        "rw": ["andika class y'umunyeshuri ifite amanota n'uburyo bwo kubara impuzandengo",
               "kora klaso y'umutungo wo kwa banki"],
        "fr": ["écris une classe Étudiant avec des notes et une méthode moyenne",
               "créer une classe avec constructeur et méthodes"],
        "signals": ["class", "object", "method"], "language": "python"},
    "database_crud": {
        "en": ["create a table of students, insert rows and select those who passed",
               "write SQL to join students and marks and list averages",
               "SQL script that creates a table and queries it"],
        "rw": ["kora ububiko bw'amakuru y'abanyeshuri wandikamo amanota uzayasesengura",
               "andika SQL ishyiraho imbonerahamwe ikayivangamo amakuru"],
        "fr": ["crée une table étudiants, insère des lignes et affiche les admis",
               "script SQL avec jointure entre étudiants et notes"],
        "signals": ["table", "insert", "select", "join"], "language": "sql"},
    "calculator": {
        "en": ["write a simple calculator program that adds, subtracts, multiplies and divides",
               "build a calculator that reads two numbers and an operator",
               "menu driven calculator in C"],
        "rw": ["andika program yo kubara yongeraho, ikuremo, ikube kandi igabanye",
               "kora calculatrice isoma imibare ibiri n'ikimenyetso"],
        "fr": ["écris une calculatrice qui additionne, soustrait, multiplie et divise",
               "programme calculatrice avec deux nombres et un opérateur"],
        "signals": ["calculator", "divide", "operator"], "language": "python"},
    "unit_converter": {
        "en": ["convert kilometres to miles in a program", "write a temperature converter from celsius to fahrenheit",
               "a program that converts kg to pounds"],
        "rw": ["hindura ibirometero ubije muri maili", "kora program ihindura uburemere bwa kilo ujye pa poundi"],
        "fr": ["convertis des kilomètres en miles", "programme de conversion de température"],
        "signals": ["kilometres", "miles", "celsius", "convert"], "language": "python"},
    "web_page": {
        "en": ["make a landing page called Kubara Circuits", "build a portfolio website for a student",
               "create a login form page with validation", "make a one page website for my school"],
        "rw": ["kora urubuga rw'ibanze rwa Kubara Circuits", "andika urubuga rw'iyandikisha ry'ishuri"],
        "fr": ["crée une page d'accueil pour Kubara Circuits", "faire une page de connexion avec validation"],
        "signals": ["page", "website", "form", "portfolio"], "language": "html"},
    "general": {
        "en": ["help me with a small program idea I have", "write something for me", "make a program about nothing special"],
        "rw": ["mfasha gahoro gahoro ku mwanya w'ikoranabuhanga", "andika ikintu gito kuri njye"],
        "fr": ["aide-moi avec une petite idée de programme", "écris quelque chose pour moi"],
        "signals": [], "language": "python"},
}

# Requests where a required value was removed by hand: the "ask instead of guessing" rows.
VAGUE = [
    ("Write a program that reads marks and shows who passed", "pass_mark"),
    ("Create a program that calculates the average of the marks of students", "count"),
    ("Write a C program that saves records", "file_name"),
    ("convert my numbers", "formula"),
    ("write a program about the course", "formula"),
    ("make a page for me", "formula"),
]
