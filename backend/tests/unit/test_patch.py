from __future__ import annotations

import base64

from app.sandbox.patch import (
    build_apply_script,
    build_diff_command,
    build_revert_script,
    diff_stats,
)

SAMPLE_DIFF = """\
diff --git a/calc.py b/calc.py
index 83db48f..bf3f7e0 100644
--- a/calc.py
+++ b/calc.py
@@ -1,3 +1,3 @@
 def add(a, b):
-    return a - b
+    return a + b
 
"""


def test_diff_stats_counts() -> None:
    stats = diff_stats(SAMPLE_DIFF)
    assert stats.valid
    assert stats.files_changed == 1
    assert stats.additions == 1
    assert stats.deletions == 1


def test_diff_stats_empty() -> None:
    stats = diff_stats("")
    assert not stats.valid
    assert stats.error == "empty diff"


def test_diff_stats_garbage() -> None:
    stats = diff_stats("this is not a diff")
    assert not stats.valid


def test_apply_script_roundtrips_diff_via_base64() -> None:
    script = build_apply_script(SAMPLE_DIFF, repo_dir="/workspace/repo")
    encoded = base64.b64encode(SAMPLE_DIFF.encode()).decode()
    assert encoded in script
    assert "git apply" in script
    assert "--3way" in script
    assert "/workspace/repo" in script


def test_diff_and_revert_commands() -> None:
    assert "git diff" in build_diff_command("/workspace/repo")
    assert "git checkout" in build_revert_script("/workspace/repo")
    assert "git clean -fd" in build_revert_script("/workspace/repo")
