# 20years-ago (v0.4.0)

20년 전 오늘의 기록을 분야별로 찾아 날짜 근거를 검수하고, 해당 주제와 연결된 참고 이미지를 찾아 카드뉴스 PNG로 정리하는 로컬 우선 프로젝트입니다.

핵심 흐름은 **텍스트 기록 발견 → 날짜 검수 → 주제별 이미지 검색 → 원고 작성 및 독립 검수 → PNG 생성**입니다. Wikimedia Commons는 사건이나 뉴스 데이터베이스가 아니므로, 더 이상 국가명이나 연도만으로 이미지를 먼저 긁어오지 않습니다.

## 1. 설치 및 실행

Windows 10/11, Python 3.11~3.13, `uv`를 사용합니다.

```powershell
uv sync --extra dev
uv run main.py
```

기존 `.env`와 로컬 SQLite 데이터베이스는 유지됩니다. `image_assets` 테이블에 `category` 및 `related_record_id` 컬럼이 없으면 시작할 때 자동으로 추가합니다.

## 2. OmniRoute 연결 설정

두 LLM 모두 OmniRoute를 사용하는 경우:

```dotenv
OMNIROUTE_API_KEY=발급받은_omniroute_api_key

LLM_BASE_URL=http://127.0.0.1:20128/v1
LLM_MODEL=작성에_사용할_Combo_ID

REVIEW_LLM_BASE_URL=http://127.0.0.1:20128/v1
REVIEW_LLM_MODEL=검수에_사용할_Combo_ID
```

- API Key는 OmniRoute Dashboard의 API Keys 화면에서 발급한 키를 사용합니다.
- `OMNIROUTE_API_KEY` 하나를 작성·검수 모델이 공통으로 사용합니다.
- 기존 `LLM_API_KEY`, `REVIEW_LLM_API_KEY`를 별도로 지정하면 공통 키보다 우선합니다.
- 작성과 검수에는 서로 다른 모델 또는 서로 다른 Combo를 권장합니다.

## 3. 대화형 메뉴

| 메뉴 | 기능 |
|---|---|
| 1. 자동 제작 실행 | 분야별 연대기 텍스트 수집, 선택적 Archive 검색, 날짜 검수, 주제 연결 이미지 검색·다운로드, 원고 생성·독립 검수, PNG 생성 |
| 2. 자료 수집 | 기준일과 분야에 맞는 연대기 텍스트 검색, 선택적 Archive 검색, 수동 Commons 이미지 검색 |
| 3. 최종 카드뉴스 폴더 열기 | 생성된 PNG와 `sources.json` 확인 |
| 4. OmniRoute 모델 연결 점검 | 작성·검수 모델의 실제 추론 요청 확인 |
| 5. 외부 자료 소스 연결 진단 | Wikipedia, Commons, 활성화된 경우 Internet Archive의 HTTPS 연결 확인 |
| 0. 종료 | 프로그램 종료 |

### 외부 네트워크 설정

기본값은 `SOURCE_SSL_VERIFY=true`입니다. 회사 PC의 SSL 검사 인증서 때문에 연결이 실패하고, 신뢰하는 사내망에서만 임시로 우회해야 하는 경우에는 다음 설정을 사용할 수 있습니다.

```dotenv
SOURCE_SSL_VERIFY=false
```

이 설정은 서버 인증서와 호스트 이름 검증을 생략합니다. HTTPS 통신은 유지되지만 위장 서버나 중간자 가로채기를 탐지하지 못할 수 있으므로 신뢰하는 네트워크에서만 사용하세요. 경고는 프로세스당 한 번 표시됩니다.

회사 방화벽에서 `archive.org` 연결이 차단된 경우:

```dotenv
ENABLE_INTERNET_ARCHIVE=false
```

이렇게 하면 Archive 요청만 건너뛰고 Wikipedia와 Commons는 계속 사용합니다. `SOURCE_SSL_VERIFY=false`는 TCP 연결 차단을 해결하지 않습니다.

