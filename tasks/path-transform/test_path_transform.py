import os
import tempfile
import unittest

from tplfind import ChoiceLoader, DictLoader, FileSystemLoader, TemplateNotFound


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


class PathTransform(TempDirs):
    def test_default_is_none(self):
        self.assertIsNone(FileSystemLoader(self.tempdir()).path_transform)
        self.assertIsNone(DictLoader({}).path_transform)
        self.assertIsNone(ChoiceLoader([]).path_transform)

    def test_file_system_loader_looks_up_the_transformed_name(self):
        root = self.tempdir()
        write(root, "index.html", "index")
        write(root, "home", "a file literally called home")
        aliases = {"home": "index.html"}

        def transform(name):
            return aliases.get(name, name)

        loader = FileSystemLoader(root, path_transform=transform)
        self.assertIs(loader.path_transform, transform)
        self.assertEqual(loader.load("home"), "index")
        self.assertEqual(loader.load("index.html"), "index")

    def test_dict_loader(self):
        loader = DictLoader({"page.html": "page"}, path_transform=str.lower)
        self.assertEqual(loader.load("PAGE.HTML"), "page")
        self.assertEqual(loader.get_source("Page.html")[0], "page")

    def test_called_exactly_once_per_lookup(self):
        calls = []

        def transform(name):
            calls.append(name)
            return name

        root = self.tempdir()
        write(root, "page.html", "page")
        FileSystemLoader(root, path_transform=transform).get_source("page.html")
        DictLoader({"page.html": "page"}, path_transform=transform).get_source("page.html")
        children = [DictLoader({}), DictLoader({"page.html": "page"})]
        ChoiceLoader(children, path_transform=transform).get_source("page.html")
        self.assertEqual(calls, ["page.html"] * 3)

    def test_choice_loader_transforms_then_children_transform(self):
        child = DictLoader({"PAGE.HTML": "upper"}, path_transform=str.upper)
        plain = DictLoader({"other.html": "other"})
        loader = ChoiceLoader([plain, child], path_transform=lambda name: name + ".html")
        self.assertEqual(loader.load("page"), "upper")
        self.assertEqual(loader.load("other"), "other")

    def test_errors_from_the_transform_propagate(self):
        def broken(name):
            raise ValueError("bad name: " + name)

        root = self.tempdir()
        for loader in [
            FileSystemLoader(root, path_transform=broken),
            DictLoader({"a": "a"}, path_transform=broken),
            ChoiceLoader([DictLoader({"a": "a"})], path_transform=broken),
        ]:
            with self.assertRaises(ValueError):
                loader.get_source("a")

    def test_not_found_reports_the_requested_name(self):
        root = self.tempdir()

        def elsewhere(name):
            return "missing/" + name

        for loader in [
            FileSystemLoader(root, path_transform=elsewhere),
            DictLoader({"home": "x"}, path_transform=elsewhere),
            ChoiceLoader([DictLoader({"home": "x"})], path_transform=elsewhere),
        ]:
            with self.assertRaises(TemplateNotFound) as caught:
                loader.get_source("home")
            self.assertEqual(caught.exception.name, "home")

    def test_listing_is_not_transformed(self):
        root = self.tempdir()
        write(root, "index.html", "")
        self.assertEqual(FileSystemLoader(root, path_transform=str.upper).list_templates(), ["index.html"])
        self.assertEqual(DictLoader({"a.txt": ""}, path_transform=str.upper).list_templates(), ["a.txt"])


if __name__ == "__main__":
    unittest.main()
