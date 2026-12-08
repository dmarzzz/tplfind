import os
import re
import tempfile
import unittest

from tplfind import BaseLoader, ChoiceLoader, DictLoader, FileSystemLoader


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


NAMES = [
    "_base.html",
    "admin/deep/audit.html",
    "admin/users.html",
    "drafts.txt",
    "index.html",
    "notes.txt",
    "page.html.bak",
]


class ListFilters(TempDirs):
    def loader(self):
        root = self.tempdir()
        for name in NAMES:
            write(root, name, "source of " + name)
        return FileSystemLoader(root)

    def test_no_rules_changes_nothing(self):
        loader = self.loader()
        self.assertEqual(loader.list_templates(), NAMES)
        self.assertIsNone(loader.clear_filters())
        self.assertEqual(loader.list_templates(), NAMES)

    def test_glob_rules_match_the_whole_name(self):
        loader = self.loader()
        self.assertIsNone(loader.add_filter("*.txt"))
        self.assertEqual(loader.list_templates(), [n for n in NAMES if not n.endswith(".txt")])
        loader.clear_filters()
        loader.add_filter("admin/*")
        self.assertEqual(loader.list_templates(), [n for n in NAMES if not n.startswith("admin/")])
        loader.clear_filters()
        loader.add_filter("users.html")
        self.assertEqual(loader.list_templates(), NAMES)

    def test_glob_rules_are_case_sensitive(self):
        loader = self.loader()
        loader.add_filter("*.TXT")
        loader.add_filter("INDEX.*")
        self.assertEqual(loader.list_templates(), NAMES)

    def test_regex_rules_search_the_name(self):
        loader = self.loader()
        loader.add_filter(re.compile(r"\.bak$"))
        loader.add_filter(re.compile(r"deep"))
        hidden = ("page.html.bak", "admin/deep/audit.html")
        self.assertEqual(loader.list_templates(), [n for n in NAMES if n not in hidden])

    def test_callable_rules(self):
        loader = self.loader()
        loader.add_filter(lambda name: name.startswith("_") or name.count("/") > 1)
        hidden = ("_base.html", "admin/deep/audit.html")
        self.assertEqual(loader.list_templates(), [n for n in NAMES if n not in hidden])

    def test_a_name_is_hidden_when_any_rule_matches(self):
        loader = self.loader()
        loader.add_filter("*.txt")
        loader.add_filter(re.compile(r"^admin/"))
        loader.add_filter(lambda name: name.startswith("_"))
        self.assertEqual(loader.list_templates(), ["index.html", "page.html.bak"])
        loader.clear_filters()
        self.assertEqual(loader.list_templates(), NAMES)

    def test_hidden_templates_still_load(self):
        loader = self.loader()
        loader.add_filter("*")
        self.assertEqual(loader.list_templates(), [])
        self.assertEqual(loader.load("admin/users.html"), "source of admin/users.html")

    def test_other_rule_types_are_refused(self):
        loader = self.loader()
        for rule in [42, None, b"*.txt", ["*.txt"]]:
            with self.assertRaises(TypeError, msg=repr(rule)):
                loader.add_filter(rule)
        self.assertEqual(loader.list_templates(), NAMES)

    def test_rules_belong_to_one_loader(self):
        one = DictLoader({"a.txt": "", "b.html": ""})
        two = DictLoader({"a.txt": "", "b.html": ""})
        one.add_filter("*.txt")
        self.assertEqual(one.list_templates(), ["b.html"])
        self.assertEqual(two.list_templates(), ["a.txt", "b.html"])

    def test_choice_loader_applies_its_own_rules_and_each_child_applies_its_own(self):
        memory = DictLoader({"a.txt": "", "b.html": "", "c.md": ""})
        memory.add_filter("*.md")
        disk = self.loader()
        choice = ChoiceLoader([memory, disk])
        choice.add_filter(re.compile(r"^admin/"))
        choice.add_filter("*.txt")
        self.assertEqual(choice.list_templates(), ["_base.html", "b.html", "index.html", "page.html.bak"])
        self.assertEqual(disk.list_templates(), NAMES)
        self.assertEqual(choice.load("c.md"), "")

    def test_subclasses_that_skip_base_init_still_work(self):
        class Fixed(BaseLoader):
            def __init__(self):
                pass

            def list_templates(self):
                return ["a.txt"]

        loader = Fixed()
        loader.add_filter("*.html")
        loader.clear_filters()
        self.assertEqual(loader.list_templates(), ["a.txt"])


if __name__ == "__main__":
    unittest.main()
