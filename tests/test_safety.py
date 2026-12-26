import unittest

from gitgen import safety

DIFF = """diff --git a/app.py b/app.py
--- a/app.py
+++ b/app.py
@@ -1 +1,6 @@
+GOOGLE = "AIzaSyA1234567890abcdefghijklmnopqrstuv"
+AWS = "AKIAABCDEFGHIJKLMNOP"
+db_password = "hunter2hunter2"
+mail = "kim.dev@example.com"
+phone = "010-1234-5678"
+token = "ghp_abcdefghijklmnopqrstuvwxyz0123456789AB"
diff --git a/.env b/.env
+SECRET=super-secret
diff --git a/deploy/key.pem b/deploy/key.pem
+-----BEGIN RSA PRIVATE KEY-----
+MIIEowIBAAKCAQEA
+-----END RSA PRIVATE KEY-----
"""


class SafetyTest(unittest.TestCase):
    def test_masks_secrets_and_personal_info(self):
        out, report = safety.apply(DIFF, safety.SafePolicy())
        for leaked in ("AIzaSy", "AKIAABCD", "hunter2", "kim.dev@", "010-1234", "ghp_abc", "super-secret", "MIIEow"):
            self.assertNotIn(leaked, out, leaked)
        self.assertIn('db_password = "[MASKED]"', out)        # 변수 이름은 남김
        self.assertIn("[MASKED:google_api_key]", out)
        self.assertEqual(sorted(report.excluded_files), [".env", "deploy/key.pem"])
        self.assertEqual(report.masked["email"], 1)
        self.assertEqual(report.masked["google_api_key"], 1)   # 같은 값을 두 번 세지 않음

    def test_off_sends_as_is(self):
        out, report = safety.apply(DIFF, safety.SafePolicy(enabled=False))
        self.assertEqual(out, DIFF)
        self.assertEqual(sum(report.masked.values()), 0)

    def test_line_and_file_limits(self):
        big = "".join(f"diff --git a/f{i}.py b/f{i}.py\n" + "".join(f"+line {j}\n" for j in range(30)) for i in range(15))
        out, report = safety.apply(big, safety.SafePolicy(max_files=10, max_lines=200))
        self.assertEqual(len(report.dropped_files), 5)
        self.assertIn("전송 한도 200줄을 넘어", out)
        self.assertLessEqual(len(out.splitlines()), 202)

    def test_config_extends_and_disables_patterns(self):
        policy = safety.SafePolicy.from_config({"extra_patterns": {"employee_id": r"\bEMP-\d{5}\b"}, "disable_patterns": ["email"], "max_lines": 50})
        out, report = safety.apply("diff --git a/a b/a\n+EMP-12345 kim@example.com\n", policy)
        self.assertIn("[MASKED:employee_id]", out)
        self.assertIn("kim@example.com", out)
        self.assertEqual(policy.max_lines, 50)

    def test_bad_regex_in_config_is_reported(self):
        from gitgen.errors import UsageError
        with self.assertRaises(UsageError):
            safety.SafePolicy.from_config({"extra_patterns": {"bad": "("}})


if __name__ == "__main__":
    unittest.main()
