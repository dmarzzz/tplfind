import os
import pathlib
import tempfile
import time
import unittest

from tplfind import (
    BaseLoader,
    ChoiceLoader,
    DictLoader,
    FileSystemLoader,
    TemplateNotFound,
    render,
    split_template_path,
)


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


class SplitTemplatePath(unittest.TestCase):
    def test_plain_name(self):
        self.assertEqual(split_template_path("mail/welcome.txt"), ["mail", "welcome.txt"])

    def test_drops_empty_and_dot_segments(self):
        self.assertEqual(split_template_path("./mail//welcome.txt"), ["mail", "welcome.txt"])

    def test_parent_segment_is_refused(self):
        with self.assertRaises(TemplateNotFound):
            split_template_path("../secrets.txt")
        with self.assertRaises(TemplateNotFound):
            split_template_path("mail/../../secrets.txt")


class FileSystem(TempDirs):
    def test_reads_a_template(self):
        root = self.tempdir()
        path = write(root, "mail/welcome.txt", "Hello $name")
        source, filename, uptodate = FileSystemLoader(root).get_source("mail/welcome.txt")
        self.assertEqual(source, "Hello $name")
        self.assertEqual(filename, os.path.normpath(path))
        self.assertTrue(uptodate())

    def test_accepts_pathlike_and_sequences(self):
        root = self.tempdir()
        self.assertEqual(FileSystemLoader(pathlib.Path(root)).searchpath, [root])
        self.assertEqual(FileSystemLoader([root, pathlib.Path(root)]).searchpath, [root, root])

    def test_first_search_path_wins(self):
        first, second = self.tempdir(), self.tempdir()
        write(first, "page.html", "first")
        write(second, "page.html", "second")
        write(second, "only-second.html", "second only")
        loader = FileSystemLoader([first, second])
        self.assertEqual(loader.load("page.html"), "first")
        self.assertEqual(loader.load("only-second.html"), "second only")

    def test_missing_template(self):
        loader = FileSystemLoader(self.tempdir())
        with self.assertRaises(TemplateNotFound) as caught:
            loader.get_source("nope.html")
        self.assertEqual(caught.exception.name, "nope.html")

    def test_directories_are_not_templates(self):
        root = self.tempdir()
        write(root, "mail/welcome.txt", "x")
        with self.assertRaises(TemplateNotFound):
            FileSystemLoader(root).get_source("mail")

    def test_cannot_leave_the_search_path(self):
        outer = self.tempdir()
        write(outer, "secret.txt", "secret")
        os.mkdir(os.path.join(outer, "templates"))
        loader = FileSystemLoader(os.path.join(outer, "templates"))
        with self.assertRaises(TemplateNotFound):
            loader.get_source("../secret.txt")

    def test_uptodate_turns_false_after_a_change(self):
        root = self.tempdir()
        path = write(root, "page.html", "one")
        _, _, uptodate = FileSystemLoader(root).get_source("page.html")
        future = time.time() + 10
        os.utime(path, (future, future))
        self.assertFalse(uptodate())
        os.remove(path)
        self.assertFalse(uptodate())

    def test_list_templates(self):
        first, second = self.tempdir(), self.tempdir()
        write(first, "b.html", "")
        write(first, "mail/welcome.txt", "")
        write(second, "a.html", "")
        write(second, "b.html", "")
        loader = FileSystemLoader([first, second])
        self.assertEqual(loader.list_templates(), ["a.html", "b.html", "mail/welcome.txt"])

    def test_encoding(self):
        root = self.tempdir()
        with open(os.path.join(root, "latin.txt"), "wb") as handle:
            handle.write("caf\xe9".encode("latin-1"))
        self.assertEqual(FileSystemLoader(root, encoding="latin-1").load("latin.txt"), "caf\xe9")


class Dict(unittest.TestCase):
    def test_reads_and_lists(self):
        loader = DictLoader({"b.txt": "B", "a.txt": "A"})
        source, filename, uptodate = loader.get_source("a.txt")
        self.assertEqual((source, filename), ("A", None))
        self.assertTrue(uptodate())
        self.assertEqual(loader.list_templates(), ["a.txt", "b.txt"])

    def test_uptodate_follows_the_mapping(self):
        mapping = {"a.txt": "A"}
        _, _, uptodate = DictLoader(mapping).get_source("a.txt")
        mapping["a.txt"] = "changed"
        self.assertFalse(uptodate())

    def test_missing_template(self):
        with self.assertRaises(TemplateNotFound):
            DictLoader({}).get_source("a.txt")


class Choice(TempDirs):
    def test_first_loader_with_the_template_wins(self):
        root = self.tempdir()
        write(root, "page.html", "from disk")
        loader = ChoiceLoader([
            DictLoader({"page.html": "from memory"}),
            FileSystemLoader(root),
        ])
        self.assertEqual(loader.load("page.html"), "from memory")
        write(root, "disk-only.html", "disk only")
        self.assertEqual(loader.load("disk-only.html"), "disk only")
        self.assertEqual(loader.list_templates(), ["disk-only.html", "page.html"])

    def test_missing_everywhere(self):
        with self.assertRaises(TemplateNotFound):
            ChoiceLoader([DictLoader({}), DictLoader({})]).get_source("a.txt")


class Base(unittest.TestCase):
    def test_base_loader_has_nothing(self):
        with self.assertRaises(TemplateNotFound):
            BaseLoader().get_source("a.txt")
        with self.assertRaises(TypeError):
            BaseLoader().list_templates()


class Render(unittest.TestCase):
    def test_fills_placeholders(self):
        loader = DictLoader({"hi.txt": "Hello ${name}, you owe $$5 to $who"})
        self.assertEqual(render(loader, "hi.txt", name="Ada", who="Bo"), "Hello Ada, you owe $5 to Bo")

    def test_missing_value(self):
        with self.assertRaises(KeyError):
            render(DictLoader({"hi.txt": "Hello $name"}), "hi.txt")


if __name__ == "__main__":
    unittest.main()
