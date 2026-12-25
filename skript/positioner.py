"""Hämtar tunnelbanetågens positioner för en dag ur KoDa, även tåg som rapporterar utan tur.

Sparar bara sammanhängande sändningar: var och när varje tåg började och slutade sända. Nyckeln läses från KODA_KEY och skrivs aldrig ut.
Användning: python positioner.py <utmapp> <datum>
"""
import csv, gzip, pathlib, subprocess, sys, tempfile
from google.transit import gtfs_realtime_pb2 as rt
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "app/analys"))
import sido
from hamta import FORDON, Fel, ladda, skriv

def main():
    ut, datum = pathlib.Path(sys.argv[1]), sys.argv[2]
    mal = ut / f"{datum}.per.csv.gz"
    if mal.exists():
        return
    ut.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        tmp = pathlib.Path(d)
        arkiv, mapp = tmp / "vp.7z", tmp / "vp"
        ladda("gtfs-rt/sl/VehiclePositions", datum, arkiv)
        print(f"  positioner: {arkiv.stat().st_size / 1e6:.0f} MB", flush=True)
        p = subprocess.run(["7z", "x", "-y", "-bso0", "-bsp0", f"-o{mapp}", str(arkiv)], capture_output=True, text=True)
        if p.returncode > 1:
            raise Fel("Arkivet gick inte att packa upp")
        arkiv.unlink()
        rader, sist, lasta, trasiga = [], 0, 0, 0
        tb, utan, forra = set(), set(), {}
        for f in sorted(x for x in mapp.rglob("*") if x.is_file()):
            try:
                data = f.read_bytes()
                if data[:2] == b"\x1f\x8b":
                    data = gzip.decompress(data)
                h = rt.FeedMessage()
                h.ParseFromString(data)
            except Exception:
                trasiga += 1
                continue
            nu = h.header.timestamp
            if nu - sist < 20 and nu >= sist:
                continue
            sist = nu
            lasta += 1
            for e in h.entity:
                v = e.vehicle
                fid, tur, la, lo = v.vehicle.id, v.trip.trip_id, v.position.latitude, v.position.longitude
                if not FORDON.match(fid):
                    continue
                tb.add(fid)
                if not tur:
                    utan.add(fid)
                nyckel = (v.timestamp or nu, tur)
                if forra.get(fid) == nyckel:
                    continue
                forra[fid] = nyckel
                rader.append((fid[-6:], v.timestamp or nu, tur, f"{la:.5f}", f"{lo:.5f}", f"{v.position.bearing:.0f}", nu))
        if not lasta:
            raise Fel("Inga läsbara filer i arkivet")
        skriv(mal, sido.FALT, sido.perioder(r[:5] for r in rader))
        print(f"  {lasta} lästa, {trasiga} trasiga, {len(tb)} tåg, {len(utan)} av dem någon gång utan tur, {len(rader)} rader", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Fel as e:
        print(f"  FEL: {e}", flush=True)
        sys.exit(1)
