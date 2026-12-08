import os
import tempfile
import unittest

from tplfind import DictLoader, FileSystemLoader, TemplateNotFound, split_template_path, validate_template_name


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


VALID = ["page.html", "mail/welcome.txt", "with space.txt", "caf\u00e9.txt", "ab:c.txt", "a\\b.txt", "~x", "x/"]
INVALID = [
    "", "/page.html", "\\page.html", "//server/page.html",
    "C:/page.html", "c:page.html", "z:",
    "page\x00.html", "pa\tge.html", "page.html\n", "\x1bpage", "page\x7f",
    None, 7, b"page.html",
]


class ValidateFunction(unittest.TestCase):
    def test_valid_names_return_none(self):
        for name in VALID:
            self.assertIsNone(validate_template_name(name), repr(name))

    def test_invalid_names_raise_template_not_found(self):
        for name in INVALID:
            with self.assertRaises(TemplateNotFound, msg=repr(name)) as caught:
                validate_template_name(name)
            self.assertEqual(caught.exception.name, name)


class ValidatedLoading(TempDirs):
    def test_file_system_loader_refuses_invalid_names(self):
        root = self.tempdir()
        write(root, "page.html", "page")
        loader = FileSystemLoader(root)
        self.assertEqual(loader.load("page.html"), "page")
        for name in ["/page.html", "\\page.html", "c:page.html", "page.html\x00", "", None]:
            with self.assertRaises(TemplateNotFound, msg=repr(name)):
                loader.get_source(name)

    def test_dict_loader_refuses_invalid_names_even_when_present(self):
        loader = DictLoader({"/abs.txt": "x", "tab\there.txt": "y", "": "z", "ok.txt": "fine"})
        self.assertEqual(loader.load("ok.txt"), "fine")
        for name in ["/abs.txt", "tab\there.txt", ""]:
            with self.assertRaises(TemplateNotFound, msg=repr(name)):
                loader.get_source(name)

    def test_split_template_path_validates_first(self):
        self.assertEqual(split_template_path("mail/welcome.txt"), ["mail", "welcome.txt"])
        for name in ["/mail/welcome.txt", "c:mail/welcome.txt", "mail\x00/welcome.txt"]:
            with self.assertRaises(TemplateNotFound, msg=repr(name)):
                split_template_path(name)


if __name__ == "__main__":
    unittest.main()
