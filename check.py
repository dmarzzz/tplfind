#!/usr/bin/env python3
"""Run the checker for one item: python check.py <slug>

Runs every existing test in tests/ and then the acceptance tests in
tasks/<slug>/. Exits 0 only if both pass. Needs Python 3.9 or newer and
nothing else.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))


def run_tests(directory):
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"), PYTHONDONTWRITEBYTECODE="1")
    command = [sys.executable, "-m", "unittest", "discover", "-s", directory, "-p", "test_*.py"]
    passed = subprocess.run(command, cwd=ROOT, env=env).returncode == 0
    print("%s -> %s" % (directory, "pass" if passed else "FAIL"), flush=True)
    return passed


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    slug = argv[1].strip("/").split("/")[-1]
    checks = os.path.join("tasks", slug)
    if not os.path.isdir(os.path.join(ROOT, checks)):
        sys.exit("no such item: %s" % slug)
    ok = run_tests("tests") and run_tests(checks)
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
