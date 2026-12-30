import json
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

import pytest
from worlds import raced

from greyhound_analysis import cli, store


class Server:
    """A small API with made-up greyhounds, that race at two tracks over two distances."""

    def __init__(self):
        self.asked, self.stop_after, self.rows = [], None, []
        self.races = [r._replace(track=("Northfield", "Southfield")[n % 2], metres=(480, 480, 640)[n % 3]) for n, r in enumerate(raced(3, days=150)[0])]
        for n, r in enumerate(self.races, 1):
            card = [{"trap": x.trap, "dog_id": int(x.dog[1:]) + 1, "dog_name": f"Dog {x.dog[1:]}", "runner_status": "runner"} for x in r.runners]
            # The last one of every tenth race falls, and stands on the card only.
            seen = [x for x in r.runners if n % 10 or x.place < 6]
            self.rows.append({"race_id": n, "status": "complete", "grade": "H2" if n % 50 == 0 else "A3", "distance_m": r.metres, "track": {"name": r.track}, "scheduled_start": {"utc": r.when + ":00Z", "local": r.when + ":00+00:00"},
                              "runners": [*card, {"trap": None, "dog_id": 999999, "runner_status": "reserve"}], "result": {"positions": [{"dog_id": int(x.dog[1:]) + 1, "position": x.place, "run_time_s": round(x.time * r.metres / 480, 2)} for x in sorted(seen, key=lambda x: x.place)]}})
        # None of these may count.
        first = self.rows[0]
        self.rows += [{**first, "race_id": 10**6 + 1, "status": "abandoned"}, {**first, "race_id": 10**6 + 2, "result": None}]
        self.rows.sort(key=lambda r: r["scheduled_start"]["utc"], reverse=True)
        me = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                url = urlsplit(self.path)
                me.asked.append(self.path)
                status, body = me.answer(url.path, dict(parse_qsl(url.query)))
                raw = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def log_message(self, *a):
                pass

        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}/v1"
        threading.Thread(target=self.http.serve_forever, args=(0.01,), daemon=True).start()

    def answer(self, path, q):
        if self.stop_after is not None and len(self.asked) > self.stop_after:
            return 429, {"error": {"code": "quota_exceeded", "message": "The month is used up."}}
        assert path == "/v1/results" and set(q) <= {"region", "date_from", "date_to", "limit", "cursor"} and q["region"] == "GB"
        rows = [r for r in self.rows if q["date_from"] <= r["scheduled_start"]["local"][:10] <= q["date_to"]]
        at = int(q.get("cursor", 0))
        return 200, {"data": rows[at:at + 50], "meta": {"next_cursor": str(at + 50) if at + 50 < len(rows) else None}}


@pytest.fixture(scope="module")
def world():
    s = Server()
    yield s
    s.http.shutdown()
    s.http.server_close()


@pytest.fixture
def server(world, monkeypatch, tmp_path):
    world.stop_after = None
    world.asked.clear()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GREYHOUNDAPI_KEY", "test")
    monkeypatch.setenv("GREYHOUNDAPI_BASE_URL", world.url)
    monkeypatch.setattr("greyhound_analysis.api.time.sleep", lambda seconds: None)
    return world


DAYS = ["--from", "2025-01-01", "--to", "2025-05-30"]


def test_read_once_and_ask_everything(server, capsys):
    def ask(*args):
        assert cli.main(list(args)) == 0, capsys.readouterr().err
        out = capsys.readouterr().out
        assert "None" not in out and "nan" not in out
        return out

    out = ask("read", *DAYS)
    assert f"{len(server.races):,} races" in out and "2025-01-01 to 2025-05-30, in greyhounds-GB.jsonl" in out
    calls = len(server.asked)
    assert "Northfield 480" in ask("tracks") and "Southfield" not in ask("tracks", "northfield")
    out = ask("ratings", "--test", "--top", "3")
    assert "The highest rated dog won" in out and "the ratings are ahead by" in out
    best = json.loads(ask("ratings", "--json", "--top", "3"))
    assert len(best["table"]) == 3 and best["test"] is None and best["table"][0]["rating"] >= best["table"][2]["rating"]
    assert all(r["last_track"] == "Southfield" for r in json.loads(ask("ratings", "--json", "--track", "southfield"))["table"])
    dog = ask("dog", best["table"][0]["name"].upper())
    assert f"{best['table'][0]['name']}: " in dog and f"Rated {best['table'][0]['rating']}" in dog and "Best times: " in dog
    assert "Southfield 480" in ask("times", "29.50", "northfield 480", "--test") and len(json.loads(ask("times", "29.50", "Northfield 480", "Southfield 480m", "--json"))["worth"]) == 1
    assert "is worth" in ask("times")
    assert "Northfield 480" in ask("traps", "Northfield 480") and "Due is what" in ask("traps", "--top", "1")
    assert "The same dog beside" in ask("distance") and "Before and after" in ask("distance", "--track", "Northfield")
    assert len(server.asked) == calls
    # Later days are added, and nothing is read twice.
    ask("read", "--to", "2025-06-10")
    assert len(server.asked) == calls + 1 and "date_from=2025-05-31" in server.asked[-1]


def test_what_is_kept(server, capsys):
    assert cli.main(["read", *DAYS]) == 0
    held = store.load("greyhounds-GB.jsonl")
    assert held.next == date(2025, 5, 31) and [r.when for r in held.races] == sorted(r.when for r in held.races) and len(held.names) > 100
    # Whoever fell is behind all others, and a reserve that did not run is nowhere.
    assert sum(x.place is None for r in held.races for x in r.runners) == len(held.races) // 10 and all([x.trap for x in r.runners] == [1, 2, 3, 4, 5, 6] for r in held.races)
    assert sum(not r.level for r in held.races) == len(held.races) // 50


