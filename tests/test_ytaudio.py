import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ytaudio  # noqa: E402

URL = "https://youtu.be/2HprLDlPfx4?si=x"


# --- extract_url ---------------------------------------------------------

def test_extracts_plain_watch_url():
    assert ytaudio.extract_url("https://www.youtube.com/watch?v=abc123") == "https://www.youtube.com/watch?v=abc123"


def test_extracts_short_url():
    assert ytaudio.extract_url(URL) == URL


def test_extracts_url_from_share_text():
    assert ytaudio.extract_url(f"이 노래 들어봐 {URL} 좋다") == URL


def test_extracts_music_and_shorts():
    for u in ("https://music.youtube.com/watch?v=abc", "https://youtube.com/shorts/abc", "https://m.youtube.com/watch?v=abc"):
        assert ytaudio.extract_url(u) == u


def test_extract_url_stops_at_non_url_chars():
    assert ytaudio.extract_url("https://youtu.be/abc좋다") == "https://youtu.be/abc"
    assert ytaudio.extract_url("(https://youtu.be/abc).") == "https://youtu.be/abc"


def test_rejects_non_youtube():
    with pytest.raises(ValueError):
        ytaudio.extract_url("https://vimeo.com/1")


# --- build_options -------------------------------------------------------

def test_options(tmp_path):
    o = ytaudio.build_options(tmp_path)
    assert o["format"] == "bestaudio[ext=m4a]"
    assert o["outtmpl"] == str(tmp_path / "%(title)s.%(ext)s")
    assert o["noplaylist"] is True
    assert o["windowsfilenames"] is True
    assert o["trim_file_name"] == 120


def test_audio_options_have_no_merge(tmp_path):
    assert "merge_output_format" not in ytaudio.build_options(tmp_path)


def test_video_options(tmp_path):
    o = ytaudio.build_options(tmp_path, video=True)
    assert o["format"] == ytaudio.VIDEO_FORMAT
    assert o["merge_output_format"] == "mp4"
    assert o["noplaylist"] is True


# --- friendly_error ------------------------------------------------------

def test_friendly_error_bot_block():
    m = ytaudio.friendly_error(Exception("Sign in to confirm you're not a bot"))
    assert "유튜브가" in m and "다시" in m


def test_friendly_error_format():
    assert "m4a" in ytaudio.friendly_error(Exception("Requested format is not available"))


def test_friendly_error_unavailable():
    for msg in ("Video unavailable", "Private video"):
        assert "볼 수 없는" in ytaudio.friendly_error(Exception(msg))


def test_friendly_error_network():
    for msg in ("Unable to download webpage", "timed out"):
        assert "인터넷" in ytaudio.friendly_error(Exception(msg))


# --- main ----------------------------------------------------------------

class FakeYDL:
    error = None
    info = None
    calls = []

    def __init__(self, opts):
        self.opts = opts

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def extract_info(self, url, download=True):
        FakeYDL.calls.append(url)
        if FakeYDL.error:
            raise FakeYDL.error
        return dict(FakeYDL.info or {"title": "곡", "id": "vid", "ext": "m4a"})

    def process_ie_result(self, info, download=True):
        FakeYDL.downloaded.append(self.prepare_filename(info))
        return info

    def prepare_filename(self, info):
        t = self.opts["outtmpl"]
        return (t.replace("%(title)s", info["title"]).replace("%(id)s", info["id"])
                 .replace("%(ext)s", info["ext"]).replace("%(height)s", str(info.get("height"))))


@pytest.fixture
def fake(monkeypatch, tmp_path):
    import yt_dlp
    FakeYDL.error = None
    FakeYDL.info = None
    FakeYDL.calls = []
    FakeYDL.downloaded = []
    monkeypatch.setattr(yt_dlp, "YoutubeDL", FakeYDL)
    monkeypatch.setattr(ytaudio, "update_ytdlp", lambda: True)
    monkeypatch.setattr(ytaudio, "OUT_DIR", tmp_path / "음원")
    monkeypatch.setattr(ytaudio, "VIDEO_DIR", tmp_path / "영상")
    return tmp_path


