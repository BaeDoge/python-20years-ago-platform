# 20years-ago (v0.3.0)

20년 전 오늘의 자료를 수집·정제하고, 두 LLM의 일괄 메타데이터 검수와 작성·비평·수정 반복을 거쳐 카테고리별 카드뉴스 PNG를 만드는 로컬 우선 프로젝트입니다.

사람이 중간 단계에서 자료마다 승인하는 방식이 아니라, **LLM이 중간 품질 관리를 담당하고 사람은 최종 생성된 카드뉴스를 확인하는 흐름**을 목표로 합니다.

## 1. 설치 및 실행

Windows 10/11, Python 3.11~3.13, `uv`를 사용합니다.

```powershell
uv sync --extra dev
uv run main.py
```

기존 `.env` 파일은 그대로 유지됩니다. 별도 가상환경 활성화나 `PYTHONPATH` 설정은 필요하지 않습니다.

## 2. OmniRoute 연결 설정

두 LLM 모두 OmniRoute를 사용하는 경우:

```dotenv
OMNIROUTE_API_KEY=발급받은_omniroute_api_key

LLM_BASE_URL=http://127.0.0.1:20128/v1
LLM_MODEL=작성에_사용할_Combo_ID

REVIEW_LLM_BASE_URL=http://127.0.0.1:20128/v1
REVIEW_LLM_MODEL=검수에_사용할_Combo_ID
```

- API Key는 OmniRoute Dashboard의 **API Keys** 화면에서 발급한 키를 사용합니다.
- `OMNIROUTE_API_KEY` 하나를 작성·검수 모델이 공통으로 사용합니다.
- 기존 `LLM_API_KEY`, `REVIEW_LLM_API_KEY`를 별도로 지정하면 공통 키보다 우선합니다.
- 모델 ID는 OmniRoute가 제공하는 정확한 모델/Combo ID를 사용합니다.
- 작성과 검수에는 서로 다른 모델 또는 서로 다른 Combo를 권장합니다.

연결 점검은 `/v1/models` 목록 조회뿐 아니라 실제 `POST /v1/chat/completions` 요청도 실행합니다. OmniRoute는 설정에 따라 모델 카탈로그와 실제 추론 API의 인증 정책이 다를 수 있으므로, 모델 목록의 401만으로 추론 연결 실패라고 단정하지 않습니다.

## 3. 대화형 메뉴

| 메뉴 | 기능 |
|---|---|
| 1. 자동 제작 실행 | 분야별 Internet Archive + Commons 병렬 검색, CSV 자동 가져오기, 자료 날짜 일괄 분류, 허용 라이선스 이미지 준비, 원고 생성, LLM 검수·수정 반복, 카드뉴스 PNG 생성 |
| 2. 자료 수집 | Internet Archive와 Wikimedia Commons를 키워드로 함께 검색 |
| 3. 최종 카드뉴스 폴더 열기 | 생성된 PNG와 출처 정보를 확인 |
| 4. OmniRoute 모델 연결 점검 | 작성 모델과 검수 모델의 실제 추론 요청 확인 |
| 5. 외부 자료 소스 연결 진단 | TLS 인증서, 프록시 환경변수 및 두 외부 API의 실제 HTTPS 연결 상태 확인 |
| 0. 종료 | 프로그램 종료 |

메뉴 1에서 분야를 전체 또는 하나 선택할 수 있습니다.

### 외부 네트워크 설정

기본값은 `SOURCE_SSL_VERIFY=true`이며, Python의 인증서 검증은 Windows/OS 시스템 인증서 저장소를 사용하는 `truststore`를 적용합니다. 사내 보안 장비의 루트 인증서가 Windows 인증서 저장소에 설치되어 있으면 Python에서도 해당 인증서를 신뢰할 수 있습니다. IT에서 제공한 PEM CA 번들은 `REQUESTS_CA_BUNDLE`로 지정할 수 있습니다.\n\n회사 PC처럼 사내 SSL 검사 인증서 때문에 연결이 계속 실패하는 환경에서는 `.env`의 `SOURCE_SSL_VERIFY=false`로 인증서 검증을 명시적으로 끌 수 있습니다. 이 값은 Internet Archive, Wikimedia Commons 및 Commons 이미지 다운로드 요청에 모두 적용됩니다. **이 설정은 서버 인증서와 호스트 이름 확인을 생략하므로 HTTPS 트래픽을 사내 프록시 등이 가로채더라도 탐지하지 못할 수 있습니다. 신뢰하는 회사 네트워크에서 꼭 필요한 경우에만 사용하고, 기본값은 `true`로 유지하세요.**

