"""Hämtar SL:s historiska realtidsdata från KoDa, en dag i taget, och sparar bara tunnelbanan.

Nyckeln läses från miljövariabeln KODA_KEY och skrivs aldrig ut.
Användning: python hamta.py <utmapp> 2026-12-22 [2026-12-21 ...]
"""
import csv, gzip, io, os, pathlib, re, shutil, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request, zipfile
from google.transit import gtfs_realtime_pb2 as rt

BAS = os.environ.get("KODA_BAS", "https://api.koda.trafiklab.se/KoDa/api/v2")
PAUS = int(os.environ.get("KODA_PAUS", "30"))
TAK = int(os.environ.get("KODA_TAK_MIN", "75")) * 60
FORDON = re.compile(r"^9031001002[57]")
GRUPP = {"9011001001000000": "10", "9011001001100000": "11", "9011001001300000": "13", "9011001001400000": "14",
         "9011001001700000": "17", "9011001001800000": "18", "9011001001900000": "19"}


class Fel(Exception):
    pass


def ladda(stig, datum, mal):
    """Hämtar en fil. KoDa svarar 202 medan arkivet skapas."""
    url = f"{BAS}/{stig}?" + urllib.parse.urlencode({"date": datum, "key": os.environ["KODA_KEY"].strip()})
    start, forsok = time.time(), 0
    while time.time() - start < TAK:
        try:
            with urllib.request.urlopen(url, timeout=600) as r:
                if r.status == 200:
                    with open(mal, "wb") as f:
                        shutil.copyfileobj(r, f, 1 << 20)
                    return
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404):
                text = e.read(300).decode("utf-8", "replace").replace(os.environ["KODA_KEY"].strip(), "***")
                raise Fel(f"KoDa svarade {e.code}: {text}") from None
            forsok += 1
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
            forsok += 1  # tillfälligt nätfel, inga detaljer skrivs ut
        if forsok > 20:
            raise Fel("För många tillfälliga fel")
        time.sleep(PAUS)
    raise Fel("Arkivet blev inte klart i tid")


