import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from deploy import docker_entrypoint


class DockerEntrypointTests(unittest.TestCase):
    def test_prepare_data_dir_creates_directory_with_owner_write_access(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            data_dir = Path(tmpdir) / "data"

            docker_entrypoint.prepare_data_dir(
                str(data_dir), os.getuid(), os.getgid()
            )

            mode = data_dir.stat().st_mode
            self.assertTrue(data_dir.is_dir())
            self.assertTrue(mode & stat.S_IWUSR)
            self.assertTrue(mode & stat.S_IXUSR)

    def test_prepare_data_dir_chowns_existing_contents(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            data_dir = Path(tmpdir) / "data"
            nested_dir = data_dir / "nested"
            db_file = nested_dir / "app.sqlite3"
            nested_dir.mkdir(parents=True)
            db_file.write_text("", encoding="utf-8")

            with mock.patch.object(docker_entrypoint.os, "chown") as chown:
                docker_entrypoint.prepare_data_dir(str(data_dir), 10001, 10001)

            chown.assert_has_calls(
                [
                    mock.call(str(data_dir), 10001, 10001),
                    mock.call(str(nested_dir), 10001, 10001),
                    mock.call(str(db_file), 10001, 10001),
                ],
                any_order=True,
            )


if __name__ == "__main__":
    unittest.main()
