# 20years-ago (20년전 그시절)

[English README](README.md)

20years-ago는 기준일로부터 20년 전의 역사 자료를 수집하고, 날짜 및 출처 메타데이터를 검증한 뒤 카드뉴스 이미지로 만드는 로컬 우선 프로젝트입니다. Internet Archive, Wikimedia Commons, CSV 자료와 두 개의 LLM 역할을 활용해 자료 분류와 원고 검수를 진행합니다.

기본 기준일은 한국 표준시(KST)를 기준으로 현재 날짜에서 달력상 20년을 뺀 날짜입니다.

## 주요 기능

- Internet Archive에서 역사 자료를, Wikimedia Commons에서 이미지를 수집합니다.
- 두 외부 소스를 병렬 검색하며 한쪽이 실패해도 다른 쪽 수집을 계속합니다.
- 국내 자료 조사 CSV를 가져오며 일반적인 한국어 스프레드시트 인코딩을 지원합니다.
- 사건 발생일, 자료 게시일, 날짜 정확도를 별도로 관리합니다.
- 작성 모델과 검수 모델을 활용해 날짜 분류와 카드뉴스 원고 검수를 수행합니다.
- 날짜 근거와 허용 라이선스를 충족한 이미지만 자동으로 사용합니다.
- 검수 의견에 따라 원고를 수정한 뒤 결과물을 렌더링합니다.
- 1080 × 1350 픽셀 세로형 PNG 카드뉴스를 생성합니다.
- sources.json에 원문 링크, 이미지 저작자, 라이선스 정보를 기록합니다.

## 대상 분야

| 코드 | 분야 |
| --- | --- |
| history | 역사·사건 |
| music | 음악 |
| entertainment | 방송·연예 |
| sports | 스포츠 |
| technology | 기술·IT |
| lifestyle | 생활·트렌드 |

## 처리 흐름

~~~text
자료 및 이미지 후보 수집
          |
          v
자료 메타데이터 가져오기 및 중복 제거
          |
          v
두 LLM 역할을 통한 날짜 일괄 분류
          |
          v
자료 및 라이선스 적합 이미지 선정
          |
          v
카드뉴스 원고 생성
          |
          v
독립 검수 및 수정
          |
          v
승인된 PNG 카드와 sources.json 생성
          |
          v
최종 결과 확인
~~~

## 요구 사항

- Windows 10/11 또는 Python을 지원하는 데스크톱 환경
- Python 3.11~3.13
- uv
- OmniRoute 등 OpenAI 호환 Chat Completions 엔드포인트
- 활성화된 자료 수집 소스에 대한 인터넷 연결
- 카드뉴스 렌더링을 위한 한글 지원 폰트

## 설치

저장소를 복제하고 개발 의존성과 함께 설치합니다.

~~~powershell
git clone https://github.com/BaeDoge/python-20years-ago-platform.git
cd python-20years-ago-platform
uv sync --extra dev
~~~

로컬 환경설정 파일을 생성합니다.

~~~powershell
Copy-Item .env.example .env
~~~

작성 모델과 검수 모델의 엔드포인트를 설정합니다. 로컬 OmniRoute 사용 예시는 다음과 같습니다.

~~~dotenv
OMNIROUTE_API_KEY=발급받은_omniroute_api_key

LLM_BASE_URL=http://127.0.0.1:20128/v1
LLM_MODEL=작성_모델_ID

REVIEW_LLM_BASE_URL=http://127.0.0.1:20128/v1
REVIEW_LLM_MODEL=검수_모델_ID
~~~

작성 모델과 검수 모델은 서로 다른 ID를 사용할 수 있습니다. 설정한 엔드포인트에서 제공하는 정확한 모델 또는 Combo ID를 사용하세요.

## 실행

대화형 메뉴를 실행합니다.

~~~powershell
uv run main.py
~~~

메뉴 기능:

1. 기준일과 분야를 선택해 카드뉴스 자동 제작
2. Internet Archive 및 Wikimedia Commons 자료 수집
3. 최종 카드뉴스 폴더 열기
4. 작성·검수 모델 연결 점검
5. TLS, 프록시, 네트워크 등 외부 자료 소스 연결 진단

메뉴가 시작되면 기본 기준일이 표시됩니다. 자동 제작에서는 특정 분야 하나 또는 전체 분야를 선택할 수 있습니다.

## 날짜 검증

파이프라인은 사건이 실제 발생한 날짜와 자료가 게시된 날짜를 구분합니다.

