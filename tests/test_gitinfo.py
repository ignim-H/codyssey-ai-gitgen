import unittest

from support import RepoTest, git

from gitgen import gitinfo
from gitgen.errors import GitError


class StatusParseTest(unittest.TestCase):
    def test_parse(self):
        branch, files = gitinfo.parse_status("## feature/x...origin/feature/x [ahead 1]\nM  a.py\n M b.py\nR  old.py -> new.py\n?? c.txt\n")
        self.assertEqual(branch, "feature/x")
        self.assertEqual([(f.path, f.code, f.staged) for f in files],
                         [("a.py", "M", True), ("b.py", "M", False), ("new.py", "R", True), ("c.txt", "?", False)])

    def test_no_commits_yet(self):
        self.assertEqual(gitinfo.parse_status("## No commits yet on main\n")[0], "main")


class CollectTest(RepoTest):
    def test_staged_changes_win_over_working(self):
        self.write("app.py", "def hello():\n    return 'hello'\n")
        git(self.repo, "add", "app.py")
        self.write("other.py", "x = 1\n")      # 추적 안 됨
        cs = gitinfo.collect_for_commit(self.repo)
        self.assertEqual(cs.source, "staged")
        self.assertEqual([f.path for f in cs.files], ["app.py"])
        self.assertIn("+    return 'hello'", cs.diff)
        self.assertTrue(any("스테이징된 변경만" in n for n in cs.notes))

    def test_working_changes_and_untracked(self):
        self.write("app.py", "def hello():\n    return 'yo'\n")
        self.write("new.py", "print(1)\n")
        cs = gitinfo.collect_for_commit(self.repo)
        self.assertEqual(cs.source, "working")
        self.assertNotIn("print(1)", cs.diff)
        cs2 = gitinfo.collect_for_commit(self.repo, include_untracked=True)
        self.assertIn("+print(1)", cs2.diff)

    def test_empty(self):
        self.assertTrue(gitinfo.collect_for_commit(self.repo).is_empty)

    def test_pr_diff_against_base(self):
        git(self.repo, "checkout", "-q", "-b", "feature/greet")
        self.write("greet.py", "def greet(n):\n    return f'hi {n}'\n")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-q", "-m", "feat: greet")
        cs = gitinfo.collect_for_pr(self.repo, "main")
        self.assertEqual(cs.branch, "feature/greet")
        self.assertEqual(cs.source, "branch:main...HEAD")
        self.assertEqual([f.path for f in cs.files], ["greet.py"])
        with self.assertRaises(GitError):
            gitinfo.collect_for_pr(self.repo, "no-such-branch")

    def test_must_run_at_root(self):
        (self.repo / "sub").mkdir()
        with self.assertRaises(GitError):
            gitinfo.ensure_repo_root(self.repo / "sub")
        gitinfo.ensure_repo_root(self.repo)


if __name__ == "__main__":
    unittest.main()