def skriv(fil, rubrik, rader):
    fil.parent.mkdir(parents=True, exist_ok=True)
    tmp = fil.with_suffix(".tmp")
    with open(tmp, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz, io.TextIOWrapper(gz, "utf-8", newline="") as t:
        w = csv.writer(t)
        w.writerow(rubrik)
        w.writerows(rader)
    tmp.rename(fil)


def realtid(datum, ut, tmp):
    arkiv, mapp = tmp / "rt.7z", tmp / "rt"
    ladda("gtfs-rt/sl/TripUpdates", datum, arkiv)
    print(f"  realtid: {arkiv.stat().st_size / 1e6:.0f} MB", flush=True)
    p = subprocess.run(["7z", "x", "-y", "-bso0", "-bsp0", f"-o{mapp}", str(arkiv)], capture_output=True, text=True)
    if p.returncode > 1:
        raise Fel("Arkivet gick inte att packa upp")
    arkiv.unlink()
    filer = sorted(f for f in mapp.rglob("*") if f.is_file())
    D, sist, lasta, trasiga, tider = {}, 0, 0, 0, []
    for f in filer:
        # Flödet behåller passerade stopp i cirka 10 minuter, så en bild per 40 sekunder räcker.
        try:
            data = f.read_bytes()
            h = rt.FeedMessage()
            if data[:2] == b"\x1f\x8b":
                data = gzip.decompress(data)
            h.ParseFromString(data)
        except Exception:
            trasiga += 1
            continue
        nu = h.header.timestamp
        if nu - sist < 40 and nu >= sist:
            continue
        sist = nu
        lasta += 1
        tider.append(nu)
        for e in h.entity:
            u = e.trip_update
            if not FORDON.match(u.vehicle.id):
                continue
            for s in u.stop_time_update:
                k = (u.vehicle.id[-6:], u.trip.trip_id, u.trip.start_date, s.stop_sequence)
                # senaste värdet vinner; 'sedd' visar om tiden var känd eller prognos
                D[k] = (u.trip.schedule_relationship, u.trip.start_time, s.stop_id[-7:], s.arrival.time or "", s.departure.time or "", nu)
    if not lasta:
        raise Fel("Inga läsbara filer i arkivet")
    skriv(ut / f"{datum}.csv.gz", ["omlopp", "tur", "datum", "ordning", "typ", "starttid", "stopp", "ankomst", "avgang", "sedd"],
          (k + v for k, v in sorted(D.items())))
    luckor = [(a, b - a) for a, b in zip(tider, tider[1:]) if b - a > 600]
    print(f"  {len(filer)} filer, {lasta} lästa, {trasiga} trasiga, {len(D)} stopp, {len({k[1] for k in D})} turer, {len(luckor)} luckor över 10 min", flush=True)
    skriv(ut / f"{datum}.tider.csv.gz", ["tid"], ([t] for t in tider))


def tidtabell(datum, ut, tmp):
    fil = tmp / "st.zip"
    ladda("gtfs-static/sl", datum, fil)
    if not zipfile.is_zipfile(fil):
        m = tmp / "st"
        subprocess.run(["7z", "x", "-y", "-bso0", "-bsp0", f"-o{m}", str(fil)], check=False, capture_output=True)
        oppna = lambda n: next(m.rglob(n)).open("rb")
    else:
        z = zipfile.ZipFile(fil)
        oppna = lambda n: z.open(next(x for x in z.namelist() if x.endswith(n)))
    las = lambda n: csv.DictReader(io.TextIOWrapper(oppna(n), "utf-8-sig", newline=""))
    dag = datum.replace("-", "")
    import datetime as dt
    vd = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"][dt.date.fromisoformat(datum).weekday()]
    aktiv = {r["service_id"] for r in las("calendar.txt") if r[vd] == "1" and r["start_date"] <= dag <= r["end_date"]}
    for r in las("calendar_dates.txt"):
        if r["date"] == dag:
            (aktiv.add if r["exception_type"] == "1" else aktiv.discard)(r["service_id"])
    T = {r["trip_id"]: GRUPP[r["route_id"]] for r in las("trips.txt") if r["route_id"] in GRUPP and r["service_id"] in aktiv}
    E = {}
    for r in las("stop_times.txt"):
        t = r["trip_id"]
        if t in T:
            q = int(r["stop_sequence"])
            e = E.setdefault(t, [None, None])
            if e[0] is None or q < e[0][0]:
                e[0] = (q, r["departure_time"], r["stop_id"][-7:])
            if e[1] is None or q > e[1][0]:
                e[1] = (q, r["arrival_time"], r["stop_id"][-7:])
    skriv(ut / f"{datum}.plan.csv.gz", ["tur", "linje", "fran", "avgang", "till", "ankomst"],
          sorted((t, T[t], a[2], a[1], b[2], b[1]) for t, (a, b) in E.items()))
    print(f"  tidtabell: {len(E)} turer", flush=True)


def main():
    ut, fel = pathlib.Path(sys.argv[1]), 0
    if not os.environ.get("KODA_KEY", "").strip():
        sys.exit("KODA_KEY saknas. Lägg in den under Settings, Secrets and variables, Actions.")
    for datum in sys.argv[2:]:
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", datum):
            sys.exit(f"Ogiltigt datum: {datum!r}")
        print(datum, flush=True)
        t = time.time()
        for namn, f in ((f"{datum}.csv.gz", realtid), (f"{datum}.plan.csv.gz", tidtabell)):
            if (ut / namn).exists():
                continue
            with tempfile.TemporaryDirectory() as d:
                try:
                    f(datum, ut, pathlib.Path(d))
                except Fel as e:
                    fel += 1
                    print(f"  FEL: {e}", flush=True)
        print(f"  klar på {(time.time() - t) / 60:.1f} min", flush=True)
    sys.exit(1 if fel else 0)


if __name__ == "__main__":
    main()
