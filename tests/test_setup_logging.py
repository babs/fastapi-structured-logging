import datetime
import json
import os
import re
import subprocess
import sys

import pytest

# Subprocess per case: TZ is read at interpreter start and setup_logging() mutates global logging state.
SCRIPT = """
import logging, sys
import fastapi_structured_logging as f
kwargs = {} if sys.argv[2] == "default" else {"utc": sys.argv[2] == "utc"}
f.setup_logging(json_logs=sys.argv[1] == "json", **kwargs)
f.get_logger("s").info("structlog_path")
logging.getLogger("std").warning("stdlib_path")
"""


def _timestamps(mode: str, utc: str) -> list[str]:
    env = {**os.environ, "TZ": "MSK-3"}
    out = subprocess.run(
        [sys.executable, "-c", SCRIPT, mode, utc], env=env, capture_output=True, text=True, check=True
    ).stderr.splitlines()
    assert len(out) == 2, out
    if mode == "json":
        return [json.loads(line)["timestamp"] for line in out]
    return [re.sub(r"\x1b\[[0-9;]*m", "", line).split(" ", 1)[0] for line in out]


def _assert_now(ts: str, offset: datetime.timedelta) -> None:
    # Python < 3.11 fromisoformat() rejects a trailing "Z".
    parsed = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    assert parsed.utcoffset() == offset, ts
    assert abs(parsed - datetime.datetime.now(datetime.timezone.utc)) < datetime.timedelta(minutes=1), ts


@pytest.mark.parametrize("mode", ["json", "console"])
@pytest.mark.parametrize("utc", ["default", "utc"])
def test_utc_timestamps(mode: str, utc: str) -> None:
    for ts in _timestamps(mode, utc):
        assert ts.endswith("Z"), ts
        _assert_now(ts, datetime.timedelta(0))


@pytest.mark.parametrize("mode", ["json", "console"])
def test_local_timestamps_carry_offset(mode: str) -> None:
    for ts in _timestamps(mode, "local"):
        _assert_now(ts, datetime.timedelta(hours=3))
