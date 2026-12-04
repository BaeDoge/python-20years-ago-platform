# 20years-ago (v0.1)

20년 전 오늘의 자료를 수집·정리하고, 출처 및 날짜를 검토한 뒤, 카테고리별 카드뉴스 PNG를 만드는 로컬 우선 Python 프로젝트입니다.

> 현재 범위: 수집 → 정제·중복제거 → 후보 목록 → LLM 원고 초안 → 카드뉴스 이미지 생성
> 미포함: Threads 자동 발행, 웹사이트, 자동 게시 스케줄러, ComfyUI 영상 생성

## 1. 실행 환경

- Python 3.11 이상 권장 (3.11/3.12 권장, 3.13에서도 기본 테스트 확인)
- Windows 기준 작성
- 인터넷이 필요한 수집원: Wikimedia Commons API, Internet Archive Advanced Search API
- 뉴스 자료는 BIGKinds CSV 내보내기 파일을 가져오는 방식부터 지원합니다.
- 원고 작성은 OpenAI 호환 API(기본 `http://127.0.0.1:20128/v1`), 독립 검수는 로컬 llama-server(기본 `http://127.0.0.1:8080/v1`)를 사용합니다.
- ComfyUI, Threads API, 웹사이트는 아직 연결하지 않았습니다. 실제 이미지 자료 수집과 정형화된 PNG 카드 렌더링에 집중하는 첫 단계입니다.

## 2. 설치