사내 CA가 Windows 인증서 저장소에 설치되어 있지 않고 IT 부서가 별도 PEM 인증서 번들을 제공한 경우에만 `.env`에 경로를 지정합니다.

```dotenv
TWENTY_YEARS_USE_SYSTEM_CERT_STORE=true
REQUESTS_CA_BUNDLE=C:/certs/company-ca-chain.pem
SOURCE_SSL_VERIFY=true
```

프록시를 이용하는 네트워크라면 표준 환경변수를 설정합니다. 실제 주소와 인증 방식은 회사 IT 정책을 확인해야 합니다.

```dotenv
HTTPS_PROXY=http://proxy.company.local:8080
HTTP_PROXY=http://proxy.company.local:8080
```

회사 방화벽에서 `archive.org` 연결이 차단된 경우 `.env`에서 `ENABLE_INTERNET_ARCHIVE=false`로 설정할 수 있습니다. 이 경우 메뉴 1과 메뉴 2는 Internet Archive 요청을 건너뛰고 Commons만 조회하며, 불필요한 연결 시간 초과를 반복하지 않습니다. 다시 허용된 네트워크에서 실행할 때는 `true`로 되돌리면 됩니다.\n\n외부 API 연결 시간이 부족한 경우 다음 값을 조정할 수 있습니다.

```dotenv
SOURCE_CONNECT_TIMEOUT_SECONDS=10
SOURCE_READ_TIMEOUT_SECONDS=30
SOURCE_IMAGE_READ_TIMEOUT_SECONDS=60
```

메뉴 5는 활성화된 외부 API에 결과를 저장하지 않는 가벼운 HTTPS 요청을 보내고 실패 원인을 구분합니다. `ENABLE_INTERNET_ARCHIVE=false`이면 Archive 진단도 건너뜁니다. `SOURCE_SSL_VERIFY` 설정도 표시하며, `false`일 때는 인증서 검증이 생략된다는 경고를 보여줍니다.

- 인증서 오류: 시스템 인증서 저장소 또는 IT가 제공한 CA 번들 확인
- 프록시 오류: 프록시 주소 및 인증 정책 확인
- 연결 시간 초과: 프록시, DNS, 방화벽 및 외부망 허용 목록 확인
- 응답 시간 초과: API의 일시 장애 또는 읽기 시간 제한 확인

Internet Archive의 연결 시간 초과는 인증서 설정만으로 해결되지 않을 수 있습니다. 회사 네트워크에서 해당 도메인으로의 외부 HTTPS 연결 자체가 차단되어 있다면 IT 부서의 허용 정책이 필요합니다.

### 자동 제작 세부 흐름

1. 선택한 각 분야의 기본 검색어로 Internet Archive와 Wikimedia Commons를 병렬 검색합니다. 한 소스가 실패해도 다른 소스와 분야의 수집은 계속됩니다.
2. `data/inbox/<category>.csv` 파일이 있으면 해당 분야 자료도 자동으로 가져옵니다. 예: `history.csv`, `music.csv`, `sports.csv`.
3. 날짜가 `PENDING`인 자료를 20개 단위로 묶어 작성 모델과 검수 모델이 독립적으로 분류합니다.
4. 두 모델의 날짜 분류가 일치하고 코드의 날짜·출처 필드 조건도 통과한 자료만 다음 단계로 이동합니다. 불일치 또는 근거 부족 자료는 보류합니다.
5. 코드의 라이선스 allowlist를 통과한 Commons 이미지 후보를 자동 다운로드합니다. 촬영일은 미확인 상태로 보존합니다.
6. 작성 모델이 카테고리별 5~8장 카드뉴스 원고를 생성합니다.
7. 검수 모델이 날짜, 사실, 출처, 이미지 설명을 독립 검토합니다.
8. 수정이 필요하면 검수 의견을 작성 모델에 전달하고 원고를 수정합니다. 최대 3회 반복합니다.
9. 검수 통과한 원고만 PNG로 렌더링합니다. 통과하지 못한 원고는 `REVIEW_REQUIRED`로 보관하고 이미지를 만들지 않습니다.
10. 사람은 메뉴 3에서 최종 PNG와 `sources.json`을 확인합니다.

