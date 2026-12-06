# ytaudio-script
"""유튜브 링크에서 음원(m4a) 또는 영상(mp4)을 받아 저장한다.

아이패드 a-Shell 앱에서 단축어로 실행하도록 만들었다:
    python3 ~/Documents/ytaudio.py "유튜브 링크"            → ~/Documents/음원
    python3 ~/Documents/ytaudio.py --video "유튜브 링크"    → ~/Documents/영상

실행할 때마다 이 스크립트 자신과 yt-dlp를 최신 버전으로 업데이트한다.
"""
import os
import re
import runpy
import sys
from pathlib import Path

MARKER = "# ytaudio-script"
SELF_URL = "https://raw.githubusercontent.com/hokojo0824-code/yt-audio-ipad/main/ytaudio.py"

OUT_DIR = Path.home() / "Documents" / "음원"
VIDEO_DIR = Path.home() / "Documents" / "영상"

AUDIO_FORMAT = "bestaudio[ext=m4a]"  # 원본 음질 그대로, 변환 없음
# 화질은 format_sort로 고른다: 상한(res:N) 이하에서 가장 높은 해상도,
# 같은 해상도면 H.264 우선. 영상이 상한보다 낮으면 그 영상의 최대 화질.
# H.264가 아닌 영상(1080p 초과 VP9·AV1 등)은 받은 뒤 HEVC로 변환한다.
VIDEO_FORMAT = "bv*+ba[ext=m4a]/bv*+ba/b"
MAX_HEIGHT = 2160  # "최대화질"의 상한(4K)
QUALITY_CHOICES = (360, 480, 720, 1080, 1440, 2160)
# 맥 단축어의 "셸 스크립트 실행"은 PATH가 짧아서 Homebrew의 ffmpeg를 못 찾는다.
TOOL_DIRS = ("/opt/homebrew/bin", "/usr/local/bin")
LOW_RES = 720  # 이보다 낮으면 저화질 안내

_URL_RE = re.compile(
    r"https?://(?:www\.|m\.|music\.)?(?:youtube\.com|youtu\.be)/[A-Za-z0-9\-._~:/?#@!$&'()*+,;=%]*",
    re.IGNORECASE,
)


def extract_url(text: str) -> str:
    """공유 텍스트에서 첫 번째 유튜브 링크를 꺼낸다."""
    match = _URL_RE.search(text or "")
    if not match:
        raise ValueError(f"유튜브 링크를 찾지 못했어요: {text!r}")
    return match.group(0).rstrip(").,!?;:'")


def parse_quality(label) -> "int | None":
    """단축어에서 고른 화질 이름 → 최대 높이. 최대화질이거나 모르는 값이면 None."""
    digits = re.sub(r"\D", "", str(label or ""))
    return int(digits) if digits and int(digits) in QUALITY_CHOICES else None


def build_options(out_dir: Path, with_id: bool = False, video: bool = False, max_height=None,
                  quiet: bool = False) -> dict:
    base = "%(title)s (%(height)sp)" if video else "%(title)s"  # 영상은 화질별로 따로 저장
    name = f"{base} [%(id)s].%(ext)s" if with_id else f"{base}.%(ext)s"
    opts = {
        "format": VIDEO_FORMAT if video else AUDIO_FORMAT,
        "outtmpl": str(out_dir / name),
        "noplaylist": True,
        "windowsfilenames": True,  # 파일 앱에서 문제되는 문자 정리
        "trim_file_name": 120,
    }
    if video:
        opts["merge_output_format"] = "mp4"  # 합치기는 a-Shell 내장 ffmpeg가 한다
        opts["format_sort"] = [f"res:{max_height or MAX_HEIGHT}", "vcodec:h264"]
    if quiet:
        opts.update(quiet=True, no_warnings=True, noprogress=True)
    return opts


def add_tool_paths() -> None:
    """있는 도구 폴더(Homebrew 등)를 PATH 앞에 붙인다. 이미 있으면 그대로."""
    parts = os.environ.get("PATH", "").split(os.pathsep)
    extra = [d for d in TOOL_DIRS if os.path.isdir(d) and d not in parts]
    os.environ["PATH"] = os.pathsep.join(extra + parts)


