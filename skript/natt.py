"""Bygger webbsidan av datan på grenen data. Körs varje natt.

Användning: python natt.py saknas <dagar> [antal]        skriver ut dagar som saknas
            python natt.py bygg <dagar> <utmapp>         bygger sidan
Källor: app/bas.json.gz (spårkarta, stationer), app/skal.html (appen), dagar/*.csv.gz (KoDa).
"""
import collections, csv, datetime as dt, gzip, io, json, os, pathlib, sys, tempfile, zipfile
ROT = pathlib.Path(__file__).resolve().parent.parent
IDAG = dt.datetime.now(dt.timezone(dt.timedelta(hours=1))).date()
GR = {"9011001001000000": "10", "9011001001100000": "11", "9011001001300000": "13", "9011001001400000": "14",
      "9011001001700000": "17", "9011001001800000": "18", "9011001001900000": "19"}
COL = {"10": "B", "11": "B", "13": "R", "14": "R", "17": "G", "18": "G", "19": "G"}


def saknas(mapp, n=6):
    f = {p.name for p in pathlib.Path(mapp).glob("*")}
    ds = [(IDAG - dt.timedelta(i)).isoformat() for i in range(1, n + 1)]
    return [d for d in ds if not (f"{d}.csv.gz" in f and f"{d}.plan.csv.gz" in f)]


