#!/bin/bash
# 맥에서 유튜브 음원·영상 받기를 쓸 수 있게 한 번에 설치한다. 여러 번 실행해도 안전하다.
#   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/hokojo0824-code/yt-audio-ipad/main/setup-mac.sh)"
set -euo pipefail

HOME_DIR="$HOME/.ytaudio"
VENV="$HOME_DIR/venv"
SCRIPT="$HOME/Documents/ytaudio.py"
RUN="$HOME_DIR/run"
RAW="https://raw.githubusercontent.com/hokojo0824-code/yt-audio-ipad/main"

say() { printf '\n\033[1m%s\033[0m\n' "$*"; }

if [ "$(uname)" != "Darwin" ]; then
  echo "이 설치 스크립트는 맥 전용이에요." >&2
  exit 1
fi

# 1) Homebrew (맥용 프로그램 설치 도구)
if ! command -v brew >/dev/null 2>&1; then
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do
    [ -x "$b" ] && eval "$("$b" shellenv)" && break
  done
fi
if ! command -v brew >/dev/null 2>&1; then
  say "① Homebrew를 설치해요. 맥 로그인 비밀번호를 물어보면 입력해 주세요(입력해도 화면엔 안 보여요)."
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do
    [ -x "$b" ] && eval "$("$b" shellenv)" && break
  done
else
  say "① Homebrew는 이미 있어요."
fi

# 2) ffmpeg(영상 합치기·변환)와 Python
say "② ffmpeg와 Python을 설치해요. 몇 분 걸릴 수 있어요."
brew install ffmpeg python3

# 3) 이 스크립트 전용 공간(venv)에 yt-dlp 설치
say "③ 다운로드 도구(yt-dlp)를 설치해요."
mkdir -p "$HOME_DIR"
if [ ! -x "$VENV/bin/python" ]; then
  "$(brew --prefix)/bin/python3" -m venv "$VENV"
fi
"$VENV/bin/python" -m pip install --quiet --upgrade pip yt-dlp

# 4) 스크립트 받기 (이후엔 실행할 때마다 자동 업데이트)
say "④ 스크립트를 받아요."
mkdir -p "$HOME/Documents"
curl -fsSL "$RAW/ytaudio.py" -o "$SCRIPT"

# 5) 단축어가 부를 실행 파일. 알림에 결과만 보이도록 마지막 몇 줄만 넘기고, 항상 성공으로 끝낸다.
cat > "$RUN" <<EOF
#!/bin/bash
"$VENV/bin/python" "$SCRIPT" --quiet "\$@" 2>&1 | tail -n 3
exit 0
EOF
chmod +x "$RUN"

# 6) 확인
say "⑤ 설치 확인"
ok=1
"$VENV/bin/python" -c "import yt_dlp" && echo "  ✅ yt-dlp" || { echo "  ❌ yt-dlp"; ok=0; }
command -v ffmpeg >/dev/null && echo "  ✅ ffmpeg" || { echo "  ❌ ffmpeg"; ok=0; }
if ffmpeg -hide_banner -encoders 2>/dev/null | grep -q hevc_videotoolbox; then
  echo "  ✅ HEVC 하드웨어 변환"
else
  echo "  ⚠️  HEVC 하드웨어 변환을 못 찾았어요(1080p·720p는 문제없어요)"
fi
head -1 "$SCRIPT" | grep -q "^# ytaudio-script" && echo "  ✅ 스크립트" || { echo "  ❌ 스크립트"; ok=0; }

if [ "$ok" = 1 ]; then
  say "🎉 설치 끝! 이제 단축어 앱에서 단축어를 만들면 돼요 (README의 '맥에서 쓰기' 참고)."
  echo "단축어에 넣을 명령:  $RUN \"\$@\""
else
  say "설치 중 문제가 있었어요. 위의 ❌ 줄을 캡처해서 알려주세요."
  exit 1
fi