def friendly_error(exc: Exception) -> str:
    msg = str(exc)
    low = msg.lower()
    if "sign in to confirm" in low or "not a bot" in low:
        return "유튜브가 잠시 다운로드를 막았어요. 몇 분 뒤에 다시 시도해 주세요. (다음 실행 때 도구가 자동 업데이트돼요)"
    if "requested format is not available" in low:
        return "이 영상은 받을 수 있는 형식(m4a 음원 / mp4 영상)을 제공하지 않아요."
    if any(k in low for k in ("video unavailable", "private video", "members-only", "confirm your age", "age-restricted")):
        return "지금 볼 수 없는 영상이에요. (비공개·삭제·연령 제한·멤버십 전용일 수 있어요)"
    if any(k in low for k in ("unable to download webpage", "timed out", "network", "connection", "resolve")):
        return "인터넷 연결을 확인하고 다시 시도해 주세요."
    first_line = msg.strip().splitlines()[0] if msg.strip() else type(exc).__name__
    return f"받지 못했어요. 잠시 후 다시 시도해 주세요.\n(원인: {first_line})"


# --- 자동 업데이트 -------------------------------------------------------------

def _fetch(url: str) -> str:
    from urllib.request import urlopen

    with urlopen(url, timeout=10) as resp:
        return resp.read().decode("utf-8")


def self_update(path: Path, fetch=_fetch) -> bool:
    """GitHub의 최신 스크립트로 자기 자신을 바꾼다. 바꿨으면 True.

    받은 내용이 이 스크립트가 아니거나(오류 페이지 등) 문법이 깨졌으면 건드리지 않는다.
    """
    try:
        new = fetch(SELF_URL)
        if not new.startswith(MARKER):
            return False
        compile(new, str(path), "exec")
        if path.read_text(encoding="utf-8") == new:
            return False
        tmp = path.with_name(path.name + ".new")
        tmp.write_text(new, encoding="utf-8")
        os.replace(tmp, path)
        return True
    except Exception:
        return False


def pip_args() -> list:
    """맥에서는 전용 가상환경(venv) 안에서 돌기 때문에 --user를 쓰면 안 된다."""
    in_venv = sys.prefix != sys.base_prefix
    return ["install", *([] if in_venv else ["--user"]), "--upgrade", "--quiet", "yt-dlp"]


def update_ytdlp() -> bool:
    """yt-dlp를 최신으로 올린다. pip를 프로세스 안에서 직접 호출한다.

    pip는 설치 중 '다른 모듈을 불러오는지' 감시하는 장치를 남겨서, 이후 yt-dlp를
    불러올 때 DEPRECATION 경고를 잔뜩 찍는다. 끝나면 그 장치를 걷어내고 pip 로그를 끈다.
    """
    import logging

    meta_path = list(sys.meta_path)
    try:
        from pip._internal.cli.main import main as pip_main

        return pip_main(pip_args()) == 0
    except BaseException:  # pip가 SystemExit을 던질 수도 있음
        return False
    finally:
        sys.meta_path[:] = meta_path
        logging.getLogger("pip").setLevel(logging.ERROR)


# --- 영상 변환 ----------------------------------------------------------------

def needs_hevc(info: dict) -> bool:
    """H.264가 아닌 영상(VP9·AV1)은 호환성을 위해 HEVC로 바꾼다."""
    vcodec = info.get("vcodec") or ""
    return bool(vcodec) and vcodec != "none" and not vcodec.startswith("avc1")


def hevc_bitrate(height) -> str:
    if height and height >= 2160:
        return "20M"
    if height and height >= 1440:
        return "12M"
    return "8M"


