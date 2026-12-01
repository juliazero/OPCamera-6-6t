import unittest
from scripts.unified_diff import apply


class UnifiedDiffTests(unittest.TestCase):
    def test_multiple_hunks_and_context(self):
        old = "a\nb\nc\nd\ne\nf\n"
        diff = ("--- a/Test.smali\n+++ b/Test.smali\n"
                "@@ -1,2 +1,3 @@\n a\n-b\n+B\n+extra\n"
                "@@ -5,2 +6,1 @@\n-e\n f\n")
        self.assertEqual(apply(old, diff, "Test.smali"), "a\nB\nextra\nc\nd\nf\n")

    def test_insert_and_delete_at_boundaries(self):
        prefix = "--- a/Test.smali\n+++ b/Test.smali\n"
        self.assertEqual(apply("a\n", prefix + "@@ -0,0 +1 @@\n+x\n", "Test.smali"), "x\na\n")
        self.assertEqual(apply("a\n", prefix + "@@ -1 +0,0 @@\n-a\n", "Test.smali"), "")

    def test_reject_bad_context_paths_and_ranges(self):
        prefix = "--- a/Test.smali\n+++ b/Test.smali\n"
        for diff in [
            prefix + "@@ -1 +1 @@\n-b\n+x\n",
            prefix + "@@ -2 +1 @@\n-a\n+x\n",
            prefix + "@@ -1 +2 @@\n-a\n+x\n",
            prefix + "@@ -1 +1,2 @@\n-a\n+x\n",
            prefix + "@@ -1 +1 @@\n-a\n+x\n@@ -1 +2 @@\n-a\n+y\n",
            prefix.replace("b/Test.smali", "b/../Test.smali") + "@@ -1 +1 @@\n-a\n+x\n",
        ]:
            with self.subTest(diff=diff), self.assertRaises(ValueError):
                apply("a\n", diff, "Test.smali")
