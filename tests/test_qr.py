import unittest

import qr


class QrEncoderTests(unittest.TestCase):
    def test_matrix_dimensions_and_finder_patterns_across_versions(self):
        cases = [
            ("https://t.ai", 21),
            ("https://aiforswes.com/p/short", 25),
            ("https://www.aiforswes.com/p/what-to-do-when-benchmarks-fail", 33),
            ("https://www.aiforswes.com/p/" + "a" * 82, 41),
        ]
        for text, expected_size in cases:
            matrix = qr.encode_matrix(text)
            self.assertEqual(len(matrix), expected_size)
            self.assertTrue(all(len(row) == expected_size for row in matrix))
            # Check all three 7x7 finder corners and 3x3 inner cores are dark
            for r0, c0 in ((0, 0), (0, expected_size - 7), (expected_size - 7, 0)):
                for i in range(7):
                    self.assertTrue(matrix[r0][c0 + i])
                    self.assertTrue(matrix[r0 + 6][c0 + i])
                    self.assertTrue(matrix[r0 + i][c0])
                    self.assertTrue(matrix[r0 + i][c0 + 6])
                for dr in range(2, 5):
                    for dc in range(2, 5):
                        self.assertTrue(matrix[r0 + dr][c0 + dc])

    def test_svg_includes_quiet_zone_and_separate_eye_path(self):
        svg = qr.render_svg("https://www.aiforswes.com/p/what-to-do-when-benchmarks-fail", quiet_zone=3)
        self.assertIn('viewBox="0 0 39 39"', svg)
        self.assertIn('class="article-qr-body"', svg)
        self.assertIn('class="article-qr-eye"', svg)


if __name__ == "__main__":
    unittest.main()