def test_main_without_url(capsys):
    assert ytaudio.main([]) == 2
    assert "링크" in capsys.readouterr().out


def test_main_success_prints_path(fake, capsys):
    assert ytaudio.main([URL]) == 0
    out = capsys.readouterr().out
    assert "곡.m4a" in out and "완료" in out
    assert (fake / "음원").is_dir()


def test_main_download_error_returns_1(fake, capsys):
    FakeYDL.error = Exception("Video unavailable")
    assert ytaudio.main([URL]) == 1
    assert "볼 수 없는" in capsys.readouterr().out


def test_update_failure_does_not_block(fake, monkeypatch):
    monkeypatch.setattr(ytaudio, "update_ytdlp", lambda: False)
    assert ytaudio.main([URL]) == 0
    assert FakeYDL.calls == [URL]


def test_same_title_different_video_gets_id_suffix(fake, capsys):
    (fake / "음원").mkdir()
    (fake / "음원" / "곡.m4a").write_bytes(b"old")
    assert ytaudio.main([URL]) == 0
    assert FakeYDL.downloaded == [str(fake / "음원" / "곡 [vid].m4a")]
    assert "곡 [vid].m4a" in capsys.readouterr().out


def test_main_video_mode_saves_to_video_dir(fake, capsys):
    FakeYDL.info = {"title": "뮤비", "id": "vid", "ext": "mp4", "height": 1080}
    assert ytaudio.main(["--video", URL]) == 0
    assert FakeYDL.downloaded == [str(fake / "영상" / "뮤비 (1080p).mp4")]
    out = capsys.readouterr().out
    assert "뮤비 (1080p).mp4" in out and "1080p" in out and "영상 폴더" in out
    assert "저화질" not in out


def test_main_video_low_res_is_flagged(fake, capsys):
    FakeYDL.info = {"title": "옛날영상", "id": "vid", "ext": "mp4", "height": 360}
    assert ytaudio.main(["--video", URL]) == 0
    out = capsys.readouterr().out
    assert "360p" in out and "저화질" in out


def test_main_video_flag_without_url(capsys):
    assert ytaudio.main(["--video"]) == 2


# --- self_update ---------------------------------------------------------

NEW_SRC = "# ytaudio-script\nVERSION = 2\n"


def test_self_update_replaces_when_different(tmp_path):
    f = tmp_path / "ytaudio.py"
    f.write_text("# ytaudio-script\nVERSION = 1\n", encoding="utf-8")
    assert ytaudio.self_update(f, fetch=lambda url: NEW_SRC) is True
    assert f.read_text(encoding="utf-8") == NEW_SRC


def test_self_update_noop_when_same(tmp_path):
    f = tmp_path / "ytaudio.py"
    f.write_text(NEW_SRC, encoding="utf-8")
    assert ytaudio.self_update(f, fetch=lambda url: NEW_SRC) is False


def test_self_update_rejects_broken_download(tmp_path):
    f = tmp_path / "ytaudio.py"
    f.write_text(NEW_SRC, encoding="utf-8")
    for bad in ("<html>404</html>", "# ytaudio-script\ndef (:\n", ""):
        assert ytaudio.self_update(f, fetch=lambda url, b=bad: b) is False
        assert f.read_text(encoding="utf-8") == NEW_SRC


def test_self_update_offline(tmp_path):
    f = tmp_path / "ytaudio.py"
    f.write_text(NEW_SRC, encoding="utf-8")

    def boom(url):
        raise OSError("offline")

    assert ytaudio.self_update(f, fetch=boom) is False


def test_real_file_has_marker():
    src = Path(ytaudio.__file__).read_text(encoding="utf-8")
    assert src.startswith(ytaudio.MARKER)
    assert ytaudio.SELF_URL == "https://raw.githubusercontent.com/hokojo0824-code/yt-audio-ipad/main/ytaudio.py"


