# audio/ (로컬 전용 — 오디오 파일은 git에 커밋하지 않습니다)

`*.wav` / `*.mp3` 는 `.gitignore` 대상이라 이 폴더의 실제 오디오 파일은 저장소에 들어가지 않습니다.
빌드하려면 아래 파일을 로컬에 준비하세요.

| 파일 | 만드는 방법 |
|---|---|
| `gen_bgm.wav` | AI 음악 생성 도구(media-generation `music`)로 만든 EP.01 인스트루멘탈 베드. **44.1 kHz · 16-bit · stereo WAV**로 저장해 이 경로에 둔다. (EP.01 원본: 100 BPM, 첫 비트 절대시각 0.266 s) |
| `gen_bgm.mp3` | 위 베드의 mp3 원본(보관용, 선택) |
| `bgm_final.wav` | `python3 engine/audio2.py` 실행 결과 — 베드를 컷(2.4/7.2/12.0/16.8/21.6/26.4 s)에 맞춰 30.967 s로 잘라 SFX·마스터링을 입힌 최종 트랙 |
| `bgm.wav` | `python3 engine/audio.py` 실행 결과 — 외부 샘플 없이 numpy/scipy로 합성한 대체 트랙(32.4 s). AI 베드가 없을 때 임시로 쓸 수 있으나 EP.01 컷·929프레임 타임라인과는 비트 정렬이 되어 있지 않음 |