| 정확도 | 의미 |
| --- | --- |
| EXACT | 원문 근거가 기준일과 일치하는 사건 발생일을 뒷받침 |
| PERIOD | 기준일이 확인된 기간 안에 포함 |
| YEAR_ONLY | 연도만 확인됨 |
| PENDING | 날짜 검증 필요 |
| UNKNOWN | 사용 가능한 날짜 근거가 부족함 |

날짜 근거가 충돌하거나 부족한 자료는 검토 대상으로 보류합니다. 자료 게시일을 사건 발생일로 자동 대체하지 않습니다. 두 LLM 역할은 대기 자료의 메타데이터를 일괄 분류하며, 모든 원문 URL을 직접 열어 독립 검증하는 방식은 아니므로 최종 출처와 문구 검토가 중요합니다.

## 자료 수집 및 CSV 가져오기

자동 수집은 분야별 검색어를 사용해 Internet Archive와 Wikimedia Commons를 검색합니다. .env의 ENABLE_INTERNET_ARCHIVE 값을 통해 Internet Archive 수집을 활성화하거나 비활성화할 수 있습니다.

CSV 파일은 분야별 파일로 data/inbox에 저장합니다.

~~~text
data/inbox/
  history.csv
  music.csv
  entertainment.csv
  sports.csv
  technology.csv
  lifestyle.csv
~~~

자동 제작 시 선택한 분야의 CSV를 가져옵니다. CSV의 날짜 정보도 검증된 사실로 바로 확정하지 않고 날짜 검증 과정을 거칩니다.

## 이미지 라이선스 및 날짜 확인

자동 이미지 허용 목록은 다음과 같습니다.

- Public Domain
- CC0
- CC BY
- CC BY-SA

비상업적 이용 제한(NC), 변경 금지(ND), GFDL, 라이선스 미확인 이미지는 자동 허용하지 않습니다.

자동 다운로드 대상은 EXIF DateTimeOriginal 날짜가 기준일과 일치해야 합니다. 파일 수정 시각이나 내보내기 시각은 촬영일로 취급하지 않습니다. 최종 카드뉴스를 확인할 때 이미지의 실제 내용, 주제 적합성, 저작자 및 라이선스 표기도 검토해야 합니다.

## 환경 설정

주요 설정은 .env.example에 정리되어 있습니다.

| 변수 | 용도 |
| --- | --- |
| OMNIROUTE_API_KEY | 별도 키를 지정하지 않은 작성·검수 모델의 공통 API 키 |
| LLM_BASE_URL, LLM_MODEL | 작성 모델 엔드포인트 및 ID |
| REVIEW_LLM_BASE_URL, REVIEW_LLM_MODEL | 검수 모델 엔드포인트 및 ID |
| ENABLE_INTERNET_ARCHIVE | Internet Archive 수집 활성화 여부 |
| SOURCE_SSL_VERIFY | HTTPS 인증서 검증. 기본 true 유지 |
| TWENTY_YEARS_USE_SYSTEM_CERT_STORE | 운영체제 인증서 저장소 사용 |
| REQUESTS_CA_BUNDLE | 회사에서 제공한 CA 번들 경로(선택) |
| HTTPS_PROXY, HTTP_PROXY | 프록시 설정(선택) |
| FONT_PATH | 한글 지원 폰트 경로 |
| DATA_DIR, DB_PATH | 데이터 디렉터리와 SQLite DB 경로 |
| COMMONS_USER_AGENT | Wikimedia Commons API 사용자 식별 정보 |

회사 네트워크에서 TLS 검사를 수행한다면 인증서 검증을 끄는 대신 회사에서 제공한 신뢰 CA 인증서를 사용하세요. SOURCE_SSL_VERIFY=false는 서버 인증서 검증을 생략하므로 통제된 환경에서만 검토해야 합니다.

## 결과물

데이터베이스, 가져온 자료, 이미지와 렌더링된 카드뉴스는 data/ 아래에 저장됩니다.

~~~text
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
~~~

각 카드뉴스 폴더에는 PNG 이미지와 자료 출처, 이미지 저작자 및 라이선스 정보가 담긴 sources.json이 생성됩니다.

## 개발 및 테스트

테스트를 실행합니다.

~~~powershell
uv run pytest
~~~

날짜 처리, CSV 가져오기, 중복 제거, 이미지 라이선스 필터, 원고 검증 등을 테스트합니다.

## 현재 프로젝트 범위

현재 애플리케이션은 자료 수집, 날짜 분류, 원고 검수, 로컬 PNG 생성에 집중합니다. 웹 기반 관리자 사이트, Threads 자동 발행, ComfyUI 영상 생성은 별도 확장 기능이며 현재 저장소의 기본 실행 흐름에는 포함되어 있지 않습니다.

## 라이선스

적용되는 라이선스가 있다면 저장소의 LICENSE 파일을 확인하세요.
