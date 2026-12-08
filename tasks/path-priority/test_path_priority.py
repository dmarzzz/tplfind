import os
import pathlib
import tempfile
import unittest

from tplfind import FileSystemLoader


def write(root, name, text):
    path = os.path.join(root, *name.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


class TempDirs(unittest.TestCase):
    def tempdir(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        return os.path.realpath(holder.name)


class PathPriority(TempDirs):
    def test_plain_entries_keep_their_order(self):
        a, b, c = self.tempdir(), self.tempdir(), self.tempdir()
        self.assertEqual(FileSystemLoader([a, b, c]).searchpath, [a, b, c])
        self.assertEqual(FileSystemLoader(a).searchpath, [a])

    def test_higher_priority_is_searched_first(self):
        a, b = self.tempdir(), self.tempdir()
        self.assertEqual(FileSystemLoader([(a, 1), (b, 5)]).searchpath, [b, a])

    def test_plain_entries_have_priority_zero(self):
        a, b, c, d = (self.tempdir() for _ in range(4))
        loader = FileSystemLoader([a, (b, 10), c, (d, -1)])
        self.assertEqual(loader.searchpath, [b, a, c, d])

    def test_ties_keep_the_given_order(self):
        a, b, c, d, e = (self.tempdir() for _ in range(5))
        loader = FileSystemLoader([(a, 3), (b, 3), c, (d, 3), (e, 0)])
        self.assertEqual(loader.searchpath, [a, b, d, c, e])

    def test_pathlike_inside_a_tuple(self):
        a, b = self.tempdir(), self.tempdir()
        loader = FileSystemLoader([pathlib.Path(a), (pathlib.Path(b), 2)])
        self.assertEqual(loader.searchpath, [b, a])

    def test_lookup_follows_priority(self):
        low, high = self.tempdir(), self.tempdir()
        write(low, "page.html", "low")
        write(high, "page.html", "high")
        write(low, "low-only.html", "low only")
        loader = FileSystemLoader([(low, 0), (high, 9)])
        self.assertEqual(loader.load("page.html"), "high")
        self.assertEqual(loader.load("low-only.html"), "low only")
        self.assertEqual(loader.list_templates(), ["low-only.html", "page.html"])

    def test_priority_must_be_an_int(self):
        a = self.tempdir()
        for priority in ["5", 1.5, None, True]:
            with self.assertRaises(TypeError, msg=repr(priority)):
                FileSystemLoader([(a, priority)])

    def test_tuple_entries_must_have_two_items(self):
        a = self.tempdir()
        with self.assertRaises(TypeError):
            FileSystemLoader([(a, 1, 2)])
        with self.assertRaises(TypeError):
            FileSystemLoader([(a,)])


if __name__ == "__main__":
    unittest.main()