선택 가능한 프록시 및 타임아웃 설정:

```dotenv
HTTPS_PROXY=http://proxy.company.local:8080
HTTP_PROXY=http://proxy.company.local:8080

SOURCE_CONNECT_TIMEOUT_SECONDS=10
SOURCE_READ_TIMEOUT_SECONDS=30
SOURCE_IMAGE_READ_TIMEOUT_SECONDS=60
```

Wikipedia와 Commons API는 각각 다른 호스트이므로 메뉴 5에서 별도로 진단합니다. `COMMONS_USER_AGENT`는 프로젝트 식별 정보와 연락 가능한 프로젝트 URL을 포함해야 합니다. 기본값은 프로젝트 GitHub 이슈 주소를 사용합니다.

## 4. 텍스트 자료 수집 방식

### 자동 제작 메뉴 1

1. 선택한 분야의 날짜별·연도별 연대기 페이지를 Wikipedia API로 수집합니다.
2. `ENABLE_INTERNET_ARCHIVE=true`인 경우에만 Internet Archive 검색을 추가 실행합니다.
3. 검색한 텍스트는 바로 사실로 확정하지 않고 `PENDING` 후보로 저장합니다.
4. 작성 모델과 검수 모델이 제목, 본문, 사건일, 기간 메타데이터를 독립적으로 분류합니다.
5. 두 모델의 날짜 분류가 일치하고 날짜 필드 조건도 맞는 자료만 원고 생성에 사용할 수 있습니다.
6. 날짜 검수를 통과한 주제 중 최대 3개를 골라 제목을 검색어로 Commons 이미지를 찾습니다.
7. 각 이미지는 `related_record_id`로 원본 텍스트 기록과 연결합니다. 자동 제작은 선택 분야와 검수 통과 기록에 연결된 이미지만 다운로드합니다.
8. 작성 모델이 5~8장 원고를 작성하고, 검수 모델이 사실·날짜·출처·이미지 연결을 독립 검토합니다.
9. 검수를 통과한 원고만 PNG로 렌더링합니다. 중간 자료가 부족하면 억지로 카드를 만들지 않습니다.

### 분야별로 확인하는 연대기 페이지

| 분야 | 주요 페이지 |
|---|---|
| 역사·사건 | `December 4`, `2006 in South Korea` |
| 음악 | `2006 in South Korean music`, `2006 in music` |
| 방송·연예 | `List of South Korean films of 2006`, `2006 in video games` |
| 스포츠 | `December 2006 in sports`, `2006 in South Korean football`, `2006 in sports` |
| 기술·IT | `2006 in science` |
| 생활·트렌드 | `2006 in South Korea`, `2006 in South Korean music`, `2006 in music` |

일반적인 `December 4` 연표는 역사 분야에서만 사용하고, 음악·스포츠·연예 등은 해당 분야의 연대기 페이지를 사용해 동일 사건이 여러 분야에 중복 유입되는 것을 줄입니다. 이 페이지 목록은 공개 연대기에서 날짜별 후보를 찾기 위한 출발점입니다. 분야별로 페이지의 기록량과 날짜 정밀도가 다릅니다. 어떤 페이지에도 목표 날짜의 항목이 없다면 해당 분야 수집 결과가 0개일 수 있습니다. 존재하지 않는 이벤트를 추측하거나 다른 날짜의 사건으로 채우지 않습니다.

Wikipedia는 공동 편집되는 2차 자료입니다. 현재 수집기는 페이지 본문에 적힌 날짜·제목·요약을 후보로 가져오며, 링크된 원문 기사나 참고문헌 URL을 자동으로 열어 검증하지는 않습니다. 두 LLM 검수도 제공된 메타데이터를 기준으로 하므로 최종 카드의 사실과 출처 링크는 사람이 확인해야 합니다.

### 메뉴 2 수동 수집

