from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .categories import CATEGORIES, normalize_category
from .config import get_settings
from .dates import twenty_years_before
from .db import Database
from .editorial import build_draft, classify_pending_records, review_draft, revise_draft
from .llm import LLMClient
from .renderer import render_slide
from .sources.commons import CommonsCollector
from .sources.csv_importer import import_csv
from .sources.internet_archive import InternetArchiveCollector


def default_target_date() -> str:
    kst = timezone(timedelta(hours=9))
    today_kst = datetime.now(kst).date()
    return twenty_years_before(today_kst).isoformat()


def _db() -> tuple[Database, object]:
    settings = get_settings()
    db = Database(settings.db_path)
    db.initialize()
    return db, settings


def cmd_check_llm(args: argparse.Namespace) -> None:
    settings = get_settings()
    all_ok = True
    for profile, label in [("writer", "작성 모델"), ("review", "검수 모델")]:
        client = LLMClient(settings, profile=profile)
        print(f"\n[{label}] endpoint={client.base_url} model={client.model}")
        try:
            models = client.list_models()
            print(f"  모델 목록 조회 성공 ({len(models)}개)")
            if models and client.model not in models:
                print("  참고: 설정한 ID가 목록에 없습니다. OmniRoute Combo ID와 철자를 확인하세요.")
        except Exception as exc:
            status_code = getattr(getattr(exc, "response", None), "status_code", None)
            if status_code == 401:
                print("  /v1/models 목록은 401입니다. 모델 목록과 실제 추론 API의 인증 정책은 다를 수 있어 별도로 확인합니다.")
            else:
                print(f"  모델 목록 조회 실패: {exc}")
        try:
            payload = client.probe_chat()
            answer = payload.get("choices", [{}])[0].get("message", {}).get("content", "")
            print(f"  실제 추론 요청 성공: {str(answer)[:80] or '(응답 본문 없음)'}")
        except Exception as exc:
            all_ok = False
            status_code = getattr(getattr(exc, "response", None), "status_code", None)
            if status_code == 401:
                if not client.api_key:
                    print("  연결 실패: API Key가 비어 있습니다. .env의 OMNIROUTE_API_KEY를 설정하세요.")
                else:
                    print("  연결 실패: API Key가 거부되었습니다. Dashboard > API Keys에서 활성 키인지, 현재 포트의 OmniRoute 인스턴스 키인지 확인하세요.")
            elif status_code in {400, 404}:
                print(f"  인증은 통과했지만 모델 또는 요청 오류입니다: {exc}")
                print("  .env의 모델 값이 OmniRoute에 등록된 Combo ID와 정확히 같은지 확인하세요.")
            else:
                print(f"  실제 추론 요청 실패: {exc}")
    if all_ok:
        print("\n작성 및 검수 모델의 실제 추론 연결이 확인되었습니다.")
    else:
        print("\n일부 모델의 실제 추론 연결을 확인하지 못했습니다.")

def cmd_target_date(args: argparse.Namespace) -> None:
    print(default_target_date())


def cmd_init(args: argparse.Namespace) -> None:
    db, settings = _db()
    db.close()
    for path in [settings.data_dir / "inbox", settings.data_dir / "images", settings.data_dir / "cards"]:
        path.mkdir(parents=True, exist_ok=True)
    print(f"초기화 완료: {settings.db_path}")


def cmd_import_csv(args: argparse.Namespace) -> None:
    db, _ = _db()
    items = import_csv(Path(args.file), args.category)
    inserted = sum(1 for item in items if db.insert_record(item))
    db.close()
    pending = sum(1 for x in items if x.get("date_accuracy") == "PENDING")
    print(f"CSV 행 {len(items)}개 확인, 신규 저장 {inserted}개, 중복/기존 {len(items)-inserted}개")
    print(f"날짜 확인 대기: {pending}개. verify-record 명령으로 근거를 확인한 뒤 EXACT/PERIOD로 승인하세요.")


