import unittest
try:
    from bubble_sort import bubble_sort
except ImportError:
    bubble_sort = None

class TestBubbleSort(unittest.TestCase):
    def test_bubble_sort_unsorted(self):
        """Test bubble sort sorts an unsorted list correctly."""
        if not bubble_sort:
            self.skipTest("bubble_sort not implemented")
        self.assertEqual(bubble_sort([3, 1, 4, 1, 5, 9, 2, 6]), [1, 1, 2, 3, 4, 5, 6, 9])

    def test_bubble_sort_sorted(self):
        """Test bubble sort leaves an already sorted list unmodified."""
        if not bubble_sort:
            self.skipTest("bubble_sort not implemented")
        self.assertEqual(bubble_sort([1, 2, 3, 4]), [1, 2, 3, 4])

    def test_bubble_sort_empty(self):
        """Test bubble sort correctly returns empty list if provided an empty list."""
        if not bubble_sort:
            self.skipTest("bubble_sort not implemented")
        self.assertEqual(bubble_sort([]), [])

    def test_bubble_sort_negative_numbers(self):
        """Test bubble sort sorts a list with negative numbers."""
        if not bubble_sort:
            self.skipTest("bubble_sort not implemented")
        self.assertEqual(bubble_sort([10, -1, 3, -5, 2]), [-5, -1, 2, 3, 10])

if __name__ == '__main__':
    unittest.main()
