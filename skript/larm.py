"""Hämtar SL:s störningsmeddelanden för tunnelbanan för en dag ur KoDa.

En rad per meddelande: när det först och sist fanns i flödet, giltighet, linjer, stationer och text.
Nyckeln läses från KODA_KEY och skrivs aldrig ut. Användning: python larm.py <utmapp> <datum>
"""
import gzip, json, pathlib, subprocess, sys, tempfile
from google.transit import gtfs_realtime_pb2 as rt
from hamta import GRUPP, Fel, ladda


def main():
    ut, datum = pathlib.Path(sys.argv[1]), sys.argv[2]
    mal = ut / f"{datum}.larm.json"
    if mal.exists():
        return
    ut.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        tmp = pathlib.Path(d); arkiv, mapp = tmp / "a.7z", tmp / "a"
        ladda("gtfs-rt/sl/ServiceAlerts", datum, arkiv)
        print(f"  meddelanden: {arkiv.stat().st_size / 1e6:.1f} MB", flush=True)
        p = subprocess.run(["7z", "x", "-y", "-bso0", "-bsp0", f"-o{mapp}", str(arkiv)], capture_output=True, text=True)
        if p.returncode > 1:
            raise Fel("Arkivet gick inte att packa upp")
        A, sist, lasta = {}, 0, 0
        for f in sorted(x for x in mapp.rglob("*") if x.is_file()):
            try:
                b = f.read_bytes(); b = gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
                h = rt.FeedMessage(); h.ParseFromString(b)
            except Exception:
                continue
            nu = h.header.timestamp
            if 0 <= nu - sist < 55: continue
            sist = nu; lasta += 1
            for e in h.entity:
                a = e.alert
                L = sorted({GRUPP[i.route_id] for i in a.informed_entity if i.route_id in GRUPP})
                if not L: continue
                sv = lambda t: next((x.text for x in t.translation if x.language in ("sv", "")), t.translation[0].text if t.translation else "")
                k = (e.id, sv(a.header_text), sv(a.description_text))
                r = A.setdefault(k, dict(id=e.id, fran=nu, linjer=L, stopp=sorted({i.stop_id[-7:] for i in a.informed_entity if i.stop_id}), orsak=a.cause, effekt=a.effect,
                                         giltig=[[p.start, p.end] for p in a.active_period][:3], rubrik=k[1], text=k[2]))
                r["till"] = nu
        if not lasta:
            raise Fel("Inga läsbara filer i arkivet")
    mal.write_text(json.dumps(sorted(A.values(), key=lambda r: r["fran"]), ensure_ascii=False, indent=0))
    print(f"  {lasta} lästa, {len(A)} meddelanden om tunnelbanan", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Fel as e:
        print(f"  FEL: {e}", flush=True)
        sys.exit(1)