# --- 영상 화질 자동 선택 / HEVC 변환 ------------------------------------------

def test_needs_hevc():
    assert ytaudio.needs_hevc({"vcodec": "avc1.640028", "height": 1080}) is False
    assert ytaudio.needs_hevc({"vcodec": "vp09.00.51.08", "height": 2160}) is True
    assert ytaudio.needs_hevc({"vcodec": "av01.0.12M.08", "height": 1440}) is True
    assert ytaudio.needs_hevc({"vcodec": None, "height": 360}) is False


def test_hevc_bitrate():
    assert ytaudio.hevc_bitrate(2160) == "20M"
    assert ytaudio.hevc_bitrate(1440) == "12M"
    assert ytaudio.hevc_bitrate(1080) == "8M"
    assert ytaudio.hevc_bitrate(None) == "8M"


def test_main_4k_converts_to_hevc(fake, monkeypatch, capsys):
    FakeYDL.info = {"title": "4K뮤비", "id": "vid", "ext": "mp4", "height": 2160, "vcodec": "vp09.00.51.08"}
    calls = []
    monkeypatch.setattr(ytaudio, "convert_to_hevc", lambda ydl, path, height: calls.append((path.name, height)) or path)
    assert ytaudio.main(["--video", URL]) == 0
    assert calls == [("4K뮤비 (2160p).mp4", 2160)]
    out = capsys.readouterr().out
    assert "2160p" in out and "HEVC" in out


def test_main_1080_avc_skips_conversion(fake, monkeypatch):
    FakeYDL.info = {"title": "뮤비", "id": "vid", "ext": "mp4", "height": 1080, "vcodec": "avc1.640028"}
    monkeypatch.setattr(ytaudio, "convert_to_hevc", lambda *a: (_ for _ in ()).throw(AssertionError("no convert")))
    assert ytaudio.main(["--video", URL]) == 0


def test_main_conversion_failure_keeps_original(fake, monkeypatch, capsys):
    FakeYDL.info = {"title": "4K뮤비", "id": "vid", "ext": "mp4", "height": 2160, "vcodec": "av01"}

    def fail(ydl, path, height):
        raise RuntimeError("Unknown encoder 'hevc_videotoolbox'")

    monkeypatch.setattr(ytaudio, "convert_to_hevc", fail)
    assert ytaudio.main(["--video", URL]) == 1
    out = capsys.readouterr().out
    assert "변환" in out and "원본" in out


# --- 화질 선택 (--quality) ----------------------------------------------------

def test_parse_quality_labels():
    for label, want in (("최대화질", None), ("max", None), ("1080p", 1080), ("1080", 1080), ("720p", 720), (" 720p ", 720)):
        assert ytaudio.parse_quality(label) == want


def test_parse_quality_unknown_falls_back_to_max():
    assert ytaudio.parse_quality("4k?") is None


def test_video_options_with_limit(tmp_path):
    o = ytaudio.build_options(tmp_path, video=True, max_height=720)
    assert o["format"] == "bv*+ba[ext=m4a]/bv*+ba/b"
    assert o["format_sort"] == ["res:720", "vcodec:h264"]


def test_video_options_max(tmp_path):
    o = ytaudio.build_options(tmp_path, video=True)
    assert o["format_sort"] == ["res:2160", "vcodec:h264"]


def test_main_passes_quality(fake, monkeypatch):
    seen = []
    real = ytaudio.build_options
    monkeypatch.setattr(ytaudio, "build_options", lambda *a, **k: seen.append(k.get("max_height")) or real(*a, **k))
    FakeYDL.info = {"title": "뮤비", "id": "vid", "ext": "mp4", "height": 720, "vcodec": "avc1"}
    assert ytaudio.main(["--video", "--quality", "720p", URL]) == 0
    assert seen and all(h == 720 for h in seen)