def cmd_search_commons(args: argparse.Namespace) -> None:
    db, settings = _db()
    collector = CommonsCollector(settings.commons_user_agent)
    items = collector.search(args.query, args.limit)
    inserted = sum(1 for item in items if db.insert_image(item))
    db.close()
    print(f"Commons 검색 {len(items)}개, 신규 저장 {inserted}개")
    for item in items:
        print(f"- [{ 'ALLOW' if item['license_allowed'] else 'REVIEW' }] {item['title']} | {item['license_short']} | {item['license_reason']}")
        print(f"  {item['source_page_url']}")


def cmd_search_archive(args: argparse.Namespace) -> None:
    db, settings = _db()
    collector = InternetArchiveCollector(settings.commons_user_agent)
    items = collector.search(args.query, args.year, args.limit, normalize_category(args.category))
    inserted = sum(1 for item in items if db.insert_record(item))
    db.close()
    print(f"Internet Archive 메타데이터 {len(items)}개 검색, 신규 저장 {inserted}개")
    print("주의: 아카이브 항목의 메타데이터 날짜는 실제 사건일을 의미하지 않을 수 있어 모두 검증 대기 상태로 저장했습니다.")
    for item in items:
        print(f"- [{item['date_accuracy']}] {item['title']} | date={item['event_date'] or '-'}")
        print(f"  {item['source_url']}")


def cmd_list_records(args: argparse.Namespace) -> None:
    db, _ = _db()
    rows = db.rows("SELECT * FROM records ORDER BY category, COALESCE(event_date, published_at), id")
    target = args.target_date or default_target_date()
    shown = 0
    for row in rows:
        event_match = row["event_date"] == target
        period_match = row["period_start"] and row["period_end"] and row["period_start"] <= target <= row["period_end"]
        published_match = row["published_at"] == target
        year_match = row["date_accuracy"] == "YEAR_ONLY" and (
            (row["event_date"] and row["event_date"][:4] == target[:4])
            or (row["published_at"] and row["published_at"][:4] == target[:4])
        )
        if target and not (event_match or period_match or published_match or year_match):
            continue
        shown += 1
        print(f"[{row['id']:>4}] {row['category']:<14} {row['date_accuracy']:<10} event={row['event_date'] or '-'} published={row['published_at'] or '-'}")
        print(f"      {row['title']} ({row['publisher'] or row['source_name']})")
        if row["verification_note"]:
            print(f"      검증 메모: {row['verification_note']}")
        if row["source_url"]:
            print(f"      {row['source_url']}")
    db.close()
    print(f"표시 자료: {shown}개")


def cmd_list_images(args: argparse.Namespace) -> None:
    db, _ = _db()
    for row in db.rows("SELECT * FROM image_assets ORDER BY id"):
        print(f"[{row['id']:>4}] {'ALLOW' if row['license_allowed'] else 'REVIEW':<6} {row['title']}")
        print(f"      {row['license_short']} | {row['artist'] or '저작자 정보 없음'} | {row['license_reason']}")
        print(f"      사용승인={bool(row['approved_for_use'])} | 촬영일 메타데이터={row['image_taken_at'] or '없음'} | 촬영일상태={row['image_date_status']}")
        print(f"      {row['source_page_url']}")
    db.close()


def cmd_verify_record(args: argparse.Namespace) -> None:
    db, _ = _db()
    rows = db.rows("SELECT * FROM records WHERE id=?", (args.record_id,))
    if not rows:
        db.close()
        raise SystemExit("자료 ID를 찾지 못했습니다.")
    row = rows[0]
    if args.accuracy == "EXACT" and not row["event_date"]:
        db.close()
        raise SystemExit("EXACT 승인에는 event_date가 필요합니다. CSV에 실제 발생일을 입력하세요.")
    if args.accuracy == "PERIOD" and not (row["period_start"] and row["period_end"]):
        db.close()
        raise SystemExit("PERIOD 승인에는 period_start와 period_end가 필요합니다.")
    if args.accuracy == "PERIOD" and row["period_start"] > row["period_end"]:
        db.close()
        raise SystemExit("기간 시작일은 종료일보다 늦을 수 없습니다.")
    if args.accuracy == "YEAR_ONLY" and not (row["event_date"] or row["published_at"]):
        db.close()
        raise SystemExit("YEAR_ONLY 승인에는 기준 연도를 확인할 날짜가 필요합니다.")
    if args.accuracy in {"EXACT", "PERIOD", "YEAR_ONLY"} and not args.evidence_url:
        db.close()
        raise SystemExit("EXACT/PERIOD/YEAR_ONLY 승인에는 검증 근거 URL이 필요합니다.")
    db.conn.execute(
        "UPDATE records SET date_accuracy=?, verification_note=?, verification_source_url=? WHERE id=?",
        (args.accuracy, args.note, args.evidence_url, args.record_id),
    )
    db.conn.commit()
    db.close()
    print(f"자료 {args.record_id} 날짜 검증 상태 변경: {args.accuracy}")