def tidtabell(bas, zipfil, start, antal=18):
    """Turerna de närmaste dagarna, så att appen vet vart varje tåg ska."""
    z = zipfile.ZipFile(zipfil)
    las = lambda n: csv.DictReader(io.TextIOWrapper(z.open(next(x for x in z.namelist() if x.endswith(n))), "utf-8-sig", newline=""))
    days = [start + dt.timedelta(i) for i in range(antal)]
    akt = {d: set() for d in days}
    vd = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    for r in las("calendar.txt"):
        for d in days:
            if r[vd[d.weekday()]] == "1" and r["start_date"] <= f"{d:%Y%m%d}" <= r["end_date"]:
                akt[d].add(r["service_id"])
    K = {f"{d:%Y%m%d}": d for d in days}
    for r in las("calendar_dates.txt"):
        if r["date"] in K:
            (akt[K[r["date"]]].add if r["exception_type"] == "1" else akt[K[r["date"]]].discard)(r["service_id"])
    alla = set().union(*akt.values())
    T = {r["trip_id"]: (GR[r["route_id"]], r["service_id"]) for r in las("trips.txt") if r["route_id"] in GR and r["service_id"] in alla}
    S = {r["stop_id"]: r for r in las("stops.txt")}
    sek = lambda t: sum(int(x) * y for x, y in zip(t.split(":"), (3600, 60, 1)))
    E, pl = {}, {}
    for r in las("stop_times.txt"):
        if r["trip_id"] in T:
            q, e = int(r["stop_sequence"]), E.setdefault(r["trip_id"], [None, None])
            pl[r["stop_id"][-7:]] = [S[r["stop_id"]]["stop_name"], S[r["stop_id"]].get("platform_code", "")]
            if e[0] is None or q < e[0][0]: e[0] = (q, sek(r["departure_time"]), S[r["stop_id"]]["stop_name"])
            if e[1] is None or q > e[1][0]: e[1] = (q, sek(r["arrival_time"]), S[r["stop_id"]]["stop_name"])
    O = [(T[t][0], T[t][1], a[1], a[2], b[1], b[2], t) for t, (a, b) in E.items()]
    sn = sorted({o[3] for o in O} | {o[5] for o in O}); use, tr, day = {}, [], {}
    for d in days:
        X = [o for o in O if o[1] in akt[d]]
        if not X: continue
        for o in X:
            if o[6] not in use:
                use[o[6]] = len(tr); tr.append([o[6], o[0], sn.index(o[3]), sn.index(o[5]), o[2] // 60, o[4] // 60])
        ut, inn, G = [], [], collections.defaultdict(lambda: [[], []])
        for o in X: G[COL[o[0]], o[3]][0].append(o); G[COL[o[0]], o[5]][1].append(o)
        for dp, ar in G.values():   # avgång utan tåg inne: kommer från depå. ankomst utan fortsättning: går in
            dp.sort(key=lambda o: o[2]); ar.sort(key=lambda o: o[4]); wait, j = [], 0
            for o in dp:
                while j < len(ar) and ar[j][4] <= o[2] - 60: wait.append(ar[j]); j += 1
                while wait and o[2] - wait[0][4] > 2400: inn.append(wait.pop(0))
                if wait: wait.pop(0)
                else: ut.append(o)
            inn += wait + ar[j:]
        day[f"{d:%Y%m%d}"] = [sorted(use[o[6]] for o in ut), sorted(use[o[6]] for o in inn)]
    assert len(tr) > 1000 and len(day) >= 5, (len(tr), len(day))
    bas.update(sn=sn, trips=tr, day=day, pl={**bas["pl"], **pl})


def bygg(mapp, ut):
    os.environ["TZ"] = "Europe/Stockholm"; import time; time.tzset()
    ut = pathlib.Path(ut); ut.mkdir(parents=True, exist_ok=True)
    for p in ("/tmp/rt", "/tmp/kth", "/tmp/kd"): os.makedirs(p, exist_ok=True)
    import shutil
    mapp, k = pathlib.Path(mapp).resolve(), pathlib.Path("/tmp/kd/dagar")
    k.unlink() if k.is_symlink() else shutil.rmtree(k, ignore_errors=True); k.mkdir(parents=True)
    for f in mapp.glob("*-??.csv.gz"):   # bara kompletta dagar
        d3 = [mapp / f.name.replace(".csv.gz", x) for x in (".csv.gz", ".plan.csv.gz", ".tider.csv.gz")]
        if all(x.exists() for x in d3):
            for x in d3: (k / x.name).symlink_to(x)
    bas = json.loads(gzip.open(ROT / "app/bas.json.gz", "rt").read())
    P = None
    with tempfile.TemporaryDirectory() as d:
        try:
            f = os.environ.get("NATT_GTFS")
            if not f:
                sys.path.insert(0, str(ROT / "skript")); import hamta
                hamta.TAK = 1500; f = f"{d}/st.zip"; hamta.ladda("gtfs-static/sl", (IDAG - dt.timedelta(1)).isoformat(), f)
                if not zipfile.is_zipfile(f):
                    import subprocess; subprocess.run(["7z", "x", "-y", "-bso0", "-bsp0", f"-o{d}/st", f], check=False)
                    with zipfile.ZipFile(f"{d}/ny.zip", "w") as z:
                        for x in pathlib.Path(f"{d}/st").rglob("*.txt"): z.write(x, x.name)
                    f = f"{d}/ny.zip"
            sys.path.insert(0, str(ROT / "app/analys")); import start
            try: P = start.plan(f, IDAG - dt.timedelta(1))
            except Exception as e: print("Första och sista tåget kunde inte räknas:", type(e).__name__, str(e)[:200])
            tidtabell(bas, f, IDAG - dt.timedelta(1)); print("tidtabell:", len(bas["trips"]), "turer till", max(bas["day"]))
        except Exception as e:
            print("Tidtabellen kunde inte förnyas, den inbyggda används:", type(e).__name__, str(e)[:200])
    json.dump(bas, open("/tmp/rt/app.json", "w"), ensure_ascii=False)
    import pickle
    sys.path.insert(0, str(ROT / "app/analys"))
    import ev
    E = ev.build26(); pickle.dump(E, open("/tmp/kth/e26.pkl", "wb")); print("händelser:", len(E[0]))
    import dag, stn
    J = dag.build(); bas["dag"] = dict(e=J["e"][:1], d={d: x for d, x in J["d"].items() if x["i"] == 0})
    bas["stn"] = stn.build(); print("dagar:", len(bas["stn"]["d"]), "till", bas["stn"]["d"][-1], "tidtabell från", bas["stn"]["t0"])
    if P:
        import start, era
        bas["start"] = start.bygg(P, E[0], bas["stn"]["t0"], {str(d) for d in era.eras()[1]}); print("börjar och tas ur:", len(bas["start"]["u"]), "tider")
    try:
        import trafik, era
        bas["trf"] = trafik.norm(str(mapp), {k: v[0] for k, v in bas["pl"].items()}, bas["stn"]["t0"], {str(d) for d in era.eras()[1]})
        print("normal trafik:", len(bas["trf"]["n"]), "delsträckor, dagar", bas["trf"]["d"])
    except Exception as e:
        print("Normal trafik kunde inte räknas:", type(e).__name__, str(e)[:200])
    import sido
    try:
        import era
        bas["sido"] = sido.build(str(mapp.parent / "perioder"), bas["stn"]["t0"], {str(d) for d in era.eras()[1]}, str(mapp.parent / "larm"))
        print("står undan:", len(bas["sido"]["m"]), "mönster,", len(bas["sido"]["h"]), "vid störning,", bas["sido"]["n"], "sparade")
    except Exception as e:
        print("Sidospåren kunde inte räknas:", type(e).__name__, str(e)[:200])
    assert len(bas["stn"]["d"]) >= 85 and len(bas["stn"]["s"]) >= 20, "För lite data, sidan byts inte ut"
    # den förra tidtabellens dagar ligger i en egen fil, som appen hämtar först när någon väljer en sådan dag. Sidan blir då mycket mindre
    S = bas["stn"]; gam = {s: {d: v for d, v in x.items() if d < S["t0"]} for s, x in S["s"].items()}
    (ut / "gammal.json").write_text(json.dumps(gam, ensure_ascii=False, separators=(",", ":")))
    bas["stn"] = {**S, "s": {s: {d: v for d, v in x.items() if d >= S["t0"]} for s, x in S["s"].items()}, "g": f"gammal.json?v={S['d'][-1]}"}
    h = (ROT / "app/skal.html").read_text(); assert h.count("/*DATA*/") == 1
    h = h.replace("/*DATA*/", json.dumps(bas, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    (ut / "index.html").write_text(h)
    for x in ("ikon.png", "ikon512.png", "app.webmanifest"): (ut / x).write_bytes((ROT / "app" / x).read_bytes())
    (ut / ".nojekyll").write_text(""); print("klart,", len(h) // 1000, "kB")


if __name__ == "__main__":
    if sys.argv[1] == "saknas": print(" ".join(saknas(sys.argv[2], int((sys.argv[3:] or [6])[0]))))
    else: bygg(sys.argv[2], sys.argv[3])