def test_quality_value_not_mistaken_for_url_text(fake):
    FakeYDL.info = {"title": "뮤비", "id": "vid", "ext": "mp4", "height": 1080, "vcodec": "avc1"}
    assert ytaudio.main(["--video", "--quality", "1080p", URL]) == 0
    assert FakeYDL.calls == [URL]


# --- pip 경고 정리 / 화질별 파일 이름 ------------------------------------------

def test_update_ytdlp_removes_pip_import_hooks(monkeypatch):
    import pip._internal.cli.main as pipmain

    class Hook:
        def find_spec(self, *a, **k):
            return None

    before = list(sys.meta_path)

    def fake_pip(args):
        sys.meta_path.insert(0, Hook())
        return 0

    monkeypatch.setattr(pipmain, "main", fake_pip)
    assert ytaudio.update_ytdlp() is True
    assert sys.meta_path == before
    import logging
    assert logging.getLogger("pip").level >= logging.ERROR


def test_video_filename_includes_quality(tmp_path):
    o = ytaudio.build_options(tmp_path, video=True)
    assert o["outtmpl"] == str(tmp_path / "%(title)s (%(height)sp).%(ext)s")
    o = ytaudio.build_options(tmp_path, video=True, with_id=True)
    assert o["outtmpl"] == str(tmp_path / "%(title)s (%(height)sp) [%(id)s].%(ext)s")


def test_audio_filename_unchanged(tmp_path):
    assert ytaudio.build_options(tmp_path)["outtmpl"] == str(tmp_path / "%(title)s.%(ext)s")


# --- 맥 지원 -----------------------------------------------------------------

def test_pip_args_use_user_outside_venv(monkeypatch):
    monkeypatch.setattr(sys, "prefix", "/usr")
    monkeypatch.setattr(sys, "base_prefix", "/usr")
    assert "--user" in ytaudio.pip_args()


def test_pip_args_skip_user_inside_venv(monkeypatch):
    monkeypatch.setattr(sys, "prefix", "/Users/me/.ytaudio/venv")
    monkeypatch.setattr(sys, "base_prefix", "/opt/homebrew/opt/python")
    assert "--user" not in ytaudio.pip_args()
    assert ytaudio.pip_args()[-1] == "yt-dlp"


def test_add_tool_paths_prepends_existing_dirs(tmp_path, monkeypatch):
    brew = tmp_path / "homebrew" / "bin"
    brew.mkdir(parents=True)
    monkeypatch.setattr(ytaudio, "TOOL_DIRS", (str(brew), str(tmp_path / "missing")))
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    ytaudio.add_tool_paths()
    import os
    assert os.environ["PATH"] == f"{brew}:/usr/bin:/bin"
    ytaudio.add_tool_paths()  # 두 번 불러도 중복 없음
    assert os.environ["PATH"].count(str(brew)) == 1


def test_quiet_options(tmp_path):
    o = ytaudio.build_options(tmp_path, video=True, quiet=True)
    assert o["quiet"] is True and o["no_warnings"] is True and o["noprogress"] is True
    assert "quiet" not in ytaudio.build_options(tmp_path)


def test_main_quiet_prints_only_result(fake, capsys):
    FakeYDL.info = {"title": "뮤비", "id": "vid", "ext": "mp4", "height": 1080, "vcodec": "avc1"}
    assert ytaudio.main(["--quiet", "--video", "--quality", "1080p", URL]) == 0
    lines = [l for l in capsys.readouterr().out.splitlines() if l.strip()]
    assert lines == ["✅ 완료! 뮤비 (1080p).mp4 · 1080p H.264"]


def test_main_quiet_error_still_printed(fake, capsys):
    FakeYDL.error = Exception("Video unavailable")
    assert ytaudio.main(["--quiet", URL]) == 1
    out = capsys.readouterr().out
    assert out.startswith("❌") and "볼 수 없는" in out