def convert_to_hevc(ydl, path: Path, height) -> Path:
    """애플 하드웨어 인코더(아이패드·맥)로 HEVC 변환. 성공해야만 원본을 바꾼다."""
    from yt_dlp.postprocessor.ffmpeg import FFmpegPostProcessor

    tmp = path.with_name(path.stem + ".converting.mp4")
    try:
        FFmpegPostProcessor(ydl).run_ffmpeg(
            str(path), str(tmp),
            ["-c:v", "hevc_videotoolbox", "-b:v", hevc_bitrate(height), "-tag:v", "hvc1", "-c:a", "copy"],
        )
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()
    return path


# --- 실행 ---------------------------------------------------------------------

def main(argv: list) -> int:
    video = "--video" in argv
    quiet = "--quiet" in argv  # 맥 단축어 알림용: 결과 한 줄만 출력
    argv = [a for a in argv if a not in ("--video", "--quiet")]
    say = (lambda *a: None) if quiet else print
    max_height = None
    if "--quality" in argv:
        i = argv.index("--quality")
        max_height = parse_quality(argv[i + 1] if i + 1 < len(argv) else "")
        del argv[i:i + 2]
    try:
        url = extract_url(" ".join(argv))
    except ValueError:
        print("유튜브 링크를 넣어 주세요.\n사용법: python3 ytaudio.py [--video [--quality 최대화질|1080p|720p]] \"유튜브 링크\"")
        return 2

    add_tool_paths()
    out_dir = VIDEO_DIR if video else OUT_DIR
    if video:
        say(f"🎬 영상 받기를 시작해요… (화질: {f'{max_height}p 이하' if max_height else '최대화질'})")
    else:
        say("🎵 음원 받기를 시작해요…")
    if not update_ytdlp():
        say("(도구 업데이트는 건너뛰었어요)")

    import yt_dlp  # 업데이트 후에 불러와야 새 버전이 쓰인다

    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        with yt_dlp.YoutubeDL(build_options(out_dir, video=video, max_height=max_height, quiet=quiet)) as ydl:
            info = ydl.extract_info(url, download=False)
            path = Path(ydl.prepare_filename(info))
        # 제목이 같은 다른 곡이 이미 있으면 덮어쓰거나 건너뛰지 않도록 영상 ID를 붙인다
        ydl = yt_dlp.YoutubeDL(build_options(out_dir, with_id=path.exists(), video=video,
                                             max_height=max_height, quiet=quiet))
        with ydl:
            ydl.process_ie_result(info, download=True)
            path = Path(ydl.prepare_filename(info))
    except Exception as exc:  # yt-dlp DownloadError 등
        print("❌ " + friendly_error(exc))
        return 1

    height = info.get("height")
    converted = False
    if video and needs_hevc(info):
        say(f"🔧 {height}p 영상을 어디서든 열리는 HEVC로 바꾸는 중이에요…")
        say("   영상 길이 정도 걸려요. a-Shell 화면을 켜두세요.")
        try:
            path = convert_to_hevc(ydl, path, height)
            converted = True
        except Exception as exc:
            print(f"❌ 변환에 실패했어요. 원본 파일은 그대로 남겨뒀어요: {path.name}")
            print(f"(원인: {str(exc).strip().splitlines()[0] if str(exc).strip() else type(exc).__name__})")
            return 1

    summary = ""
    if video and height:
        codec = "HEVC" if converted else "H.264"
        note = " — 고화질 버전이 없어서 저화질로 받았어요" if height < LOW_RES else ""
        summary = f"{height}p {codec}{note}"
    if quiet:
        print(f"✅ 완료! {path.name}" + (f" · {summary}" if summary else ""))
        return 0

    print(f"✅ 완료! {path.name}")
    if video:
        if summary:
            print(f"화질: {summary}")
        print("파일 앱 → a-Shell → 영상 폴더에서 찾을 수 있어요.")
    else:
        print("파일 앱 → a-Shell → 음원 폴더에서 찾을 수 있어요.")
    return 0


if __name__ == "__main__":
    _me = Path(__file__).resolve()
    if self_update(_me):
        if "--quiet" not in sys.argv:
            print("🔄 스크립트를 최신 버전으로 업데이트했어요.")
        sys.exit(runpy.run_path(str(_me))["main"](sys.argv[1:]))
    sys.exit(main(sys.argv[1:]))