def cmd_approve_image(args: argparse.Namespace) -> None:
    db, _ = _db()
    rows = db.rows("SELECT * FROM image_assets WHERE id=?", (args.image_id,))
    if not rows:
        db.close()
        raise SystemExit("이미지 ID를 찾지 못했습니다.")
    row = rows[0]
    if not row["license_allowed"]:
        db.close()
        raise SystemExit("라이선스 자동 허용 대상으로 분류되지 않은 이미지는 승인할 수 없습니다.")
    db.conn.execute(
        "UPDATE image_assets SET approved_for_use=1, review_note=?, image_date_status=? WHERE id=?",
        (args.note, args.image_date_status, args.image_id),
    )
    db.conn.commit()
    db.close()
    print(f"이미지 {args.image_id} 사용 승인 완료. 촬영일 상태={args.image_date_status}")


def cmd_download_image(args: argparse.Namespace) -> None:
    db, settings = _db()
    rows = db.rows("SELECT * FROM image_assets WHERE id=?", (args.image_id,))
    if not rows:
        raise SystemExit("이미지 ID를 찾지 못했습니다.")
    row = dict(rows[0])
    if not row["license_allowed"]:
        raise SystemExit("초기 자동 허용 라이선스에 포함되지 않아 다운로드를 중단했습니다.")
    collector = CommonsCollector(settings.commons_user_agent)
    path = collector.download(row, settings.data_dir / "images")
    db.conn.execute("UPDATE image_assets SET local_path=?, downloaded_at=CURRENT_TIMESTAMP WHERE id=?", (str(path), args.image_id))
    db.conn.commit()
    db.close()
    print(f"다운로드 완료: {path}")


