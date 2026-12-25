"""Testar om tåg på stickspår syns i SL:s historiska fordonspositioner (KoDa).

Sparar för en dag: alla fordon inom en ruta runt en plats, samt alla tunnelbanefordon som rapporterar utan tur.
Nyckeln läses från KODA_KEY och skrivs aldrig ut.
Användning: python positioner.py <utmapp> <datum> [lat_min lat_max lon_min lon_max]
"""
import gzip, pathlib, subprocess, sys, tempfile
from google.transit import gtfs_realtime_pb2 as rt
from hamta import FORDON, Fel, ladda, skriv

RUTA = (59.2725, 59.2825, 18.0890, 18.1010)  # Skogskyrkogården med stickspåret söder om stationen


def main():
    ut, datum = pathlib.Path(sys.argv[1]), sys.argv[2]
    ruta = tuple(map(float, sys.argv[3:7])) if len(sys.argv) >= 7 else RUTA
    mal = ut / f"{datum}.pos.csv.gz"
    if mal.exists():
        return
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
        tb, utan, iruta = set(), set(), set()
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
                metro = bool(FORDON.match(fid))
                inne = ruta[0] <= la <= ruta[1] and ruta[2] <= lo <= ruta[3]
                if metro:
                    tb.add(fid)
                    if not tur:
                        utan.add(fid)
                if inne:
                    iruta.add(fid)
                if inne or (metro and not tur):
                    rader.append((nu, v.timestamp or "", fid, tur, v.trip.schedule_relationship, f"{la:.6f}", f"{lo:.6f}",
                                  f"{v.position.bearing:.0f}", f"{v.position.speed:.1f}", v.stop_id[-7:], v.current_status, int(inne)))
        if not lasta:
            raise Fel("Inga läsbara filer i arkivet")
        skriv(mal, ["sedd", "tid", "fordon", "tur", "typ", "lat", "lon", "riktning", "fart", "stopp", "status", "i_rutan"], rader)
        print(f"  {lasta} lästa, {trasiga} trasiga, {len(tb)} tunnelbanefordon, {len(utan)} av dem någon gång utan tur, "
              f"{len(iruta)} fordon i rutan, {len(rader)} rader", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Fel as e:
        print(f"  FEL: {e}", flush=True)
        sys.exit(1)