def test_a_run_that_is_cut_off_goes_on(server, capsys):
    server.stop_after = 12
    assert cli.main(["read", *DAYS]) == 1
    assert "goes on from there" in capsys.readouterr().err
    whole = store.load("greyhounds-GB.jsonl").races
    with open("greyhounds-GB.jsonl", "a") as f:
        f.write('["17", "2025-0')
    assert store.load("greyhounds-GB.jsonl").races == whole
    server.stop_after = None
    assert cli.main(["read", *DAYS]) == 0
    races = store.load("greyhounds-GB.jsonl").races
    assert len(races) == len({r.id for r in races}) == len(server.races)


def test_nothing_without_races(server, capsys):
    for what in ("tracks", "ratings", "times", "traps", "distance"):
        assert cli.main([what, "--region", "au"]) == 1 and "greyhound-analysis read --region AU" in capsys.readouterr().err
    assert cli.main(["read", "--from", "2020-01-01", "--to", "2020-01-05"]) == 0
    assert cli.main(["tracks"]) == 1 and "holds no races" in capsys.readouterr().err and not any("AU" in x for x in server.asked)
    assert cli.main(["read", *DAYS, "--from", "2019-01-01"]) == 1 and "begins on 2020-01-01" in capsys.readouterr().err


@pytest.mark.parametrize("args, said", [(["dog", "Nobody"], "No greyhound called"), (["ratings", "--track", "Nowhere"], "Tracks: Northfield, Southfield"), (["times", "29", "Nowhere 480"], "No track"), (["times", "29", "Northfield"], "No track"), (["times", "29", "Northfield 500"], "There are: 480, 640"),
                                        (["times", "45", "Northfield 480"], "is no time for"), (["traps", "Nowhere"], "No races at"), (["traps", "Northfield 500"], "There are: 480, 640"), (["traps", "Northfield 640"], "too few"), (["read", "--from", "soon"], "are days"), (["read", "--from", "2026-01-02", "--to", "2026-01-01"], "is after")])
def test_what_it_refuses(server, capsys, args, said):
    assert cli.main(["read", *DAYS]) == 0
    assert cli.main(args) == 1
    assert said in capsys.readouterr().err


def test_too_few_races(server, capsys):
    assert cli.main(["read", "--from", "2025-01-01", "--to", "2025-01-06"]) == 0
    assert cli.main(["read", "--from", "2025-01-01", "--to", "2025-01-01", "--file", "thin.jsonl"]) == 0
    for args, said in ((["ratings"], "200 races on 20 days"), (["times", "--file", "thin.jsonl"], "50 times"), (["traps"], "300 races"), (["distance"], "five races")):
        assert cli.main(args) == 1 and said in capsys.readouterr().err
    name = next(iter(store.load("greyhounds-GB.jsonl").names.values()))
    assert cli.main(["dog", name]) == 0 and "Rated" not in capsys.readouterr().out


def test_a_file_of_another_country_or_kind(server, tmp_path, capsys):
    path = tmp_path / "x.jsonl"
    path.write_text('{"region": "AU", "from": "2025-01-01"}\n')
    assert cli.main(["read", *DAYS, "--file", str(path)]) == 1 and "holds AU" in capsys.readouterr().err
    path.write_text("a,b\n")
    assert cli.main(["tracks", "--file", str(path)]) == 1 and "not written by this tool" in capsys.readouterr().err


def test_no_key(server, monkeypatch, capsys):
    monkeypatch.setenv("GREYHOUNDAPI_KEY", "")
    monkeypatch.setattr("sys.stdin.isatty", lambda: False, raising=False)
    assert cli.main(["read"]) == 1
    assert "No key" in capsys.readouterr().err


def test_races():
    row = {"race_id": 1, "status": "complete", "grade": "A1", "distance_m": 480, "track": {"name": "North"}, "scheduled_start": {"utc": "2026-01-01T09:00:00Z", "local": "2026-01-01T20:00:00+11:00"},
           "result": {"positions": [{"dog_id": d, "position": d, "run_time_s": 28.0 + d if d < 4 else 99.9} for d in (1, 2, 3, 4)]}, "runners": [{"dog_id": d, "trap": 7 - d, "dog_name": f"N{d}", "runner_status": "runner"} for d in (1, 2, 3, 4)] + [{"dog_id": 5, "trap": 1, "runner_status": "did_not_finish"}, {"dog_id": 6, "runner_status": "scratched"}]}
    names = {}
    race = store.race_of(row, names)
    assert [(x.dog, x.place, x.time) for x in race.runners] == [("5", None, None), ("4", 4, None), ("3", 3, 31.0), ("2", 2, 30.0), ("1", 1, 29.0)] and names["1"] == "N1" and race.day == "2026-01-01" and race.level
    assert store.race_of({**row, "scheduled_start": {"utc": "2025-12-31T23:30:00Z", "local": "2026-01-01T10:30:00+11:00"}}, {}).day == "2026-01-01"
    assert not store.race_of({**row, "grade": "H3"}, {}).level
    for change in ({"status": "abandoned"}, {"distance_m": None}, {"result": None}, {"result": {"positions": [{"dog_id": 1, "position": 2}]}}, {"scheduled_start": None}, {"track": None}):
        assert store.race_of({**row, **change}, {}) is None
    assert len(store.race_of({**row, "runners": None}, {}).runners) == 4
