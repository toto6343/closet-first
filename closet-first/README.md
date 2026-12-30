# 옷장부터: 내 옷 먼저 보고, AI가 꼽은 브랜드는 그다음

패딩, 코트, 니트, 정장을 사려는 이유와 집에 있는 옷의 상태를 고르면 **입기, 세탁, 손질, 빌리기, 사기** 중 하나로 알려 주고 바로 할 일까지 이어 줍니다. 판정 아래에는 AI 6곳의 추천 답변에서 센 숫자를 측정 주, 원문 링크와 함께 보여 줍니다.

## 판정 방법
판정은 `src/rules.js` 의 규칙이 정합니다. GenRank.com 데이터는 판정의 이유와 근거로 씁니다.

| 집에 있는 옷 | 판정 | 다음 할 일 |
|---|---|---|
| 멀쩡함, 1년 넘게 안 입음 | 입기 | 30일 미루기 |
| 얼룩이나 냄새 | 세탁 | 세탁 방법, 세탁소에 보낼 말 복사 |
| 보풀, 단추·지퍼 고장, 작은 터짐 | 손질 | 손질 방법, 수선집에 보낼 말 복사 |
| 입을 옷이 없음 | 사기 | 살펴볼 점, 산 옷을 목록에 넣기 |
| 입을 정장이 없고 한두 번만 입음 | 빌리기 | 대여점에 보낼 말 복사 |

- 세탁이나 손질을 한 뒤 "세탁했어요" 같은 버튼을 누르면 입기로 바뀌고, "해 봤지만 안 됐어요"를 누르면 그 옷을 빼고 다시 판정합니다.
- 여러 벌이면 손이 가장 덜 가는 옷으로 판정합니다.
- 사려는 이유가 "번갈아 입으려고"면 멀쩡한 옷이 두 벌 있어야 입기입니다.
- 사려는 이유가 "쓰임이 달라서"면 가진 옷과 상관없이 사기(한두 번 입을 정장은 빌리기)입니다.
- "30일 미루고 달력에 넣기"를 누르면 `closet-first.ics` 파일을 받습니다. 열면 달력에 일정이 추가되고, 그 뒤에는 지워도 됩니다.
- 입력한 옷과 미룬 날짜는 쓰는 사람의 브라우저에만 저장됩니다.

## 실행
Python 3.10 이상이 필요하고, 설치할 패키지는 없습니다. API 키 없이 실행됩니다. 이 폴더에서:

    python build.py
    python -m http.server 8123 --bind 127.0.0.1 --directory docs

브라우저에서 http://localhost:8123 을 엽니다.

## 데이터
출처는 GenRank.com API v2 입니다.

| API 경로 | 쓰는 곳 |
|---|---|
| `/runs` | 측정이 끝난 최신 주 찾기 |
| `/categories/{key}/questions` | 처음 조사할 때 패션·세탁 질문 목록 받기 |
| `/questions/results` | 질문별 AI 답변 받기 |

- 화면에는 질문 13개를 씁니다. 저장소에는 센 숫자(`data/evidence.json`)만 있고 답변 원문과 API 키는 없습니다.
- "AI 몇 곳"은 표시한 주의 답변에서 그 이름을 부른 AI 의 수입니다. 품질이나 판매 순위가 아닙니다. GenRank.com 원문의 점수는 최근 4주 답변을 모은 것이라 숫자와 순서가 다를 수 있습니다.
- "살펴볼 점"은 `content.py` 의 낱말 규칙으로 셉니다.
- "답변 432편" 결과는 낱말로 찾고 걸린 문장을 읽어 확인한 2026년 12월 27일 주의 결과입니다. 자동으로 바뀌지 않으므로, 다시 확인한 뒤 `content.py` 의 `FINDING` 을 고칩니다.

### 직접 새 측정 주로 바꾸기
환경변수 `GENRANK_API_KEY` 를 설정하고 이 폴더에서 실행합니다. (PowerShell)

    python ../closet-data-check/data_check.py fetch --slugs "$(python build.py --slugs)"
    python build.py --refresh

새 주에 빠진 질문은 지난 결과와 그 주 날짜를 그대로 두고 실행 창에 알립니다. 답하지 않은 AI 가 있으면 화면에 실제 답한 수가 나옵니다.

## GitHub Pages 에 올리기
저장소 맨 위의 `.github/workflows/site.yml` 이 시험하고 화면을 만들어 올립니다. 공개 주소도 자동으로 들어갑니다. 처음 한 번만 설정합니다.

1. Settings > Pages > Source 를 `GitHub Actions` 로 바꿉니다.
2. Settings > Secrets and variables > Actions 에 `GENRANK_API_KEY` 를 등록합니다.

월·수요일마다 새 측정 주가 있는지 봅니다. API 는 한 번에 14건을 씁니다. 중간에 실패하면 사이트는 바뀌지 않습니다.

다른 곳에 올릴 때는 `content.py` 의 `SITE_URL` 기본값을 고치고 `python build.py` 를 실행한 뒤 `docs/` 를 올립니다.

## 파일
| 파일 | 내용 |
|---|---|
| content.py | 옷 종류, 질문, 낱말 규칙, 세탁 문구 |
| build.py | 숫자 집계와 화면 만들기 |
| src/rules.js | 판정 규칙, 달력 파일 |
| src/store.js | 브라우저에 저장한 옷 목록 읽기 |
| src/app.js, page.html, 404.html, style.css, icon.svg | 화면 |
| og.py, src/og/ | 공유 그림 만들기와 결과. 옷 종류나 제목을 바꿨을 때만 `python og.py` 로 다시 만듭니다. (Edge 나 Chrome 필요) |
| data/evidence.json | 화면에 쓰는 숫자 |
| docs/ | build.py 가 만드는 결과물 (저장소에는 넣지 않음) |

## 테스트
JavaScript 테스트에는 Node.js 가 필요합니다.

    node --test tests/*.test.mjs
    python -m unittest discover -s tests

## 사용한 도구
- Claude Code: 기획 검토, 코드와 문구 작성, 테스트에 사용했습니다.
- SUIT 글꼴: SIL Open Font License 1.1 (`src/font/LICENSE.txt`)

출처: GenRank.com
