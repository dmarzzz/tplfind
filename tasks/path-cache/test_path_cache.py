import os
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


class PathCache(TempDirs):
    def test_starts_empty_and_is_per_loader(self):
        root = self.tempdir()
        one, two = FileSystemLoader(root), FileSystemLoader(root)
        self.assertEqual(one.path_cache, {})
        self.assertIsNot(one.path_cache, two.path_cache)
        write(root, "page.html", "page")
        one.load("page.html")
        self.assertEqual(two.path_cache, {})

    def test_a_hit_is_recorded_under_the_requested_name(self):
        root = self.tempdir()
        write(root, "mail/welcome.txt", "hi")
        loader = FileSystemLoader(root)
        _, filename, _ = loader.get_source("mail/welcome.txt")
        self.assertEqual(loader.path_cache, {"mail/welcome.txt": filename})

    def test_misses_are_not_cached(self):
        root = self.tempdir()
        loader = FileSystemLoader(root)
        with self.assertRaises(TemplateNotFound):
            loader.get_source("later.html")
        self.assertNotIn("later.html", loader.path_cache)
        write(root, "later.html", "now here")
        self.assertEqual(loader.load("later.html"), "now here")

    def test_cached_location_is_used_until_cleared(self):
        first, second = self.tempdir(), self.tempdir()
        write(second, "page.html", "second")
        loader = FileSystemLoader([first, second])
        self.assertEqual(loader.load("page.html"), "second")
        write(first, "page.html", "first")
        self.assertEqual(loader.load("page.html"), "second")
        self.assertIsNone(loader.clear_cache())
        self.assertEqual(loader.path_cache, {})
        self.assertEqual(loader.load("page.html"), "first")

    def test_source_is_read_again_on_every_call(self):
        root = self.tempdir()
        path = write(root, "page.html", "old")
        loader = FileSystemLoader(root)
        self.assertEqual(loader.load("page.html"), "old")
        write(root, "page.html", "new")
        source, filename, uptodate = loader.get_source("page.html")
        self.assertEqual(source, "new")
        self.assertEqual(filename, os.path.normpath(path))
        self.assertTrue(uptodate())

    def test_stale_entry_falls_back_to_a_fresh_search(self):
        first, second = self.tempdir(), self.tempdir()
        gone = write(first, "page.html", "first")
        write(second, "page.html", "second")
        loader = FileSystemLoader([first, second])
        self.assertEqual(loader.load("page.html"), "first")
        os.remove(gone)
        source, filename, _ = loader.get_source("page.html")
        self.assertEqual(source, "second")
        self.assertEqual(loader.path_cache, {"page.html": filename})

    def test_stale_entry_with_no_other_copy_is_dropped(self):
        root = self.tempdir()
        gone = write(root, "page.html", "page")
        loader = FileSystemLoader(root)
        loader.load("page.html")
        os.remove(gone)
        with self.assertRaises(TemplateNotFound):
            loader.get_source("page.html")
        self.assertEqual(loader.path_cache, {})


if __name__ == "__main__":
    unittest.main()
