import sqlite3

import pytest

from starter import tools

FLIGHT_COLS = ["flight_id", "flight_no", "dep_date_local", "origin", "destination", "aircraft_reg", "sched_dep_utc",
               "off_block_utc", "remarks"]


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A tiny airline: flights, delay codes, regulations, weather reports and what the model reads in the notes."""
    def make(flights, codes, atfm=(), metars=(), notes=None):
        (tmp_path / "external").mkdir(exist_ok=True)
        (tmp_path / "docs" / "ops" / "occ_logs").mkdir(parents=True, exist_ok=True)
        (tmp_path / "docs" / "ops" / "route_airspace.md").write_text("| BCN Barcelona | LFMM (Marseille) |\n")
        (tmp_path / "external" / "atfm_regulations.csv").write_text(
            "regulation_id,location,reason_code,start_utc,end_utc,remark\n" + "".join(f"R,{a},{r},{s},{e},x\n" for a, r, s, e in atfm))
        (tmp_path / "external" / "metar_archive.csv").write_text(
            "station,obs_utc,raw\n" + "".join(f"{s},{t},{s} 010000Z {w}\n" for s, t, w in metars))
        db = tmp_path / "ops.db"
        db.unlink(missing_ok=True)
        con = sqlite3.connect(db)
        con.execute(f"create table flights ({','.join(FLIGHT_COLS)})")
        con.execute("create table delay_codes (flight_id, seq, iata_code, minutes, remark)")
        con.execute("create table airports (iata, icao)")
        con.executemany("insert into airports values (?,?)", [("VIE", "LOWW"), ("BCN", "LEBL")])
        for f in flights:
            row = {"origin": "VIE", "destination": "BCN", "aircraft_reg": "OE-1", "dep_date_local": "2026-12-01",
                   "sched_dep_utc": "2026-12-01T10:00:00Z", "off_block_utc": "2026-12-01T13:00:00Z", "remarks": None,
                   "flight_id": f["flight_no"], **f}
            con.execute(f"insert into flights values ({','.join('?' * len(FLIGHT_COLS))})", [row[c] for c in FLIGHT_COLS])
        con.executemany("insert into delay_codes values (?,?,?,?,'')",
                        [(fid, i, code, mins) for i, (fid, code, mins) in enumerate(codes)])
        con.commit()
        con.close()

        def open_db(name):
            c = sqlite3.connect(db)
            c.row_factory = sqlite3.Row
            return c

        monkeypatch.setattr(tools, "DATA", str(tmp_path))
        monkeypatch.setattr(tools, "_db", open_db)
        monkeypatch.setattr(tools, "_read_occ", lambda fn, text: tools.OccFinding(**(notes or {}).get(fn, {})),
                            raising=False)  # the note reader belongs to check_occ_and_delay_codes
    return make
