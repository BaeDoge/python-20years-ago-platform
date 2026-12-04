from __future__ import annotations

import os
import sys
from pathlib import Path

from .categories import CATEGORIES
from .cli import build_parser, default_target_date
from .dates import normalize_date
from .source_diagnostics import run_source_diagnostics


BANNER = r"""
 __   __  _____  _____                 _
 \\ \\ / / | ____|| ____|__ _ _ __ ___  | |__   ___  _ __
  \\ V /  |  _|  |  _| / _\` | '__/ _ \\ | '_ \\ / _ \\| '__|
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


def _ask_category(*, allow_all: bool = False) -> str:
    print("\\n대상 분야")
    if allow_all:
        print("  0. 전체 분야")
    for index, (code, label) in enumerate(CATEGORIES.items(), start=1):
        print(f"  {index}. {label} ({code})")
    while True:
        raw = _ask("번호 또는 코드", "0" if allow_all else "1").lower()
        if allow_all and raw in {"0", "all", "전체"}:
            return "all"
        if raw in CATEGORIES:
            return raw
        if raw.isdigit() and 1 <= int(raw) <= len(CATEGORIES):
            return list(CATEGORIES)[int(raw) - 1]
        print("목록에 있는 번호나 카테고리 코드를 입력해 주세요.")


def _run(arguments: list[str]) -> None:
    print("\\n" + "─" * 68)
    try:
        parser = build_parser()
        args = parser.parse_args(arguments)
        args.func(args)
    except SystemExit as exc:
        if exc.code not in (None, 0):
            print(f"작업이 종료되었습니다. (코드: {exc.code})")
    except KeyboardInterrupt:
        print("\\n현재 작업을 중단했습니다.")
    except Exception as exc:
        print(f"오류: {exc}", file=sys.stderr)
    input("\\n메뉴로 돌아가려면 Enter를 누르세요...")


def _open_output_folder() -> None:
    output_dir = Path("data/cards").resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        if sys.platform == "win32":
            os.startfile(str(output_dir))
        elif sys.platform == "darwin":
            os.system(f'open "{output_dir}"')
        else:
            os.system(f'xdg-open "{output_dir}"')
        print(f"카드뉴스 폴더를 열었습니다: {output_dir}")
    except Exception as exc:
        print(f"폴더를 자동으로 열지 못했습니다: {output_dir} ({exc})")


def _print_menu(target_date: str) -> None:
    print("\\n" + "=" * 62)
    print(f"  20years-ago  |  기준일 {target_date}")
    print("=" * 62)
    print("  1. 자동 제작 실행 (자료 정리 → LLM 상호검수 → 카드뉴스)")
    print("  2. 자료 수집 (Internet Archive + Wikimedia Commons)")
    print("  3. 최종 카드뉴스 폴더 열기")
    print("  4. OmniRoute 모델 연결 점검")
    print("  5. 외부 자료 소스 연결 진단 (인증서 / 프록시 / 방화벽)")
    print("  0. 종료")


def run_interactive() -> None:
    target_date = default_target_date()
    print(BANNER)
    print("중간 자료 검수와 원고 수정은 LLM이 자동으로 수행합니다.")
    print("사람은 최종 생성된 카드뉴스를 확인하는 흐름입니다.")

    while True:
        _print_menu(target_date)
        try:
            choice = _ask("메뉴 선택")
            if choice == "0":
                print("프로그램을 종료합니다.")
                return
            if choice == "1":
                selected_date = normalize_date(_ask("기준일 (YYYY-MM-DD)", target_date))
                if not selected_date:
                    print("날짜 형식이 올바르지 않습니다.")
                    continue
                target_date = selected_date
                category = _ask_category(allow_all=True)
                _run(["auto-create", "--target-date", target_date, "--category", category])
            elif choice == "2":
                selected_date = normalize_date(_ask("기준일 (YYYY-MM-DD)", target_date))
                if not selected_date:
                    print("날짜 형식이 올바르지 않습니다.")
                    continue
                target_date = selected_date
                category = _ask_category()
                query = _ask("검색 키워드", f"{target_date[:4]} South Korea {CATEGORIES[category]}")
                limit = _ask_int("자료 검색 개수", default=30)
                image_limit = _ask_int("이미지 검색 개수", default=20)
                _run([
                    "collect", "--target-date", target_date, "--category", category,
                    "--query", query, "--limit", str(limit), "--image-limit", str(image_limit),
                ])
            elif choice == "3":
                _open_output_folder()
                input("\\n계속하려면 Enter를 누르세요...")
            elif choice == "4":
                _run(["check-llm"])
            elif choice == "5":
                run_source_diagnostics()
                input("\\n메뉴로 돌아가려면 Enter를 누르세요...")
            else:
                print("0~5 중 하나를 선택해 주세요.")
        except (KeyboardInterrupt, EOFError):
            print("\\n프로그램을 종료합니다.")
            return


def main() -> None:
    run_interactive()
