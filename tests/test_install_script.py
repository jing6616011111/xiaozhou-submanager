import os
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path


class InstallScriptTests(unittest.TestCase):
    def test_write_env_file_generates_and_reports_initial_password(self):
        generated_password = "generated-initial-password-1234567890"
        initial_password = generated_password[:24]
        repo_root = Path(__file__).resolve().parents[1]
        install_script = (repo_root / "install.sh").read_text(encoding="utf-8")
        install_script = install_script.replace('\nmain "$@"\n', "\n")

        with tempfile.TemporaryDirectory() as tmpdir:
            harness = Path(tmpdir) / "harness.sh"
            install_under_test = Path(tmpdir) / "install-under-test.sh"
            target = Path(tmpdir) / "target"
            install_under_test.write_text(install_script, encoding="utf-8")
            harness.write_text(
                textwrap.dedent(
                    f"""\
                    set -Eeuo pipefail
                    INSTALL_DIR={target}
                    PORT=8819
                    DOMAIN=http://example.test:8819
                    ADMIN_PASSWORD=
                    RESET_ENV=false
                    source {install_under_test}
                    generate_secret() {{
                      printf '{generated_password}'
                    }}
                    write_env_file
                    print_summary
                    """
                ),
                encoding="utf-8",
            )

            result = subprocess.run(
                ["bash", str(harness)],
                check=True,
                text=True,
                capture_output=True,
                env={**os.environ, "LC_ALL": "C"},
            )

            password_file = target / "admin-password.txt"
            env_file = target / "app" / ".env"

            self.assertEqual(
                password_file.read_text(encoding="utf-8").strip(),
                initial_password,
            )
            self.assertIn(
                f"SUBMANAGER_ADMIN_PASSWORD={initial_password}",
                env_file.read_text(encoding="utf-8"),
            )
            self.assertIn("初始管理密码：", result.stdout)
            self.assertIn(initial_password, result.stdout)


if __name__ == "__main__":
    unittest.main()