메뉴 2는 선택된 날짜와 분야의 Wikipedia 연대기 페이지를 검색합니다. 검색 키워드는 Internet Archive 추가 검색과 수동 Commons 이미지 검색에 사용됩니다.

수동 Commons 검색 이미지는 특정 텍스트 기록과 자동 연결되지 않습니다. 따라서 이미지 저장소에는 들어갈 수 있지만, 자동 카드뉴스에는 사용되지 않습니다. 자동 카드에 사용할 이미지는 메뉴 1의 주제별 검색을 통해 텍스트 기록과 연결되어야 합니다.

## 5. 날짜 분류 기준

- `EXACT`: 사건·발매·경기·개봉일이 기준일과 정확히 일치
- `PERIOD`: 출처가 제시한 기간에 기준일이 포함됨
- `YEAR_ONLY`: 연도만 확인됨
- `UNKNOWN` 또는 모델 불일치: 원고 생성에서 제외하거나 보류

`published_at`(게시일)을 `event_date`(실제 발생일)로 대체하지 않습니다. 연도·기간 자료는 카드 문구에도 해당 범위를 표시합니다.

월간 페이지의 `December` 항목이나 `1–4 March`와 같은 기간 항목은 정확한 하루의 사건이라고 표현하지 않고 기간 자료로 처리합니다.

## 6. 이미지 및 라이선스

- Commons는 텍스트 주제 제목으로만 검색합니다. 한국·2006·history와 같은 일반 키워드만으로 수집한 이미지가 자동 카드에 들어가지 않습니다.
- 이미지마다 분야와 원본 텍스트 기록 ID를 저장합니다. 다른 분야·다른 사건에 연결된 이미지가 섞이지 않도록 원고 검증에서도 연결 관계를 검사합니다.
- 자동 다운로드는 Public Domain/CC0/CC BY/CC BY-SA allowlist 기준입니다. NC/ND/GFDL/미확인 라이선스는 자동 다운로드 대상에서 제외합니다.
- 이미지 촬영일이 검증되지 않았으면 카드에 `자료 이미지 · 촬영일 미확인`을 자동 표시합니다. 실제 사건 당일의 현장 사진처럼 표현하지 않습니다.
- 최종 카드뉴스에서 사진의 주제 적합성, 저작자, 라이선스 조건을 확인하세요. CC BY-SA 등의 조건은 별도로 준수해야 합니다.

## 7. CSV 입력

BIGKinds 등에서 합법적으로 내보낸 CSV는 다음 경로에 분야별로 넣을 수 있습니다.

```text
data/inbox/
  history.csv
  music.csv
  entertainment.csv
  sports.csv
  technology.csv
  lifestyle.csv
```

자동 제작 시 선택 분야의 CSV를 함께 가져옵니다. CSV 행도 즉시 승인하지 않고 두 LLM의 날짜 분류와 필드 검증을 거칩니다.

## 8. 결과물

```text
data/
  20years.db
  inbox/
  images/
  cards/
    YYYY-MM-DD/
      category/
        01.png
        02.png
        ...
        sources.json
```

`sources.json`에는 카드별 텍스트 근거, 원문 페이지 링크, 연결된 이미지, 이미지 저작자 및 라이선스 정보를 기록합니다.

## 9. 현재 한계와 다음 확장

현재 Wikipedia의 연대기 페이지를 이용해 날짜 후보를 발견하는 단계입니다. 특히 생활·트렌드와 일부 음악·기술 분야는 하루 단위 공개 기록이 부족할 수 있습니다. 정확한 소재를 안정적으로 늘리려면 한국 언론 아카이브, 음원 차트, 방송 편성표, 경기 결과, 제품 출시 기록 등 분야별 전문 자료원을 추가해야 합니다.

아직 포함되지 않은 기능:
- 원문 링크와 참고문헌을 열어 확인하는 독립 웹 검증기
- Threads 자동 발행
- 관리자 웹사이트
- ComfyUI 영상 생성