def cmd_draft(args: argparse.Namespace) -> int | None:
    db, settings = _db()
    target_date = args.target_date or default_target_date()
    category = normalize_category(args.category)
    rows = db.rows(
        """SELECT * FROM records WHERE category=? AND (
           (date_accuracy='EXACT' AND event_date=?) OR
           (date_accuracy='PERIOD' AND period_start IS NOT NULL AND period_end IS NOT NULL AND period_start<=? AND period_end>=?) OR
           (date_accuracy='YEAR_ONLY' AND (substr(event_date,1,4)=substr(?,1,4) OR substr(published_at,1,4)=substr(?,1,4)))
        ) ORDER BY CASE date_accuracy WHEN 'EXACT' THEN 0 WHEN 'PERIOD' THEN 1 WHEN 'YEAR_ONLY' THEN 2 ELSE 3 END, id LIMIT 40""",
        (category, target_date, target_date, target_date, target_date, target_date),
    )
    if not rows:
        db.close()
        print(f"[{category}] 검증 조건을 통과한 자료가 없어 원고 생성을 건너뜁니다.")
        return None
    records = [dict(row) for row in rows]
    images = [dict(row) for row in db.rows("SELECT * FROM image_assets WHERE license_allowed=1 AND approved_for_use=1 AND local_path IS NOT NULL ORDER BY id DESC LIMIT 40")]
    writer = LLMClient(settings, profile="writer")
    reviewer = LLMClient(settings, profile="review")
    draft = build_draft(writer, target_date, category, records, images)
    if draft.get("status") != "ready":
        print(f"[{category}] 자료가 충분하지 않아 초안을 저장하지 않았습니다.")
        db.close()
        return None

    review_history: list[dict[str, Any]] = []
    status = "REVIEW_REQUIRED"
    last_report: dict[str, Any] | None = None
    for round_no in range(1, 4):
        print(f"[{category}] 독립 검수 {round_no}/3")
        try:
            report = review_draft(reviewer, target_date, category, records, images, draft)
        except Exception as exc:
            report = {
                "verdict": "unavailable",
                "summary": f"검수 모델 호출 실패: {exc}",
                "findings": [{"severity": "critical", "issue": "검수 모델 응답을 확인할 수 없습니다."}],
                "date_check": "uncertain", "source_check": "uncertain", "image_check": "uncertain",
            }
        report["round"] = round_no
        review_history.append(report)
        last_report = report
        has_images = any(slide.get("image_asset_id") is not None for slide in draft.get("slides", []))
        checks_pass = (
            report.get("date_check") == "pass"
            and report.get("source_check") == "pass"
            and (not has_images or report.get("image_check") == "pass")
        )
        if report.get("verdict") == "pass" and checks_pass:
            status = "REVIEWED"
            print(f"[{category}] LLM 상호검수 통과")
            break
        if report.get("verdict") in {"reject", "unavailable"} or round_no == 3:
            print(f"[{category}] 자동 수정 한도 도달 또는 거절 판정. 검수 대기 상태로 보관합니다.")
            break
        try:
            print(f"[{category}] 검수 의견을 작성 모델에 전달해 자동 수정합니다.")
            draft = revise_draft(writer, target_date, category, records, images, draft, report)
        except Exception as exc:
            report["revision_error"] = str(exc)
            print(f"[{category}] 자동 수정 실패: {exc}")
            break

    draft["review_history"] = review_history
    draft["review_report"] = last_report
    title = str(draft.get("title") or f"20년 전 오늘 - {category}")
    draft_id = db.insert_draft(target_date, category, title, draft, settings.llm_model, status=status)
    db.close()
    print(f"[{category}] 원고 저장: draft_id={draft_id} | status={status}")
    return draft_id

def cmd_export_draft(args: argparse.Namespace) -> None:
    db, settings = _db()
    rows = db.rows("SELECT * FROM drafts WHERE id=?", (args.draft_id,))
    if not rows:
        db.close()
        raise SystemExit("초안 ID를 찾지 못했습니다.")
    row = rows[0]
    output_dir = settings.data_dir / "inbox" / "drafts"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"draft_{args.draft_id}.json"
    output_path.write_text(json.dumps(json.loads(row["content_json"]), ensure_ascii=False, indent=2), encoding="utf-8")
    db.close()
    print(f"편집용 JSON 내보내기 완료: {output_path}")


def cmd_update_draft(args: argparse.Namespace) -> None:
    db, settings = _db()
    rows = db.rows("SELECT * FROM drafts WHERE id=?", (args.draft_id,))
    if not rows:
        db.close()
        raise SystemExit("초안 ID를 찾지 못했습니다.")
    row = rows[0]
    try:
        edited = json.loads(Path(args.file).read_text(encoding="utf-8"))
        if not isinstance(edited, dict) or edited.get("status") != "ready":
            raise ValueError("편집 JSON의 최상위 객체와 status='ready'가 필요합니다.")
        records = [dict(x) for x in db.rows("SELECT * FROM records WHERE category=?", (row["category"],))]
        images = [dict(x) for x in db.rows("SELECT * FROM image_assets WHERE license_allowed=1 AND approved_for_use=1 AND local_path IS NOT NULL")]
        from .editorial import validate_draft
        validate_draft(edited, row["target_date"], row["category"], records, images)
    except Exception as exc:
        db.close()
        raise SystemExit(f"편집 JSON 검증 실패: {exc}")

    # An edited draft must be reviewed again; the previous LLM review is stale.
    edited.pop("review_report", None)
    db.conn.execute(
        "UPDATE drafts SET title=?, content_json=?, status='REVIEW_REQUIRED', approval_note=NULL WHERE id=?",
        (str(edited.get("title") or row["title"]), json.dumps(edited, ensure_ascii=False), args.draft_id),
    )
    db.conn.commit()
    db.close()
    print(f"초안 {args.draft_id} 갱신 완료. 이전 검수는 무효화되었으며 사람 승인 후 렌더링할 수 있습니다.")


