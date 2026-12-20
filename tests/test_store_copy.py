"""Tools are installed where they can be written, which a Microsoft Store copy's folder cannot."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from requestcast import config, tools  # noqa: E402

assert config.store_app_id() == ""

with tempfile.TemporaryDirectory() as temp_name:
    program = Path(temp_name) / "program"
    user = Path(temp_name) / "user"
    program.mkdir()
    with (
        patch.object(config, "app_dir", return_value=program),
        patch.object(config, "user_config_dir", return_value=user),
        patch.object(config, "is_frozen", return_value=True),
        patch.object(config, "_directory_is_writable", return_value=True) as writable,
    ):
        assert tools.tools_dir() == program / "tools"
        writable.return_value = False
        assert tools.tools_dir() == user / "tools"
        # Tools somebody already put beside a read-only program are still used.
        (program / "tools").mkdir()
        assert tools.tools_dir() == program / "tools"

    # Only a Store copy has its folder created by another program.
    with (
        patch.object(config.subprocess, "run") as run,
        patch.object(config.subprocess, "CREATE_NO_WINDOW", 0, create=True),
    ):
        config.share_data_folder(user)
        run.assert_not_called()
        with patch.object(config, "store_app_id", return_value="RequestCast_x!App"):
            config.share_data_folder(user)
            assert run.call_args.args[0] == f'cmd /d /c mkdir "{user}"'
            user.mkdir()
            config.share_data_folder(user)
        run.assert_called_once()

print("store_copy_test=passed")
