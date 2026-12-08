import os
import pathlib
import tempfile
import unittest

from tplfind import FileSystemLoader, TemplateNotFound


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


class FallbackPaths(TempDirs):
    def test_default_is_an_empty_list(self):
        loader = FileSystemLoader(self.tempdir())
        self.assertEqual(loader.fallback_searchpath, [])
        self.assertEqual(FileSystemLoader(self.tempdir(), fallback_searchpath=None).fallback_searchpath, [])

    def test_accepts_the_same_forms_as_searchpath(self):
        root, a, b = self.tempdir(), self.tempdir(), self.tempdir()
        self.assertEqual(FileSystemLoader(root, fallback_searchpath=a).fallback_searchpath, [a])
        self.assertEqual(FileSystemLoader(root, fallback_searchpath=pathlib.Path(a)).fallback_searchpath, [a])
        loader = FileSystemLoader(root, fallback_searchpath=[a, pathlib.Path(b)])
        self.assertEqual(loader.fallback_searchpath, [a, b])
        self.assertEqual(loader.searchpath, [root])

    def test_template_only_in_fallback_is_found(self):
        root, fallback = self.tempdir(), self.tempdir()
        path = write(fallback, "mail/welcome.txt", "from fallback")
        loader = FileSystemLoader(root, fallback_searchpath=fallback)
        source, filename, uptodate = loader.get_source("mail/welcome.txt")
        self.assertEqual(source, "from fallback")
        self.assertEqual(filename, os.path.normpath(path))
        self.assertTrue(uptodate())

    def test_primary_wins_over_fallback(self):
        root, fallback = self.tempdir(), self.tempdir()
        write(root, "page.html", "primary")
        write(fallback, "page.html", "fallback")
        self.assertEqual(FileSystemLoader(root, fallback_searchpath=fallback).load("page.html"), "primary")

    def test_last_primary_path_still_beats_first_fallback(self):
        first, second, fallback = self.tempdir(), self.tempdir(), self.tempdir()
        write(second, "page.html", "second primary")
        write(fallback, "page.html", "fallback")
        loader = FileSystemLoader([first, second], fallback_searchpath=[fallback])
        self.assertEqual(loader.load("page.html"), "second primary")

    def test_fallbacks_are_tried_in_order(self):
        root, one, two = self.tempdir(), self.tempdir(), self.tempdir()
        write(one, "page.html", "one")
        write(two, "page.html", "two")
        write(two, "late.html", "two only")
        loader = FileSystemLoader(root, fallback_searchpath=[one, two])
        self.assertEqual(loader.load("page.html"), "one")
        self.assertEqual(loader.load("late.html"), "two only")

    def test_missing_everywhere_raises(self):
        loader = FileSystemLoader(self.tempdir(), fallback_searchpath=[self.tempdir()])
        with self.assertRaises(TemplateNotFound) as caught:
            loader.get_source("nope.html")
        self.assertEqual(caught.exception.name, "nope.html")

    def test_list_templates_includes_fallbacks_without_duplicates(self):
        root, fallback = self.tempdir(), self.tempdir()
        write(root, "b.html", "")
        write(fallback, "b.html", "")
        write(fallback, "a.html", "")
        write(fallback, "mail/welcome.txt", "")
        loader = FileSystemLoader(root, fallback_searchpath=fallback)
        self.assertEqual(loader.list_templates(), ["a.html", "b.html", "mail/welcome.txt"])


if __name__ == "__main__":
    unittest.main()
