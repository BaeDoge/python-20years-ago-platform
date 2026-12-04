from __future__ import annotations

import sys
from pathlib import Path

from .categories import CATEGORIES
from .cli import build_parser, default_target_date
from .dates import normalize_date

BANNER = r"""
 __   __  _____  _____                 _
 \ \ / / | ____|| ____|__ _ _ __ ___  | |__   ___  _ __
  \ V /  |  _|  |  _| / _\` | '__/ _ \\ | '_ \\ / _ \\| '__|
   | |   | |___ | |__| (_| | | |  __/ | |_) | (_) | |
   |_|   |_____||_____\\__,_|_|  \\___| |_.__/ \\___/|_|
                    20년 전, 그 시절
"""


def _ask(label: str, default: str | None = None, *, required: bool = True) -> str:
    suffix = f" [{default}]" if default is not None else ""
    while True:
        value = input(f"{label}{suffix}: ").strip()
        if value:
            return value
        if default is not None:
            return default
        if not required:
            return ""
        print("값을 입력해 주세요.")


def _ask_int(label: str, *, minimum: int = 1, default: int | None = None) -> int:
    while True:
        raw = _ask(label, str(default) if default is not None else None)
        try:
            value = int(raw)
        except ValueError:
            print("숫자로 입력해 주세요.")
            continue
        if value < minimum:
            print(f"{minimum} 이상의 숫자를 입력해 주세요.")
            continue
        return value


def _ask_category() -> str:
    print("\n카테고리 선택")
    for index, (code, label) in enumerate(CATEGORIES.items(), start=1):
        print(f"  {index}. {label} ({code})")
    while True:
        raw = _ask("번호 또는 코드", "1").lower()
        if raw in CATEGORIES:
            return raw
        if raw.isdigit() and 1 <= int(raw) <= len(CATEGORIES):
            return list(CATEGORIES)[int(raw) - 1]
        print("목록에 있는 번호나 카테고리 코드를 입력해 주세요.")


def _choose_csv() -> str:
    inbox = Path("data/inbox")
    files = sorted([*inbox.glob("*.csv"), *inbox.glob("*.CSV")])
    if files:
        print("\ndata/inbox에서 CSV 파일을 찾았습니다.")
        for index, path in enumerate(files, start=1):
            print(f"  {index}. {path}")
        print("  다른 경로를 직접 입력하려면 파일 경로를 입력하세요.")
        choice = _ask("파일 번호 또는 경로", "1")
        if choice.isdigit() and 1 <= int(choice) <= len(files):
            return str(files[int(choice) - 1])
        return choice
    return _ask("CSV 파일 경로", "data/inbox/news.csv")


def _run(arguments: list[str]) -> None:
    print("\n" + "─" * 68)
    try:
        parser = build_parser()
        args = parser.parse_args(arguments)
        args.func(args)
    except SystemExit as exc:
        if exc.code not in (None, 0):
            print(f"명령이 종료되었습니다. (코드: {exc.code})")
    except KeyboardInterrupt:
        print("\n현재 작업을 중단했습니다.")
    except Exception as exc:  # Keep the menu alive after an individual operation fails.
        print(f"오류: {exc}", file=sys.stderr)
    input("\n계속하려면 Enter를 누르세요...")


def _menu(target_date: str) -> None:
    print("\n" + "=" * 68)
    print(f"  기준일: {target_date}  |  20년 전 오늘")
    print("=" * 68)
    print("[환경]")
    print("  1. 데이터베이스 및 작업 폴더 초기화")
    print("  2. 작성/검수 LLM 연결 확인")
    print("  3. 기준일 변경")
    print("\n[자료 수집]")
    print("  4. 뉴스/자료 CSV 가져오기")
    print("  5. Internet Archive 검색")
    print("  6. Wikimedia Commons 이미지 검색")
    print("  7. 수집 자료 목록 확인")
    print("  8. 자료 날짜 검증 승인")
    print("\n[이미지 관리]")
    print("  9. 이미지 및 라이선스 목록")
    print(" 10. 이미지 다운로드")
    print(" 11. 이미지 사용 승인")
    print("\n[원고 및 카드뉴스]")
    print(" 12. 카테고리별 AI 원고 생성 및 검수")
    print(" 13. 생성 원고 목록")
    print(" 14. 원고 JSON 내보내기")
    print(" 15. 수정한 원고 JSON 반영")
    print(" 16. 원고 사람 승인")
    print(" 17. 카드뉴스 PNG 생성")
    print("\n  0. 종료")