```powershell
cd 20years-ago-v0.1
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

`.env`에서 `LLM_MODEL`, `REVIEW_LLM_MODEL`, `FONT_PATH`, 두 API URL을 실제 환경에 맞게 설정합니다. `run.bat`가 `src` 경로를 자동으로 지정하므로 아래 명령은 `run.bat` 기준으로 실행할 수 있습니다. `python -m twentyyears.cli`를 직접 사용하려면 먼저 `$env:PYTHONPATH = "$PWD\src"`를 실행하세요. `check-llm`으로 각 서버의 모델 ID를 조회할 수 있습니다.

## 3. 기본 사용 흐름

오늘의 기준 날짜 확인:

```powershell
run.bat target-date
```

`--target-date`를 생략한 원고 생성/목록 조회는 KST 기준 실행일에서 20년을 뺀 날짜를 사용합니다.

### A. 데이터베이스 초기화

```powershell
run.bat init
```

### B. 뉴스 CSV 가져오기

BIGKinds 등 합법적으로 내보낼 수 있는 CSV 파일을 `data/inbox`에 저장한 뒤:

```powershell
run.bat import-csv --file data/inbox/news.csv --category history
```

CSV 열 구조 예시는 `templates/source_template.csv`에서 확인할 수 있습니다. CSV에서 인식하는 대표 열 이름:

- 제목: `title`, `제목`, `뉴스제목`
- 게시일: `published_at`, `일자`, `등록일`, `작성일`
- 실제 발생일: `event_date`, `발생일`, `사건일`, `방송일`, `경기일`
- 언론사: `publisher`, `언론사`, `출처`
- 요약: `summary`, `요약`, `본문요약`
- 원문 주소: `url`, `원문URL`, `URL`, `링크`

`event_date`와 `published_at`은 별도 필드입니다. CSV에 event_date가 있어도 자동으로 검증 완료 처리하지 않습니다. 처음에는 `PENDING`이며 원본 또는 독립 근거를 확인한 뒤 `verify-record`로 승인해야 합니다.

### C. Internet Archive 메타데이터 검색

```powershell
run.bat search-archive --query 'title:(Seoul)' --year 2006 --category technology --limit 30
```

Internet Archive는 옛 웹페이지, 문서, 영상, 오디오 등 아카이브 항목을 찾는 보조 수집원입니다. 항목의 `date` 메타데이터가 실제 사건 발생일과 같다고 보장되지 않으므로 검색 결과는 모두 `PENDING` 또는 `UNKNOWN`으로 저장됩니다.

### D. Wikimedia Commons 이미지 검색

```powershell
run.bat search-commons --query "Seoul 2006 street" --limit 20
```

검색 결과는 라이선스 메타데이터와 함께 데이터베이스에 저장합니다. 자동 다운로드는 기본적으로 하지 않습니다.

### E. 라이선스 확인 후 이미지 다운로드

검색 결과 ID를 확인하고:

```powershell
run.bat list-images
run.bat download-image --image-id 1
```

초기 허용 정책은 Public Domain/CC0/CC BY/CC BY-SA 중심이며, NC/ND/GFDL/미확인 라이선스는 기본 제외합니다. 실제 이용 전에는 원본 라이선스 페이지를 직접 확인해야 합니다.

### F. 수집 후보 확인

```powershell
run.bat list-records --target-date 2006-12-03
```

### G. 날짜 검증 승인

```powershell
run.bat verify-record --record-id 1 --accuracy EXACT --note "공식 기록에서 2006-12-03 발생 확인" --evidence-url "https://example.org/source"
```

`EXACT`/`PERIOD`/`YEAR_ONLY`는 근거 URL이 필수입니다. 위 URL은 사용법 예시이며 실제 출처 주소로 교체하세요.

### H. 이미지 검토 및 사용 승인

검색 결과를 `list-images`로 확인하고, 라이선스 페이지와 이미지 내용·촬영일을 직접 확인한 후 승인합니다.

```powershell
run.bat approve-image --image-id 1 --note "파일 설명과 CC BY 4.0 조건 확인; 해당 주제 사진으로 사용" --image-date-status VERIFIED_2006
```

`VERIFIED_2006`는 실제 촬영/제작 연도가 원본 근거로 확인됐을 때만 선택하세요.

### I. 카테고리별 원고 초안 생성

```powershell
run.bat draft --target-date 2006-12-03 --category entertainment
```

작성 LLM이 초안을 만들면 로컬 검수 LLM이 원본 자료와 대조합니다. 검수 통과는 `REVIEWED`, 검수 실패·연결 실패는 `REVIEW_REQUIRED`로 저장합니다. `REVIEWED`만 바로 렌더링 가능하며, 사람이 별도로 검토했다면 `approve-draft`로 승인할 수 있습니다.

### J. 카드뉴스 이미지 생성

```powershell
run.bat list-drafts
run.bat render --draft-id 1
```

`REVIEW_REQUIRED` 상태이거나 문구를 직접 다듬고 싶다면 JSON으로 내보내 편집할 수 있습니다. 편집본을 다시 넣으면 날짜 범위, 근거 ID, 이미지 승인 여부를 코드로 재검증하고 이전 검수 결과는 무효화합니다.

```powershell
run.bat export-draft --draft-id 1
# data/inbox/drafts/draft_1.json을 편집기에서 수정
run.bat update-draft --draft-id 1 --file data/inbox/drafts/draft_1.json
run.bat approve-draft --draft-id 1 --note "원본 출처와 수정한 카드 문구 직접 확인"
run.bat render --draft-id 1
```

LLM 검수가 `REVIEWED`인 초안은 바로 렌더링할 수 있습니다. 사람이 원고를 수정했다면 다시 `APPROVED` 상태로 승인해야 합니다.

생성된 PNG는 `data/cards/<target-date>/<category>/` 아래 저장되며, 각 카드에서 사용한 기사/기록 출처 URL과 사진 라이선스 정보는 같은 폴더의 `sources.json`에 보존됩니다.

## 4. 카테고리

- `history`: 역사·사건
- `music`: 음악
- `entertainment`: 방송·연예
- `sports`: 스포츠
- `technology`: 기술·IT
- `lifestyle`: 생활·트렌드

## 5. 날짜 정책

- `PENDING`: 날짜 값은 있으나 아직 근거 검증 전. 원고 생성 대상에서 제외
- `EXACT`: 실제 사건/경기/방송/발매가 목표일에 발생했음을 출처로 확인
- `PERIOD`: 특정 주간·기간의 기록. 반드시 주간/기간 콘텐츠로 표현
- `YEAR_ONLY`: 연도만 확인. 해당 연도 자료에 한해 포함하며 '2006년 그 시절' 형태로만 표현
- `UNKNOWN`: 실제 발생일을 확인하지 못함. '20년 전 오늘' 단정 표현 금지

시스템은 게시일(`published_at`)을 사건 발생일(`event_date`)로 자동 대체하지 않습니다.

## 6. 첫 테스트 권장

시스템 날짜가 2026-12-03인 경우 기본 기준일은 2006-12-03입니다. 처음에는 `history` 또는 `entertainment`처럼 검증 자료를 확보하기 쉬운 분야 하나만 CSV로 가져오고, 5~10개 자료가 제대로 정제되는지 확인한 뒤 이미지 검색과 카드 생성까지 진행하세요.

## 7. LLM 역할 분리

- 작성 LLM: 외부 무료/저비용 API 또는 OmniRoute에 연결해 후보 요약과 카드 문구 작성
- 검수 LLM: 로컬 llama-server에 연결해 날짜 혼동, 근거 없는 주장, 출처 불일치, 이미지 설명 오류를 별도 검토
- 로컬 검수 엔드포인트가 응답하지 않으면 원고는 `REVIEW_REQUIRED`로 남고 자동 렌더링되지 않습니다.
- 이 버전은 검수 의견을 저장하지만 원고를 무한 자동 수정하지 않습니다. 수정/재생성은 검수 결과를 보고 진행합니다.

## 8. 주의사항

- BIGKinds Open API는 개인 계정에서 자동으로 이용 가능하다고 가정하지 않습니다. 허가된 접근권 또는 제공 가능한 CSV를 사용하세요.
- 뉴스 본문/사진을 무단 복제하지 않습니다. 제목, 서지정보, 허용된 요약, 링크를 우선 사용합니다.
- Wikimedia Commons 자료도 파일마다 라이선스가 다릅니다. 자동 판정은 1차 필터이며, 게시 전 원본 파일 페이지에서 조건을 확인해야 합니다. 이미지의 촬영일/실제 사건 연관성은 라이선스와 별개로 사람이 확인해야 합니다.
- CC BY-SA 등 ShareAlike 조건이 있는 자료는 해당 조건을 준수해야 합니다.
- 이 버전에서는 카드 PNG 생성이 목적이며, Threads/사이트 발행은 포함하지 않습니다.
