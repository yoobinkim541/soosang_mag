# episodes/2027-01-02/posters/ — 자동 수집한 공식 대표 이미지

`automation/fetch_posters.py`가 각 공모전 **공식 페이지의 `og:image`/`twitter:image`** 를 받아
`NN.jpg`(NN = `data.json` 항목 순번)로 저장한 것입니다. 이미지 저작권은 각 주최 측에 있으며,
공모전 정보 매거진의 **보도·소개 목적 인용**(출처 표기)으로만 씁니다. 주최 측 요청 시 즉시 교체·삭제합니다.

| # | 공모전 | 파일 | 원본 해상도 | 크기 | 이미지 URL | 페이지 URL | 수집 시각 |
|---|---|---|---|---|---|---|---|
| 01 | 뉴테이크 AI 영상 공모전 NEW TAKE ON AI | `01.jpg` | 1920x1080 | 219KB | https://cdn.aikive.com/public/images/01a207ca-53d9-72c9-ad63-6916e08f0f9d.png | https://aikive.com/event/801d4e8cf26949ddba0ed968517f1e05 | 2027-01-02 01:34 |
| 02 | Picsart × Seedance 2.6 AI 영상 챌린지 | `02.jpg` | 1200x1200 | 143KB | https://pcdn.picsart.com/cms-uploads/7691caae-f477-4992-b3d6-92d86b29dfd6.png | https://picsart.com/challenges/picsart-x-seedance-26-my-best-creation-6b292c3ffc49c0cd042b5f66/ | 2027-01-02 01:34 |
| 03 | 제1회 AIMMOVIE AI Film Awards | `03.jpg` | 2400x1260 | 96KB | https://awards.aimmovie.com/images/og.jpeg | https://awards.aimmovie.com/ | 2027-01-02 01:34 |
| 04 | Cheer with Miora 연말 AI 영상 공모전 | `04.jpg` | 1200x630 | 188KB | https://static.d.gtimg.com/miora-public/share-og.jpg | https://miora.design/arena/activity/7 | 2027-01-02 01:34 |

## 받지 못한 항목(엔진이 강조색 판으로 대체)

| # | 공모전 | 사유 | 페이지 URL |
|---|---|---|---|
| 05 | GenRank.com 개발·영상 공모전 | 페이지 HTTP 403 / 대체 URL(https://linkareer.com/activity/372069): 해상도 낮음(740x925, 긴 변 1000px 이상 필요) | https://www.genrank.com/ko-kr/contest |