## 4. 자료 수집 및 CSV 입력

메뉴 2에서 검색 분야와 검색어를 입력하면 Internet Archive와 Wikimedia Commons를 독립적으로 조회합니다. 한쪽 소스가 시간 초과되어도 다른 소스는 계속 조회합니다.

BIGKinds 등에서 합법적으로 내보낸 CSV는 다음 폴더에 분야별로 저장합니다.

```text
data/inbox/
  history.csv
  music.csv
  entertainment.csv
  sports.csv
  technology.csv
  lifestyle.csv
```

자동 제작 시 선택된 분야에 해당하는 CSV가 있으면 자동으로 가져옵니다. CSV 행의 날짜 값은 바로 확정 사실로 간주하지 않고, 두 모델의 분류 및 필드 검증을 거칩니다.

## 5. 날짜·출처 검증의 한계

- `EXACT`: 실제 사건일이 목표 날짜와 일치하는 자료
- `PERIOD`: 목표일이 포함된 주간·기간 자료
- `YEAR_ONLY`: 연도까지만 확인된 자료
- `UNKNOWN` 또는 모델 간 불일치: 카드뉴스 작성에서 제외하거나 보류

두 모델의 일괄 분류는 입력된 제목·요약·날짜 메타데이터를 서로 비교하는 절차입니다. 현재 버전의 LLM이 원문 URL을 직접 열어 확인하는 것은 아닙니다. 따라서 날짜 분류가 합의되더라도 최종 카드뉴스의 출처 링크와 문구는 사람이 확인해야 합니다.

게시일(`published_at`)을 실제 발생일(`event_date`)로 자동 대체하지 않습니다. 연도 자료와 기간 자료는 각각 해당 범위에 맞게 표현합니다.

## 6. 이미지 및 라이선스

- 초기 자동 허용은 Public Domain/CC0/CC BY/CC BY-SA allowlist 기준입니다.
- NC/ND/GFDL/미확인 라이선스는 자동 다운로드 대상에서 제외합니다.
- 자동 다운로드는 선택 분야 이미지 중 EXIF `DateTimeOriginal`의 날짜가 목표일과 정확히 일치하는 후보만 대상으로 합니다. 일반 `DateTime`(파일 수정·내보내기 시각일 수 있음)은 촬영일로 취급하지 않으며, 촬영일 정보가 없거나 목표일과 다른 이미지는 자동 다운로드에서 제외합니다. `DateTimeOriginal` 역시 실제 촬영을 독립적으로 증명하지는 않으므로 최종 검수가 필요합니다.
- 최종 카드뉴스를 확인할 때 이미지의 실제 내용, 주제 적합성, 저작자 및 라이선스 표기를 확인하세요.
- CC BY-SA 등 ShareAlike 조건은 해당 조건을 준수해야 합니다.

## 7. 결과물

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

`sources.json`에는 카드별 근거 자료, 원문 링크, 이미지 저작자 및 라이선스 정보가 기록됩니다.

## 8. 현재 범위

포함:
- Internet Archive 자동 검색 및 장애 격리
- Wikimedia Commons 자동 병렬 검색 및 라이선스 allowlist
- Windows/OS 인증서 저장소 연동과 사내 CA 번들 설정
- 프록시 환경변수 지원 및 외부 API 연결 진단
- 소스별 타임아웃 설정
- 카테고리별 CSV 가져오기
- 두 LLM의 일괄 자료 분류
- 작성·검수·수정 반복
- 카드뉴스 PNG 및 출처 파일 생성

아직 제외:
- Threads 자동 발행
- 웹사이트 및 관리자 페이지
- ComfyUI 영상 생성
- 원문 URL을 자동 열람하는 독립 웹 검증기
