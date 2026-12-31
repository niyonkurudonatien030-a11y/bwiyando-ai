import unittest

def is_even(n):
    return n % 2 == 0

class IsEvenTest(unittest.TestCase):
    def test_even(self):
        self.assertTrue(is_even(4))

    def test_odd(self):
        self.assertFalse(is_even(7))

suite = unittest.defaultTestLoader.loadTestsFromTestCase(IsEvenTest)
print(unittest.TextTestRunner(stream=open("log.txt", "w")).run(suite).wasSuccessful())
