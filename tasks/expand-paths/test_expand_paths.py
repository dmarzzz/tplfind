import os
import pathlib
import tempfile
import unittest
from unittest import mock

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


class ExpandPaths(TempDirs):
    def setUp(self):
        self.root = self.tempdir()
        self.home = self.tempdir()
        env = {"TPL_ROOT": self.root, "TPL_SUB": "emails", "HOME": self.home, "USERPROFILE": self.home}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("TPLFIND_NOT_SET", None)

    def test_environment_variables(self):
        self.assertEqual(FileSystemLoader("$TPL_ROOT/templates").searchpath, [self.root + "/templates"])
        self.assertEqual(FileSystemLoader("${TPL_ROOT}/templates").searchpath, [self.root + "/templates"])
        self.assertEqual(FileSystemLoader("$TPL_ROOT/$TPL_SUB").searchpath, [self.root + "/emails"])

    def test_home_directory(self):
        self.assertEqual(FileSystemLoader("~/templates").searchpath, [self.home + "/templates"])
        self.assertEqual(FileSystemLoader("~").searchpath, [self.home])

    def test_both_together(self):
        self.assertEqual(FileSystemLoader("~/${TPL_SUB}").searchpath, [self.home + "/emails"])

    def test_every_entry_is_expanded(self):
        plain = self.tempdir()
        loader = FileSystemLoader([plain, "$TPL_ROOT/a", pathlib.Path("~") / "b", pathlib.Path("${TPL_ROOT}") / "c"])
        self.assertEqual(loader.searchpath, [plain, self.root + "/a", self.home + "/b", self.root + "/c"])

    def test_unset_variables_and_plain_paths_are_left_alone(self):
        self.assertEqual(FileSystemLoader("$TPLFIND_NOT_SET/x").searchpath, ["$TPLFIND_NOT_SET/x"])
        self.assertEqual(FileSystemLoader("/srv/templates").searchpath, ["/srv/templates"])
        self.assertEqual(FileSystemLoader("relative/dir").searchpath, ["relative/dir"])
        self.assertEqual(FileSystemLoader("/srv/a~b").searchpath, ["/srv/a~b"])

    def test_templates_load_from_the_expanded_path(self):
        write(self.root, "emails/welcome.txt", "welcome")
        write(self.home, "shared/footer.txt", "footer")
        loader = FileSystemLoader(["$TPL_ROOT/$TPL_SUB", "~/shared"])
        self.assertEqual(loader.load("welcome.txt"), "welcome")
        self.assertEqual(loader.load("footer.txt"), "footer")
        self.assertEqual(loader.list_templates(), ["footer.txt", "welcome.txt"])

    def test_expansion_happens_once_when_the_loader_is_made(self):
        loader = FileSystemLoader("$TPL_ROOT/templates")
        with mock.patch.dict(os.environ, {"TPL_ROOT": "/somewhere/else"}):
            self.assertEqual(loader.searchpath, [self.root + "/templates"])


if __name__ == "__main__":
    unittest.main()
