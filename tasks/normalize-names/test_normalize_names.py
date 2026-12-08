import os
import tempfile
import unittest

from tplfind import FileSystemLoader, TemplateNotFound, normalize_template_name, split_template_path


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


class NormalizeFunction(unittest.TestCase):
    def test_returns_a_clean_name(self):
        cases = {
            "page.html": "page.html",
            "mail/welcome.txt": "mail/welcome.txt",
            "./mail//welcome.txt": "mail/welcome.txt",
            "/mail/welcome.txt": "mail/welcome.txt",
            "mail/../page.html": "page.html",
            "a/b/../../c.html": "c.html",
            "a/./b/../c.html": "a/c.html",
            "a/b/c/../d/../../e.html": "a/e.html",
        }
        for given, expected in cases.items():
            self.assertEqual(normalize_template_name(given), expected, given)

    def test_names_that_climb_out_are_refused(self):
        for name in ["../x.html", "a/../../x.html", "a/b/../../../x.html", "./../x.html"]:
            with self.assertRaises(TemplateNotFound) as caught:
                normalize_template_name(name)
            self.assertEqual(caught.exception.name, name)

    def test_names_with_nothing_left_are_refused(self):
        for name in ["", ".", "/", "a/..", "./a/../"]:
            with self.assertRaises(TemplateNotFound):
                normalize_template_name(name)

    def test_split_template_path_is_unchanged(self):
        with self.assertRaises(TemplateNotFound):
            split_template_path("mail/../page.html")


class NormalizedLoading(TempDirs):
    def test_inner_parent_segments_resolve(self):
        root = self.tempdir()
        page = write(root, "page.html", "page")
        write(root, "mail/welcome.txt", "welcome")
        loader = FileSystemLoader(root)
        source, filename, _ = loader.get_source("mail/../page.html")
        self.assertEqual(source, "page")
        self.assertEqual(filename, os.path.normpath(page))
        self.assertEqual(loader.load("mail/x/../welcome.txt"), "welcome")
        self.assertEqual(loader.load("nothing/here/../../mail/./welcome.txt"), "welcome")

    def test_cannot_leave_the_search_path(self):
        outer = self.tempdir()
        write(outer, "secret.txt", "secret")
        write(outer, "templates/page.html", "page")
        loader = FileSystemLoader(os.path.join(outer, "templates"))
        for name in ["../secret.txt", "a/../../secret.txt", "page.html/../../secret.txt"]:
            with self.assertRaises(TemplateNotFound) as caught:
                loader.get_source(name)
            self.assertEqual(caught.exception.name, name)

    def test_missing_template_reports_the_requested_name(self):
        loader = FileSystemLoader(self.tempdir())
        with self.assertRaises(TemplateNotFound) as caught:
            loader.get_source("mail/../nope.html")
        self.assertEqual(caught.exception.name, "mail/../nope.html")


if __name__ == "__main__":
    unittest.main()
