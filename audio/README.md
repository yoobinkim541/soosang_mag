# audio/ (로컬 전용 — 오디오 파일은 git에 커밋하지 않습니다)

`*.wav` / `*.mp3` 는 `.gitignore` 대상이라 이 폴더의 실제 오디오 파일은 저장소에 들어가지 않습니다.
빌드하려면 아래 파일을 로컬에 준비하세요.

| 파일 | 만드는 방법 |
|---|---|
| `gen_bgm.wav` | AI 음악 생성 도구(media-generation `music`)로 만든 EP.01 인스트루멘탈 베드. **44.1 kHz · 16-bit · stereo WAV**로 저장해 이 경로에 둔다. (EP.01 원본: 100 BPM, 첫 비트 절대시각 0.266 s) |
| `gen_bgm.mp3` | 위 베드의 mp3 원본(보관용, 선택) |
| `synth_bed.wav` | `gen_bgm.wav`가 없을 때 빌드가 자동으로 만드는 자체 합성 베드(외부 샘플 없음). 100 BPM, 드롭·아웃트로 위치는 EP.01 원본 베드와 같다 |

최종 트랙은 `out/<ep>/soundtrack.wav`에 만들어진다.
