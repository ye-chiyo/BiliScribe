# -*- coding: utf-8 -*-
"""FastAPI regressions for the local Web output-root contract."""
import os
import subprocess

import pytest
from fastapi.testclient import TestClient


def _make_directory_link(link, target):
    try:
        link.symlink_to(target, target_is_directory=True)
        return
    except OSError as exc:
        if os.name != "nt":
            raise
        link_error = str(exc)

    result = subprocess.run(
        ["cmd", "/d", "/c", "mklink", "/J", str(link), str(target)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        pytest.skip(
            f"directory link creation unavailable: {link_error}; "
            f"junction failed: {result.stderr or result.stdout}"
        )


def test_rejects_outside_output_before_job_creation(monkeypatch, tmp_path):
    import biliscribe.web.server as server

    output_root = tmp_path / "output"
    created = []

    class FakeJobs:
        def create(self, urls, **kwargs):
            created.append((urls, kwargs))
            return "should-not-created"

    monkeypatch.setattr(server, "OUTPUT_DIR", output_root)
    monkeypatch.setattr(server, "JobManager", lambda: FakeJobs())
    monkeypatch.setattr(
        server,
        "load_credentials",
        lambda: (_ for _ in ()).throw(
            AssertionError("invalid output must be checked before auth")
        ),
    )

    response = TestClient(server.create_app()).post(
        "/api/extract",
        json={
            "urls": "https://www.bilibili.com/video/BV11gYd6UEPv/",
            "out_dir": str(tmp_path / "outside"),
        },
    )

    assert response.status_code == 400
    assert response.json()["error"] == "invalid_output_directory"
    assert created == []


def test_rejects_symlink_escape_for_create_and_download(
    monkeypatch, tmp_path,
):
    import biliscribe.web.server as server

    output_root = tmp_path / "output"
    outside = tmp_path / "outside"
    output_root.mkdir()
    outside.mkdir()
    escaped = output_root / "escaped"
    _make_directory_link(escaped, outside)
    outside_file = outside / "private.srt"
    outside_file.write_text("private", encoding="utf-8")
    created = []

    class FakeJobs:
        def create(self, urls, **kwargs):
            created.append((urls, kwargs))
            return "should-not-created"

    monkeypatch.setattr(server, "OUTPUT_DIR", output_root)
    monkeypatch.delenv("BILISCRIBE_WEB_ALLOWED_ROOTS", raising=False)
    monkeypatch.setattr(server, "JobManager", lambda: FakeJobs())
    monkeypatch.setattr(server, "load_credentials", lambda: {"cookies": {}})
    client = TestClient(server.create_app())

    response = client.post(
        "/api/extract",
        json={
            "urls": "https://www.bilibili.com/video/BV11gYd6UEPv/",
            "out_dir": str(escaped / "nested"),
        },
    )
    download = client.get(
        "/api/download", params={"path": str(escaped / outside_file.name)},
    )

    assert response.status_code == 400
    assert response.json()["error"] == "invalid_output_directory"
    assert download.status_code == 403
    assert download.json() == {"error": "forbidden"}
    assert created == []


def test_accepts_configured_output_and_allows_download(
    monkeypatch, tmp_path,
):
    import biliscribe.web.server as server

    default_root = tmp_path / "default-output"
    second_configured_root = tmp_path / "second-configured-output"
    configured_root = tmp_path / "configured-output"
    configured_subdir = configured_root / "nested"
    created = []

    class FakeJobs:
        def create(self, urls, **kwargs):
            created.append((urls, kwargs))
            return "created"

    monkeypatch.setattr(server, "OUTPUT_DIR", default_root)
    monkeypatch.setenv(
        "BILISCRIBE_WEB_ALLOWED_ROOTS",
        os.pathsep.join([str(second_configured_root), str(configured_root)]),
    )
    monkeypatch.setattr(server, "JobManager", lambda: FakeJobs())
    monkeypatch.setattr(server, "load_credentials", lambda: {"cookies": {}})
    client = TestClient(server.create_app())

    response = client.post(
        "/api/extract",
        json={
            "urls": "https://www.bilibili.com/video/BV11gYd6UEPv/",
            "out_dir": str(configured_subdir),
        },
    )

    assert response.status_code == 200
    assert response.json() == {"job_id": "created"}
    assert created[0][1]["out_dir"] == str(configured_subdir)

    configured_subdir.mkdir(parents=True)
    exported = configured_subdir / "captions.srt"
    exported.write_text("subtitle", encoding="utf-8")
    download = client.get("/api/download", params={"path": str(exported)})

    assert download.status_code == 200
    assert download.content == b"subtitle"


def test_default_output_and_download_status_contract(monkeypatch, tmp_path):
    import biliscribe.web.server as server

    output_root = tmp_path / "output"
    created = []

    class FakeJobs:
        def create(self, urls, **kwargs):
            created.append((urls, kwargs))
            return "created"

    monkeypatch.setattr(server, "OUTPUT_DIR", output_root)
    monkeypatch.delenv("BILISCRIBE_WEB_ALLOWED_ROOTS", raising=False)
    monkeypatch.setattr(server, "JobManager", lambda: FakeJobs())
    monkeypatch.setattr(server, "load_credentials", lambda: {"cookies": {}})
    client = TestClient(server.create_app())

    response = client.post(
        "/api/extract",
        json={"urls": "https://www.bilibili.com/video/BV11gYd6UEPv/"},
    )

    assert response.status_code == 200
    assert created[0][1]["out_dir"] == str(output_root.resolve())

    output_root.mkdir()
    exported = output_root / "captions.srt"
    exported.write_text("subtitle", encoding="utf-8")
    download = client.get("/api/download", params={"path": str(exported)})
    assert download.status_code == 200
    assert download.content == b"subtitle"

    zh_exported = output_root / "中文标题_BV1test.md"
    zh_exported.write_text("# 测试", encoding="utf-8")
    zh_download = client.get("/api/download", params={"path": str(zh_exported)})
    assert zh_download.status_code == 200
    cd = zh_download.headers.get("content-disposition", "")
    assert "filename*=UTF-8''" in cd
    assert "%E4%B8%AD%E6%96%87%E6%A0%87%E9%A2%98_BV1test.md" in cd

    missing = client.get(
        "/api/download", params={"path": str(output_root / "missing.srt")},
    )
    assert missing.status_code == 404
    assert missing.json() == {"error": "not_found"}

    outside_file = tmp_path / "outside.srt"
    outside_file.write_text("outside", encoding="utf-8")
    prefix_root = tmp_path / "output-sibling"
    prefix_root.mkdir()
    prefix_file = prefix_root / "captions.srt"
    prefix_file.write_text("prefix", encoding="utf-8")
    forbidden_paths = [
        outside_file,
        prefix_file,
        output_root / "nested" / ".." / exported.name,
    ]
    for path in forbidden_paths:
        forbidden = client.get(
            "/api/download", params={"path": str(path)},
        )
        assert forbidden.status_code == 403, path
        assert forbidden.json() == {"error": "forbidden"}


def test_rejects_traversal_prefix_and_absolute_escape(
    monkeypatch, tmp_path,
):
    import biliscribe.web.server as server

    output_root = tmp_path / "output"
    prefix_sibling = tmp_path / "output-sibling"
    outside = tmp_path / "outside"
    requested = [
        outside,
        output_root / "inside" / ".." / "nested",
        prefix_sibling,
        outside / "nested",
    ]
    created = []

    class FakeJobs:
        def create(self, urls, **kwargs):
            created.append((urls, kwargs))
            return "should-not-created"

    monkeypatch.setattr(server, "OUTPUT_DIR", output_root)
    monkeypatch.delenv("BILISCRIBE_WEB_ALLOWED_ROOTS", raising=False)
    monkeypatch.setattr(server, "JobManager", lambda: FakeJobs())
    monkeypatch.setattr(server, "load_credentials", lambda: {"cookies": {}})
    client = TestClient(server.create_app())

    for out_dir in requested:
        response = client.post(
            "/api/extract",
            json={
                "urls": "https://www.bilibili.com/video/BV11gYd6UEPv/",
                "out_dir": str(out_dir),
            },
        )
        assert response.status_code == 400, out_dir
        assert response.json()["error"] == "invalid_output_directory"

    assert created == []
