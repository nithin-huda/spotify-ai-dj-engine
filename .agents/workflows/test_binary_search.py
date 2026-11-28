import unittest
try:
    from binary_search import binary_search
except ImportError:
    binary_search = None

class TestBinarySearch(unittest.TestCase):
    def test_binary_search_found(self):
        """Test binary search finds the target in the middle."""
        if not binary_search:
            self.skipTest("binary_search not implemented")
        self.assertEqual(binary_search([1, 2, 3, 4, 5], 3), 2)

    def test_binary_search_not_found(self):
        """Test binary search returns -1 when target is missing."""
        if not binary_search:
            self.skipTest("binary_search not implemented")
        self.assertEqual(binary_search([1, 2, 3, 4, 5], 6), -1)

    def test_binary_search_empty(self):
        """Test binary search handles empty list correctly."""
        if not binary_search:
            self.skipTest("binary_search not implemented")
        self.assertEqual(binary_search([], 1), -1)

    def test_binary_search_first_element(self):
        """Test binary search finds the target at the beginning."""
        if not binary_search:
            self.skipTest("binary_search not implemented")
        self.assertEqual(binary_search([10, 20, 30, 40], 10), 0)

    def test_binary_search_last_element(self):
        """Test binary search finds the target at the end."""
        if not binary_search:
            self.skipTest("binary_search not implemented")
        self.assertEqual(binary_search([10, 20, 30, 40], 40), 3)

if __name__ == '__main__':
    unittest.main()
