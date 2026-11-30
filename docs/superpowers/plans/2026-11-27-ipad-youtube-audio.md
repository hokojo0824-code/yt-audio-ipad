# 아이패드 유튜브 음원 받기 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 아이패드 공유 시트에서 유튜브 링크를 받아 원본 m4a를 `~/Documents/음원/`에 저장하는 a-Shell용 스크립트와 설정 안내.

**Architecture:** 단일 Python 파일 `ytaudio.py`가 yt-dlp를 라이브러리로 호출. 순수 함수(링크 정리, 옵션 생성, 오류 문구)는 pytest로 검증하고, 다운로드 자체는 `yt_dlp.YoutubeDL`을 mock해서 검증. iOS 단축어가 a-Shell의 "Execute Command"로 `python3 ~/Documents/ytaudio.py "<URL>"` 실행.

**Tech Stack:** Python 3 (a-Shell 내장), yt-dlp, pytest(개발용).

**Spec:** `docs/superpowers/specs/2026-11-27-ipad-youtube-audio-design.md`

## Global Constraints
- 형식: `bestaudio[ext=m4a]` 만. 대체 형식·변환 없음, ffmpeg 불필요.
- 저장 위치: `Path.home() / "Documents" / "음원"` (없으면 생성).
- 파일 이름 템플릿: `%(title)s.%(ext)s` (영상 ID 붙이지 않음), `windowsfilenames=True`, `trim_file_name=120`.
- `noplaylist=True` — 재생목록 링크여도 영상 하나만.
- subprocess 사용 금지(a-Shell 제약). 업데이트는 `pip._internal.cli.main.main([...])` 프로세스 내 호출.
- 사용자에게 보이는 문구는 모두 한국어.
- 표준 라이브러리 + yt-dlp 외 의존성 없음.

## Review Focus
1. YouTube 앱 공유가 링크 앞뒤에 글자를 붙이는 경우 → 첫 유튜브 URL만 추출 (Task 2 테스트 `test_extracts_url_from_share_text`).
2. 인터넷 끊김/업데이트 실패 → 업데이트만 건너뛰고 다운로드 시도 (Task 2 `test_update_failure_does_not_block`).
3. 유튜브 봇 차단("Sign in to confirm") → 업데이트 권유 한국어 안내 (Task 2 `test_friendly_error_bot_block`).
4. 같은 제목을 두 번 받기 → yt-dlp 기본 동작(이미 있으면 건너뜀) 유지, 안내 출력 (Task 2 `test_main_success_prints_path`에서 경로 출력 확인).
5. 인자 없이 실행(단축어 설정 실수) → 사용법 안내 + 종료코드 2 (Task 2 `test_main_without_url`).

---

### Task 1: 저장소 비우기

**Files:** Delete: `src/`, `package.json`, `package-lock.json`, `README.md`, `.gitignore`(교체)

- [ ] **Step 1:** `git rm -r src package.json package-lock.json README.md .gitignore`
- [ ] **Step 2:** 새 `.gitignore`: `__pycache__/`, `.pytest_cache/`, `*.m4a`
- [ ] **Step 3:** `git ls-files` → `docs/…`와 `.gitignore`만 남았는지 확인
- [ ] **Step 4:** Commit `chore: Claude Buddy 제거하고 저장소 비우기`

### Task 2: `ytaudio.py`

**Files:** Create `ytaudio.py`, `tests/test_ytaudio.py`

**Interfaces (Produces):**
- `OUT_DIR: Path` = `Path.home() / "Documents" / "음원"`
- `extract_url(text: str) -> str` — 유튜브 URL(youtube.com, m.youtube.com, music.youtube.com, youtu.be, shorts 포함) 첫 번째 반환, 없으면 `ValueError("유튜브 링크를 찾지 못했어요: …")`
- `build_options(out_dir: Path) -> dict`
- `friendly_error(exc: Exception) -> str`
- `update_ytdlp() -> bool` — 성공 True, 어떤 예외든 False
- `main(argv: list[str]) -> int` — 0 성공 / 1 다운로드 실패 / 2 사용법 오류. argv 전체를 공백으로 합쳐 `extract_url`에 넘김.

