"""The pinned ffmpeg download is checksum-verified before anything is installed.

A build whose bytes do not match the pinned SHA-256 must be refused outright:
nothing extracted, nothing left in the tools folder.
"""

from __future__ import annotations

import hashlib
import io
import os
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch
import zipfile


for name in [key for key in os.environ if key.startswith(("REQUESTCAST_", "ADDTO_"))]:
    del os.environ[name]

WORKSPACE = Path(tempfile.mkdtemp(prefix="requestcast-ffmpeg-"))
os.environ["REQUESTCAST_CONFIG"] = str(WORKSPACE / "requestcast.json")
os.environ["REQUESTCAST_DISABLE_WORKER"] = "1"
os.environ["REQUESTCAST_DOWNLOAD_DIR"] = str(WORKSPACE / "downloads")
os.environ["REQUESTCAST_STATE_DIR"] = str(WORKSPACE / "state")
os.environ["REQUESTCAST_SECRET_KEY"] = "ffmpeg-install-test-secret"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from requestcast import tools  # noqa: E402


def archive_bytes() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("ffmpeg-9.1/bin/ffmpeg.exe", b"ffmpeg")
        archive.writestr("ffmpeg-9.1/bin/ffprobe.exe", b"ffprobe")
        archive.writestr("ffmpeg-9.1/LICENSE.txt", b"GNU GENERAL PUBLIC LICENSE")
    return buffer.getvalue()


class FakeResponse:
    def __init__(self, content: bytes):
        self.content = content

    def raise_for_status(self) -> None:
        pass


try:
    payload = archive_bytes()
    target = WORKSPACE / "tools"

    # A download that does not match the pinned checksum installs nothing.
    with (
        patch.object(os, "name", "nt"),
        patch.object(tools, "tools_dir", return_value=target),
        patch.object(tools.requests, "get", return_value=FakeResponse(payload)),
    ):
        try:
            tools.install_ffmpeg()
        except RuntimeError as exc:
            assert "checksum" in str(exc), exc
        else:
            raise AssertionError("a checksum mismatch must refuse the install")
    assert not target.exists() or not any(target.iterdir()), list(target.iterdir())
    print("ffmpeg_checksum_mismatch_refuses_install=passed")

    # The same archive installs when the pinned checksum is its real checksum,
    # and the licence is kept beside the programs.
    with (
        patch.object(os, "name", "nt"),
        patch.object(tools, "tools_dir", return_value=target),
        patch.object(tools, "FFMPEG_WINDOWS_SHA256", hashlib.sha256(payload).hexdigest()),
        patch.object(tools.requests, "get", return_value=FakeResponse(payload)),
    ):
        ffmpeg_path, ffprobe_path = tools.install_ffmpeg()
    assert Path(ffmpeg_path).read_bytes() == b"ffmpeg"
    assert Path(ffprobe_path).read_bytes() == b"ffprobe"
    assert (target / "LICENSE.txt").read_bytes() == b"GNU GENERAL PUBLIC LICENSE"
    print("ffmpeg_verified_archive_installs_with_licence=passed")
finally:
    shutil.rmtree(WORKSPACE, ignore_errors=True)

print("ffmpeg_install=passed")