def cmd_list_drafts(args: argparse.Namespace) -> None:
    db, _ = _db()
    for row in db.rows("SELECT id,target_date,category,title,status,created_at FROM drafts ORDER BY id DESC"):
        print(f"[{row['id']}] {row['target_date']} | {row['category']} | {row['status']} | {row['title']}")
    db.close()


def cmd_approve_draft(args: argparse.Namespace) -> None:
    db, _ = _db()
    rows = db.rows("SELECT * FROM drafts WHERE id=?", (args.draft_id,))
    if not rows:
        db.close()
        raise SystemExit("초안 ID를 찾지 못했습니다.")
    db.conn.execute("UPDATE drafts SET status='APPROVED', approval_note=? WHERE id=?", (args.note, args.draft_id))
    db.conn.commit()
    db.close()
    print(f"초안 {args.draft_id}를 사람 검수 승인 상태로 변경했습니다. 승인 메모: {args.note}")


def cmd_render(args: argparse.Namespace) -> None:
    db, settings = _db()
    rows = db.rows("SELECT * FROM drafts WHERE id=?", (args.draft_id,))
    if not rows:
        db.close()
        raise SystemExit("초안 ID를 찾지 못했습니다.")
    row = dict(rows[0])
    if row["status"] not in {"REVIEWED", "APPROVED"}:
        db.close()
        raise SystemExit("로컬 검수 통과(REVIEWED) 또는 사람 승인(APPROVED) 상태인 원고만 렌더링할 수 있습니다.")
    draft = json.loads(row["content_json"])
    images = [dict(x) for x in db.rows("SELECT * FROM image_assets") ]
    images = [x for x in images if x.get("approved_for_use")]
    image_by_id = {int(x["id"]): x for x in images}
    records = [dict(x) for x in db.rows("SELECT * FROM records")]
    record_by_id = {int(x["id"]): x for x in records}
    slides = draft.get("slides", [])
    out_dir = settings.data_dir / "cards" / row["target_date"] / row["category"]
    for index, slide in enumerate(slides, start=1):
        filename = f"{index:02d}.png"
        output = out_dir / filename
        render_slide(settings, draft, slide, index, len(slides), image_by_id, output, record_by_id)
        db.add_export(args.draft_id, index, str(output))
        print(output)

    provenance = []
    for index, slide in enumerate(slides, start=1):
        cited = [record_by_id[int(rid)] for rid in slide.get("evidence_record_ids", []) if int(rid) in record_by_id]
        asset_id = slide.get("image_asset_id")
        asset = image_by_id.get(int(asset_id)) if asset_id is not None else None
        provenance.append({
            "slide_no": index,
            "evidence_records": [{k: r.get(k) for k in ["id", "title", "publisher", "source_name", "source_url", "published_at", "event_date", "date_accuracy", "verification_note", "verification_source_url"]} for r in cited],
            "image": ({k: asset.get(k) for k in ["id", "title", "source_page_url", "artist", "license_short", "license_url", "image_taken_at", "image_date_status"]} if asset else None),
        })
    (out_dir / "sources.json").write_text(
        json.dumps({"target_date": row["target_date"], "category": row["category"], "slides": provenance}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    db.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="20years-ago", description="20년 전 오늘 자료 수집 및 카드뉴스 생성")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="데이터베이스 및 폴더 초기화")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("target-date", help="KST 기준 오늘의 20년 전 날짜 계산")
    p.set_defaults(func=cmd_target_date)

    p = sub.add_parser("check-llm", help="작성 API와 로컬 검수 API 연결 및 모델 ID 확인")
    p.set_defaults(func=cmd_check_llm)

    p = sub.add_parser("import-csv", help="BIGKinds 등에서 내보낸 CSV 가져오기")
    p.add_argument("--file", required=True)
    p.add_argument("--category", default="history", choices=list(CATEGORIES))
    p.set_defaults(func=cmd_import_csv)

    p = sub.add_parser("search-commons", help="Wikimedia Commons 이미지 검색")
    p.add_argument("--query", required=True)
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(func=cmd_search_commons)

    p = sub.add_parser("search-archive", help="Internet Archive 메타데이터 검색(Lucene query)")
    p.add_argument("--query", required=True, help='예: title:(Seoul) 또는 subject:(mobile phone)')
    p.add_argument("--year", type=int, default=None)
    p.add_argument("--category", default="history", choices=list(CATEGORIES))
    p.add_argument("--limit", type=int, default=50)
    p.set_defaults(func=cmd_search_archive)

    p = sub.add_parser("list-records", help="수집 자료 목록")
    p.add_argument("--target-date", default=None, help="생략하면 KST 기준 오늘로부터 20년 전 날짜")
    p.set_defaults(func=cmd_list_records)

    p = sub.add_parser("list-images", help="이미지 및 라이선스 목록")
    p.set_defaults(func=cmd_list_images)

    p = sub.add_parser("verify-record", help="자료의 실제 발생일/기간을 근거 URL로 검증 승인")
    p.add_argument("--record-id", type=int, required=True)
    p.add_argument("--accuracy", required=True, choices=["EXACT", "PERIOD", "YEAR_ONLY", "UNKNOWN"])
    p.add_argument("--note", required=True)
    p.add_argument("--evidence-url", default="")
    p.set_defaults(func=cmd_verify_record)

    p = sub.add_parser("approve-image", help="라이선스 및 사진 내용 확인 후 이미지 사용 승인")
    p.add_argument("--image-id", type=int, required=True)
    p.add_argument("--note", required=True)
    p.add_argument("--image-date-status", choices=["VERIFIED_2006", "VERIFIED_OTHER", "UNVERIFIED", "NOT_RELEVANT"], default="UNVERIFIED")
    p.set_defaults(func=cmd_approve_image)

    p = sub.add_parser("download-image", help="허용 라이선스 이미지 다운로드")
    p.add_argument("--image-id", type=int, required=True)
    p.set_defaults(func=cmd_download_image)

    p = sub.add_parser("draft", help="LLM 카드뉴스 원고 초안 생성")
    p.add_argument("--target-date", default=None, help="생략하면 KST 기준 오늘로부터 20년 전 날짜")
    p.add_argument("--category", required=True, choices=list(CATEGORIES))
    p.set_defaults(func=cmd_draft)

    p = sub.add_parser("list-drafts", help="생성 원고 목록")
    p.set_defaults(func=cmd_list_drafts)

    p = sub.add_parser("export-draft", help="초안을 편집 가능한 JSON 파일로 내보내기")
    p.add_argument("--draft-id", type=int, required=True)
    p.set_defaults(func=cmd_export_draft)

    p = sub.add_parser("update-draft", help="편집한 JSON을 검증한 뒤 초안에 반영")
    p.add_argument("--draft-id", type=int, required=True)
    p.add_argument("--file", required=True)
    p.set_defaults(func=cmd_update_draft)

    p = sub.add_parser("approve-draft", help="로컬 검수 미통과/미연결 원고를 사람이 검수 승인")
    p.add_argument("--draft-id", type=int, required=True)
    p.add_argument("--note", required=True)
    p.set_defaults(func=cmd_approve_draft)

    p = sub.add_parser("render", help="카드뉴스 PNG 생성")
    p.add_argument("--draft-id", type=int, required=True)
    p.set_defaults(func=cmd_render)
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except KeyboardInterrupt:
        print("사용자에 의해 중단되었습니다.", file=sys.stderr)
        raise SystemExit(130)
    except Exception as exc:
        print(f"오류: {exc}", file=sys.stderr)
        raise SystemExit(1)


if __name__ == "__main__":
    main()