def run_interactive() -> None:
    target_date = default_target_date()
    print(BANNER)
    print("자료 수집 → 날짜/출처 검증 → AI 원고 → 카드뉴스 이미지 생성")
    print("Threads 및 웹사이트 발행은 아직 포함하지 않습니다.")

    while True:
        _menu(target_date)
        try:
            choice = _ask("메뉴 선택")
            if choice == "0":
                print("프로그램을 종료합니다.")
                return
            if choice == "1":
                _run(["init"])
            elif choice == "2":
                _run(["check-llm"])
            elif choice == "3":
                raw_date = _ask("기준일 (YYYY-MM-DD)", target_date)
                normalized = normalize_date(raw_date)
                if not normalized:
                    print("날짜 형식이 올바르지 않습니다. YYYY-MM-DD 형식으로 입력해 주세요.")
                else:
                    target_date = normalized
                    print(f"기준일을 {target_date}로 변경했습니다.")
            elif choice == "4":
                file_path = _choose_csv()
                category = _ask_category()
                _run(["import-csv", "--file", file_path, "--category", category])
            elif choice == "5":
                query = _ask("검색어 (Internet Archive Lucene query)", "title:(Seoul)")
                year = _ask_int("검색 연도", default=int(target_date[:4]))
                category = _ask_category()
                limit = _ask_int("최대 검색 개수", default=30)
                _run(["search-archive", "--query", query, "--year", str(year), "--category", category, "--limit", str(limit)])
            elif choice == "6":
                query = _ask("이미지 검색어", "South Korea 2006 street")
                limit = _ask_int("최대 검색 개수", default=20)
                _run(["search-commons", "--query", query, "--limit", str(limit)])
            elif choice == "7":
                _run(["list-records", "--target-date", target_date])
            elif choice == "8":
                record_id = _ask_int("검증할 자료 ID")
                print("  1. EXACT (정확한 날짜)\n  2. PERIOD (기간/주간)\n  3. YEAR_ONLY (연도만 확인)\n  4. UNKNOWN (확인 불가)")
                accuracy_raw = _ask("날짜 정확도", "1")
                accuracy_map = {"1": "EXACT", "2": "PERIOD", "3": "YEAR_ONLY", "4": "UNKNOWN"}
                accuracy = accuracy_map.get(accuracy_raw.upper(), accuracy_raw.upper())
                if accuracy not in set(accuracy_map.values()):
                    print("날짜 정확도 입력이 올바르지 않습니다.")
                    continue
                note = _ask("검증 메모")
                evidence_url = _ask("검증 근거 URL (UNKNOWN은 비워도 됨)", required=False)
                _run(["verify-record", "--record-id", str(record_id), "--accuracy", accuracy, "--note", note, "--evidence-url", evidence_url])
            elif choice == "9":
                _run(["list-images"])
            elif choice == "10":
                image_id = _ask_int("다운로드할 이미지 ID")
                _run(["download-image", "--image-id", str(image_id)])
            elif choice == "11":
                image_id = _ask_int("사용 승인할 이미지 ID")
                note = _ask("라이선스/사진 검토 메모")
                print("  1. 2006년 촬영/제작 확인\n  2. 다른 연도 확인\n  3. 미확인\n  4. 연도 무관 자료")
                date_raw = _ask("이미지 날짜 상태", "3")
                date_map = {"1": "VERIFIED_2006", "2": "VERIFIED_OTHER", "3": "UNVERIFIED", "4": "NOT_RELEVANT"}
                image_date_status = date_map.get(date_raw, "UNVERIFIED")
                _run(["approve-image", "--image-id", str(image_id), "--note", note, "--image-date-status", image_date_status])
            elif choice == "12":
                category = _ask_category()
                selected_date = _ask("원고 기준일 (YYYY-MM-DD)", target_date)
                normalized = normalize_date(selected_date)
                if not normalized:
                    print("날짜 형식이 올바르지 않습니다.")
                    continue
                _run(["draft", "--target-date", normalized, "--category", category])
            elif choice == "13":
                _run(["list-drafts"])
            elif choice == "14":
                draft_id = _ask_int("내보낼 원고 ID")
                _run(["export-draft", "--draft-id", str(draft_id)])
            elif choice == "15":
                draft_id = _ask_int("수정본을 반영할 원고 ID")
                file_path = _ask("수정한 JSON 파일 경로", f"data/inbox/drafts/draft_{draft_id}.json")
                _run(["update-draft", "--draft-id", str(draft_id), "--file", file_path])
            elif choice == "16":
                draft_id = _ask_int("승인할 원고 ID")
                note = _ask("사람 검수 승인 메모")
                _run(["approve-draft", "--draft-id", str(draft_id), "--note", note])
            elif choice == "17":
                draft_id = _ask_int("PNG로 생성할 원고 ID")
                _run(["render", "--draft-id", str(draft_id)])
            else:
                print("메뉴에 있는 번호를 선택해 주세요.")
        except (KeyboardInterrupt, EOFError):
            print("\n프로그램을 종료합니다.")
            return


def main() -> None:
    run_interactive()
