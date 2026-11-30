# 영상 화질 자동 선택 + 스크립트 자동 업데이트 — 설계 (작은 작업)

## 배경
- `--video` 가 H.264 1080p까지만 받음. 사용자는 편집(후속 처리)용으로 호환성 + 고화질을 원함.
- 2026-11-30 아이패드 a-Shell 테스트: 4K(VP9/AV1) 다운로드 후 `ffmpeg -c:v hevc_videotoolbox -b:v 20M -tag:v hvc1` 변환 성공, 3:51 영상 speed 1.26x(약 3분), decode error 0.
- 기능을 바꿀 때마다 아이패드에서 파일을 수동으로 덮어쓰는 게 번거로움.

## 결정
- 영상: 1080p 초과(최대 2160p)가 있으면 그걸 받아 HEVC(videotoolbox)로 변환, 없으면 H.264 ≤1080p를 변환 없이. 비트레이트 2160p 20M / 1440p 12M / 그 외 8M.
- 변환 실패 시 원본(VP9/AV1)은 남기고 실패 안내, 종료코드 1.
- 자기 업데이트: 실행 시 `raw.githubusercontent.com/hokojo0824-code/yt-audio-ipad/main/ytaudio.py` 를 받아,
  첫 줄 표식(`# ytaudio-script`) + 문법 검사를 통과하고 내용이 다를 때만 원자적으로 교체 후 새 코드로 재실행. 실패하면 기존 버전으로 실행.
- 이를 위해 기록이 깨끗한 새 공개 저장소 `yt-audio-ipad` 로 이전(기존 `claude` 저장소 기록엔 개인 이메일이 있어 비공개 유지).

## Claude의 판단
- ffmpeg 호출은 yt-dlp의 `FFmpegPostProcessor.run_ffmpeg` 재사용 — a-Shell에서 yt-dlp의 병합(같은 경로)이 동작하는 것을 확인했기 때문.
- 8K 영상은 4K로 받음(용량·변환 시간).
- `main` 브랜치 = 배포. 올라가는 즉시 모든 아이패드에 반영됨.
