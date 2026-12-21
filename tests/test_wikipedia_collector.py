from datetime import date

from twentyyears.sources.wikipedia import WikipediaCollector, _page_records


def test_on_this_day_page_extracts_only_the_requested_year():
    page = """
== Events ==
* 2005 – A different-year event.
* 2006 – A notable event happened in South Korea.
* 2007 – A future-year event.
"""
    records = _page_records(page, "December_4", "history", "2006-12-04")

    assert len(records) == 1
    assert records[0]["event_date"] == "2006-12-04"
    assert records[0]["date_accuracy"] == "PENDING"
    assert "notable event" in records[0]["summary"]
    assert records[0]["source_url"] == "https://en.wikipedia.org/wiki/December_4"


def test_video_game_table_extracts_exact_release_day():
    page = """
== Games released in 2006 ==
{| class="wikitable"
! Release date !! Title !! Platform
|-
| December 4 || [[Cartoon Network Racing]] || PS2, DS
|-
| December 5 || [[Metal Gear Solid: Portable Ops]] || PSP
|}
"""
    records = _page_records(page, "2006_in_video_games", "entertainment", "2006-12-04")

    assert len(records) == 1
    assert records[0]["title"] == "Cartoon Network Racing"
    assert records[0]["event_date"] == "2006-12-04"
    assert "PS2, DS" in records[0]["summary"]


def test_month_table_day_number_is_resolved_from_heading():
    page = """
==== December ====
{| class="wikitable"
! Date !! Title !! Artist
|-
| 4 || [[Example Album]] || Example Singer
|-
| 11 || Another Album || Another Artist
|}
"""
    records = _page_records(page, "2006_in_South_Korean_music", "music", "2006-12-04")

    assert len(records) == 1
    assert records[0]["title"] == "Example Album"
    assert records[0]["event_date"] == "2006-12-04"


def test_target_month_bullet_is_kept_as_period_not_exact_day():
    page = """
== Events ==
* March – A March event.
* December – A December event that has no exact day in the source.
"""
    records = _page_records(page, "2006_in_South_Korea", "history", "2006-12-04")

    assert len(records) == 1
    assert records[0]["event_date"] is None
    assert records[0]["period_start"] == "2006-12-01"
    assert records[0]["period_end"] == "2006-12-31"
    assert records[0]["date_accuracy"] == "PENDING"


def test_missing_exact_date_is_not_guessed_from_other_months():
    page = """
== Events ==
* December 3 – An event one day before.
* December 5 – An event one day after.
* November 4 – An event in the previous month.
"""
    records = _page_records(page, "2006_in_sports", "sports", "2006-12-04")

    assert records == []


def test_date_heading_collects_its_bullets_only():
    page = """
== 3 December 2006 ==
* An event from the previous day.
== 4 December 2006 (Monday) ==
* A match was held in the city.
* Another sporting event was decided after a dramatic final.
== 5 December 2006 ==
* A later event.
"""
    records = _page_records(page, "December_2006_in_sports", "sports", "2006-12-04")

    assert len(records) == 2
    assert all(item["event_date"] == "2006-12-04" for item in records)


def test_search_uses_api_page_content_and_ignores_missing_pages(monkeypatch):
    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "query": {
                    "pages": [
                        {
                            "title": "December 4",
                            "revisions": [
                                {"slots": {"main": {"content": "== Events ==\n* 2006 – A significant historical event happened in South Korea."}}}
                            ],
                        },
                        {"title": "Missing page", "missing": True},
                    ]
                }
            }

    collector = WikipediaCollector.__new__(WikipediaCollector)
    class FakeSession:
        headers = {}
        verify = True

        def get(self, url, params, timeout):
            assert "December_4" in params["titles"]
            return FakeResponse()

    collector.session = FakeSession()
    records = collector.search("2006-12-04", "history", limit=10)

    assert len(records) == 1
    assert records[0]["event_date"] == "2006-12-04"



def test_year_summary_period_range_is_included_only_when_target_is_inside():
    page = """
== Events ==
* 1-4 March : 2006 South Korean railroad strike: Members of the Korean Railway Workers' Union stage a four-day walkout.
"""
    inside = _page_records(page, "2006_in_South_Korea", "history", "2006-03-04")
    outside = _page_records(page, "2006_in_South_Korea", "history", "2006-03-05")

    assert len(inside) == 1
    assert inside[0]["date_accuracy"] == "PENDING"
    assert inside[0]["event_date"] is None
    assert inside[0]["period_start"] == "2006-03-01"
    assert inside[0]["period_end"] == "2006-03-04"
    assert outside == []


def test_outline_labels_are_not_saved_as_independent_history_items():
    page = """
== 4 December 2006 (Monday) ==
* Asian Games
** Badminton
*** South Korea 3–1 Malaysia in the men's team semifinals.
* Bowling
** Men's Doubles
*** Bader Al Alshaikh & Hassan Al Alshaikh win the men's doubles title.
"""
    records = _page_records(page, "December_2006_in_sports", "sports", "2006-12-04")

    assert len(records) == 2
    assert all("Asian Games" not in item["title"] or "3" in item["summary"] for item in records)
    assert all("Badminton" not in item["title"] for item in records)
    assert all("Bowling" not in item["title"] for item in records)



def test_south_korean_music_table_does_not_infer_unlisted_target_day_release():
    page = """
==== December ====
{| class="wikitable"
! Date !! Title !! Artist
|-
| 1 || Because All Love is Like That || Wax
|-
| 11 || Follow Your Soul || Bobby Kim
|-
| 18 || The Brian || Brian Joo
|}
"""
    records = _page_records(page, "2006_in_South_Korean_music", "music", "2006-12-04")

    assert records == []


def test_south_korean_film_table_extracts_release_date_from_later_column():
    page = """
== Films released ==
{| class="wikitable"
! English/Korean title !! Director !! Cast !! Released !! Admissions
|-
| 200 Pounds Beauty<br />미녀는 괴로워 || Kim Yong-hwa || Kim Ah-joong, Joo Jin-mo || December 14, 2006 || 6,619,498
|-
| The Restless || Jo Dong-oh || Jung Woo-sung, Kim Tae-hee || December 20, 2006 || 1,531,075
|}
"""
    records = _page_records(page, "List_of_South_Korean_films_of_2006", "entertainment", "2006-12-14")

    assert len(records) == 1
    assert records[0]["event_date"] == "2006-12-14"
    assert "200 Pounds Beauty" in records[0]["title"]
    assert "6,619,498" in records[0]["summary"]