- [ ] **Step 1: 실패하는 테스트 작성** (`tests/test_ytaudio.py`)
  - `test_extracts_plain_watch_url`: `extract_url("https://www.youtube.com/watch?v=abc123")` == 같은 값
  - `test_extracts_short_url`: `"https://youtu.be/2HprLDlPfx4?si=x"` 그대로
  - `test_extracts_url_from_share_text`: `"이 노래 들어봐 https://youtu.be/2HprLDlPfx4?si=x 좋다"` → `"https://youtu.be/2HprLDlPfx4?si=x"`
  - `test_extracts_music_and_shorts`: `music.youtube.com/watch?v=…`, `youtube.com/shorts/…` 통과
  - `test_rejects_non_youtube`: `"https://vimeo.com/1"` → `ValueError`
  - `test_options`: `build_options(tmp_path)`의 `format == "bestaudio[ext=m4a]"`, `outtmpl == str(tmp_path / "%(title)s.%(ext)s")`, `noplaylist is True`, `windowsfilenames is True`, `trim_file_name == 120`
  - `test_friendly_error_bot_block`: 메시지에 `"Sign in to confirm"` → 결과에 `"유튜브가"`와 `"다시"` 포함
  - `test_friendly_error_format`: `"Requested format is not available"` → `"m4a"` 포함
  - `test_friendly_error_unavailable`: `"Video unavailable"`/`"Private video"` → `"볼 수 없는"` 포함
  - `test_friendly_error_network`: `"Unable to download webpage"`/`"timed out"` → `"인터넷"` 포함
  - `test_main_without_url`: `main([]) == 2`
  - `test_main_success_prints_path`: `update_ytdlp`를 True로, `yt_dlp.YoutubeDL`을 fake로 monkeypatch(fake의 `extract_info(url, download=True)`가 `{"title": "곡"}` 반환, `prepare_filename`이 `str(tmp_path/"곡.m4a")` 반환), `OUT_DIR`을 tmp_path로 → `main([url]) == 0`, stdout에 `"곡.m4a"`와 `"완료"`
  - `test_main_download_error_returns_1`: fake `extract_info`가 `Exception("Video unavailable")` → `main([url]) == 1`, stdout에 `"볼 수 없는"`
  - `test_update_failure_does_not_block`: `update_ytdlp`를 False로 → 그래도 다운로드 호출되고 0
- [ ] **Step 2:** `python3 -m pytest tests -q` → import 실패로 FAIL
- [ ] **Step 3: 구현** — `main`은 `import yt_dlp`를 업데이트 *후* 함수 안에서 수행(업데이트된 버전 로드). 순서: 인자 검사 → 안내 출력 → `update_ytdlp()` → `OUT_DIR.mkdir(parents=True, exist_ok=True)` → `YoutubeDL(build_options(OUT_DIR))` 컨텍스트에서 `extract_info(url, download=True)` → `prepare_filename(info)` 경로 출력 + "완료! 파일 앱 → a-Shell → 음원 폴더에서 찾을 수 있어요." 예외는 `friendly_error`로 출력. 파일 끝 `if __name__ == "__main__": sys.exit(main(sys.argv[1:]))`. `friendly_error` 기본값: "받지 못했어요" + 원문 한 줄 + 잠시 후 다시 시도 안내.
- [ ] **Step 4:** `python3 -m pytest tests -q` → 전부 PASS
- [ ] **Step 5:** Commit `feat: 유튜브 링크에서 m4a 음원 받는 a-Shell 스크립트`

### Task 3: README (아이패드 설정 안내)

**Files:** Create `README.md`

- [ ] **Step 1:** 한국어로 작성. 섹션: 무엇을 하는지 / 처음 한 번 설정(① a-Shell 설치 ② `pip install yt-dlp` ③ `ytaudio.py`를 a-Shell의 Documents에 넣기 ④ 단축어 만들기) / 매일 쓰는 법 / 사운드클라우드에 비공개로 올리기 / 안 될 때.
  - ③ 저장소가 비공개라 두 가지 경로 제시: (A) 사파리로 GitHub에서 `ytaudio.py` 열기 → Raw → 공유 → "파일에 저장" → 나의 iPad/a-Shell, (B) 저장소를 공개로 바꾼 경우 a-Shell에 `curl -L -o ~/Documents/ytaudio.py <raw URL>` 한 줄.
  - ④ 단축어: 새 단축어 "음원 받기" → 설정에서 "공유 시트에 표시", 입력 유형 URL·텍스트 → 동작 "a-Shell: Execute Command", 명령 `python3 ~/Documents/ytaudio.py "단축어 입력"`, "Open in app"(앱에서 열기) 켬.
  - 안 될 때: 봇 차단 → 잠시 후 재시도, 자동 업데이트 됨 / JS 런타임 경고는 무시 가능 / 계속 실패 시 이 저장소에 이슈.
- [ ] **Step 2:** 마크다운 미리보기로 명령어 코드블록·링크 확인
- [ ] **Step 3:** Commit `docs: 아이패드 설정과 사용법 안내`, 이후 `git push -u origin claude/busy-hopper-9hth6h`

### 수동 확인 (사용자)
아이패드에서 공유 → "음원 받기" 1회 실행, 파일 앱에 `제목.m4a` 생성 확인.
