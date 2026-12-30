"""Bevakar tunnelbanan var femte minut, så att appen vet vilka tåg som försvunnit innan den öppnades.

Läser SL:s realtidsflöden från Trafiklab med nyckeln i REALTIME_KEY (skrivs aldrig ut) och uppdaterar en lägesfil.
Användning: python vakt.py <lagesfil.json>
"""
import gzip, json, math, os, pathlib, re, sys, time, urllib.error, urllib.request

ROT = pathlib.Path(__file__).resolve().parent.parent
FORDON = re.compile(r"^90310010025[0-2]")
EJ = ("hiss", "rulltrapp", "entré", "uppgång", "biljetthall", "utgång", "trygghet", "väntetid", "skyltsystem", "bussterminal")
FARG = {"9011001001000000": "1", "9011001001100000": "1", "9011001001300000": "2", "9011001001400000": "2",
        "9011001001700000": "0", "9011001001800000": "0", "9011001001900000": "0"}
LINJE = {k: k[9:11] for k in FARG}
ds = lambda p, q: math.hypot((p[0] - q[0]) * 111320, (p[1] - q[1]) * 56700)


def hamta(namn):
    req = urllib.request.Request(f"https://opendata.samtrafiken.se/gtfs-rt/sl/{namn}.pb?key=" + os.environ["REALTIME_KEY"].strip(), headers={"Accept-Encoding": "gzip"})
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                b = r.read(); return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
        except urllib.error.HTTPError as e:
            if e.code in (400, 401, 403, 404, 429) or i == 2:
                sys.exit(f"Trafiklab svarade {e.code} för {namn}")
        except (urllib.error.URLError, TimeoutError, OSError):
            if i == 2: sys.exit(f"Ingen kontakt med Trafiklab för {namn}")
        time.sleep(4)


def las(vp, tu, sa):
    """protobuf -> enkla listor"""
    from google.transit import gtfs_realtime_pb2 as rt
    h = rt.FeedMessage(); h.ParseFromString(vp); nu = h.header.timestamp; V = {}
    for e in h.entity:
        v = e.vehicle
        if FORDON.match(v.vehicle.id):
            i = v.vehicle.id[-5:]; x = (v.timestamp or nu, v.trip.trip_id, round(v.position.latitude, 5), round(v.position.longitude, 5))
            if i not in V or x[0] > V[i][0]: V[i] = x
    h = rt.FeedMessage(); h.ParseFromString(tu); T = []
    for e in h.entity:
        u = e.trip_update
        if FORDON.match(u.vehicle.id) and u.trip.schedule_relationship != 3:
            T.append((u.vehicle.id[-5:], u.trip.trip_id, u.trip.schedule_relationship, [(s.stop_sequence, s.stop_id[-7:], s.arrival.time, s.departure.time) for s in u.stop_time_update]))
    A = None
    if sa is not None:
        h = rt.FeedMessage(); h.ParseFromString(sa); A = []
        for e in h.entity:
            a = e.alert; L = sorted({i.route_id for i in a.informed_entity if i.route_id in FARG})
            if not L: continue
            sv = lambda t: next((x.text for x in t.translation if x.language in ("sv", "")), t.translation[0].text if t.translation else "")
            r, x = sv(a.header_text), sv(a.description_text); P = [p for p in a.active_period]
            f = min((p.start for p in P if p.start), default=nu); t = max((p.end for p in P), default=0)
            if any(w in (r + " " + x).lower() for w in EJ) or t - f > 43200 and t: continue
            A.append(dict(id=e.id, rubrik=r[:160], text=x[:1200], fran=f, linjer=[LINJE[k] for k in L], farg=sorted({FARG[k] for k in L})))
    return nu, V, T, A


def las_vp(vp):
    """bara positionerna"""
    from google.transit import gtfs_realtime_pb2 as rt
    h = rt.FeedMessage(); h.header.gtfs_realtime_version = "2.0"; return las(vp, h.SerializeToString(), None)


# vid eller nära depå, slutstationer och Alvik: där är det vardag att tomma tåg försvinner
VARDAG = {"Högdalen", "Vällingby", "Liljeholmen", "Gullmarsplan", "Skärmarbrink", "Rissne", "Midsommarkransen", "Hökarängen", "Åkeshov", "Globen",
          "Axelsberg", "Telefonplan", "Alby", "Alvik", "Kungsträdgården", "Hjulsta", "Akalla", "Norsborg", "Ropsten", "Fruängen", "Mörby centrum",
          "Skarpnäck", "Farsta strand", "Hagsätra", "Hässelby strand"}


SLUT = {"Kungsträdgården", "Hjulsta", "Akalla", "Norsborg", "Ropsten", "Fruängen", "Mörby centrum", "Skarpnäck", "Farsta strand", "Hagsätra", "Hässelby strand"}


DEPN = SLUT | {"Högdalen", "Vällingby", "Liljeholmen", "Gullmarsplan", "Skärmarbrink", "Blåsut", "Rissne", "Midsommarkransen", "Globen"}


def delvis(L, nu, i, f, st):
    """tåg i trafik som bara syns på en kort bit av banan, ofta varv efter varv. De dyker upp tomma mitt på linjen och har inte stått parkerade"""
    u = f.get("u")
    if not u or abs(u["t"] - f["t0"]) > 5: return 0
    K = L.setdefault("bitar", {}); B = [b for b in K.get(i, []) if nu - b[0] < 43200 and b[0] != f["t0"]]
    varv = any(ds(b[1], u["p"]) < 1700 and ds(b[2], f["p"]) < 1700 for b in B)
    K[i] = (B + [[f["t0"], [round(x, 5) for x in u["p"]], [round(x, 5) for x in f["p"]]]])[-6:]
    return int(varv or f["t"] - f["t0"] < 300 and not any(ds(u["p"], st[n]) < 1500 for n in DEPN if n in st))


def spara(L, nu, st, spar):
    """skriver ner särskilda händelser: ett tomt tåg tystnade vid ett sidospår för minst 10 min sedan medan andra tåg rullade förbi.
    Appen räknar det som en särskild händelse efter 20 min, kortare gånger sparas som underlag.
    De ligger kvar i fyra dygn. Då finns de också i nattens arkiv, som är det beständiga."""
    H = L.setdefault("hand", {})
    for i, f in L["tag"].items():
        d, s = min((ds(f["p"], q), n) for n, q in st.items())
        if f.get("tog") or f.get("varv"): H.pop(f"{i}|{f['t']}", None)   # ett annat nummer tog vid: bara ett nummerbyte
        if not f.get("tyst") or f.get("os") or f.get("tog") or f.get("varv") or not f["u"] or f["m"] <= 700 or d > 700 or s not in spar: continue
        k = f"{i}|{f['t']}"; igen = f.get("igen", {}).get("t", 0)
        if k not in H and (len(f["pass"]) < 3 or (igen or nu) - f["t"] < 600): continue
        h = H.setdefault(k, dict(s=s, a=f["t"], o=i, fr=min((ds(f["u"]["p"], q), n) for n, q in st.items())[1], st=f.get("D", {}).get("rubrik", "")))
        h.update(b=igen, n=len(f["pass"]))
        if not h["st"] and "fore" not in h:
            nara = [n.lower() for n, q in st.items() if ds(q, st[s]) < 1200]
            F = [x for x in L.get("stor", []) if i[0] in x["farg"] and 0 < f["t"] - x["sist"] < 21600 and any(n in (x["rubrik"] + " " + x["text"]).lower() for n in nara)]
            h["fore"] = (lambda x: [x["rubrik"], x["sist"]])(max(F, key=lambda x: x["sist"])) if F else 0
    # samma nummer sänder igen: tåget är tillbaka
    for k, h in list(H.items()):
        f = L["tag"].get(h["o"])
        if f and f["t0"] > h["a"] + 60 and f["t0"] - h["a"] < 21600 and not h.get("till") and ds(f["p0"], st[h["s"]]) > 2000:
            del H[k]; continue   # dök upp på en annan del av linjen: det stod aldrig parkerat
        if f and not h.get("till") and f["t0"] > h["a"] + 60 and (not h["b"] or f["t0"] <= h["b"] + 60):
            h.update(b=f["t0"], till=min((ds(f["p0"], q), n) for n, q in st.items())[1])
    for k in [k for k, h in H.items() if nu - h["a"] > 345600]: del H[k]
    for i in [i for i, b in L.get("bitar", {}).items() if nu - b[-1][0] > 43200]: del L["bitar"][i]


FG = {"0": "G", "1": "B", "2": "R"}


def rorelser(L, nu, T, V, pl, st, glapp):
    """vilka delsträckor som tåg faktiskt har kört, och var de vände. En passage räknas när tiden har gått och turen ligger kvar i flödet:
    ställs turen in på vägen försvinner den innan. Vid stopp ligger nästa tur ofta kvar med tidtabellens tider fast tåget aldrig kom fram.
    Ett tåg kan inte vara på två ställen: en tur räknas först när numrets förra tur är slut, och positionen måste stämma."""
    if glapp or "kap" not in L: L.update(seg={}, sv={}, vd=[], mal={}, kap={}, segf=nu - 600)
    G, B, W, M, C = L["seg"], L["sv"], L["vd"], L["mal"], L["kap"]
    def kort(i, a, b, t, tur, t0):
        f, c = B.get(i), C.get(i); h = c if c and c[2] != tur else f and [f[1], f[2]]
        if f and t <= f[2]: return
        # hann tåget från där det senast var till a? Annars är turen bara tidtabell
        if h and h[0] != a and h[0] in st and a in st and ds(st[h[0]], st[a]) > max(0, t0 - h[1]) * 15 + 300 or h and t <= h[1]: return
        k = FG[i[0]] + a + ">" + b; v = G.setdefault(k, [])
        if not any(abs(t - x) < 40 for x in v): v.append(t)
        if c and c[2] != tur:   # förra turen avbröts på vägen, och nu kör numret en annan tur: det vände där
            y = a if a in c[3] else c[0]   # det kan ha hunnit någon station till innan det vände
            if t - c[1] < 5400 and y not in SLUT: W.append([i, y, c[1], t])
            del C[i]
        elif f and f[1] == a and f[0] == b and t - f[2] < 5400 and a not in SLUT: W.append([i, a, f[2], t])   # kom från b till a och gick tillbaka mot b
        B[i] = [a, b, t]
    syns = {(i, tur) for i, tur, _, S in T if S}
    for i, (K, tur, n) in list(M.items()):
        if (i, tur) in syns: continue
        # borta ur flödet: framme om tiden har gått, annars inställd på vägen. Räkna då in resten av stationerna
        if K[-1][1] <= max(nu, n + 180):
            for (a, t0), (b, t) in zip(K, K[1:]):
                if a != b and t <= nu: kort(i, a, b, t, tur, t0)
        else:
            k = [x for x in K if x[1] <= n + 60]   # det sista som var säkert när turen senast syntes
            if k: C[i] = [*k[-1], tur, [x[0] for x in K[len(k):]][:4]]
        del M[i]
    slut = {}
    for i, tur, rel, S in sorted(T, key=lambda x: min([a or d for _, _, a, d in x[3] if a or d] or [0])):
        if not tur or rel == 1 and len(S) < 2 or i[0] not in FG: continue
        P = [(q, pl.get(s), a or d) for q, s, a, d in S if not (pl.get(s) or "").startswith("Kymlinge")]   # Kymlinge är ingen station
        if not P: continue
        e = slut.get(i, 0); slut[i] = max(e, P[-1][2])
        for (q1, a, x1), (q2, b, x2) in zip(P, P[1:]):
            if not a or not b or a == b or not 1 <= q2 - q1 <= 2 or not 0 < x2 <= nu or nu - x2 > 900 or x2 < e: continue
            v = V.get(i)
            if v and b in st and v[0] >= x2 and ds(v[2:4], st[b]) > (v[0] - x2) * 18 + 1500: continue
            kort(i, a, b, x2, tur, x1 or x2)
        # sista hållplatsen försvinner ur flödet direkt vid framkomst: minns den som gäller turen som körs nu
        if len(P) > 1 and P[-1][2] > nu and nu >= e and (P[0][2] <= nu or P[0][0] > 1): M[i] = [[[n, t] for (_, n, t), (_, _, v) in zip(P, P[1:] + P[-1:]) if n and v > nu - 60][-40:], tur, nu]
    for k in list(G):
        G[k] = sorted(x for x in G[k] if nu - x < 3000)
        if not G[k]: del G[k]
    L["vd"] = [w for w in W if nu - w[3] < 10800]
    for D, m in ((B, 7200), (C, 5400)):
        for i in [i for i, f in D.items() if nu - f[2 if D is B else 1] > m]: del D[i]


def vandningar(L, nu, T, pl, glapp):
    """dygnets vändningar: sista ankomst och nästa avgång från samma station.
    SL tar bort en tur några sekunder efter att den är klar. Därför sparas väntad ankomst och väntad nästa avgång vid varje titt,
    och vändningen skrivs in när tiden har passerat. Efter ett längre uppehåll börjar allt om, så att fel turer aldrig paras ihop."""
    if L.get("vver") != 2: L.update(vver=2, vand=[], vsist={}, vfran=nu, ank={}, nasta={}, kom={})
    if glapp or "kvar" not in L: L.update(ank={}, nasta={}, kom={}, vfran=nu, kvar=[], ut=[], gick={})
    K, N, C, W, Z = L["ank"], L["nasta"], L["kom"], L["vand"], L["vsist"]; tag = {}
    for i, tur, rel, S in T:
        if tur and rel != 1 and len(S) > 1: tag.setdefault(i, []).append((S[0][3] or S[0][2], S[-1][2] or S[-1][3], S, tur))
    def in_(i, d, s, tur):
        """tåget har gått på turen tur från hållplats s klockan d"""
        c = C.pop(i, None); ny = L["gick"].get(i) != tur; L["gick"][i] = tur
        if c and (c[2] == tur or not c[0] <= d or not pl.get(s) or pl.get(c[1]) != pl.get(s)):
            # numret börjar om från en annan station: tåget som kom in står troligen kvar där det kom in
            if c[2] != tur and pl.get(c[1]): L["kvar"].append([pl[c[1]], c[0], i])
            c = None
        if not c:
            if ny and pl.get(s): L["ut"].append([pl[s], d, i])   # ett tåg som gick ut utan att ha kommit in
            return
        n = pl[s]
        if d - c[0] < 3600: Z[n] = [c[0], d]   # senaste vändningen på varje station
        if n not in SLUT or d - c[0] >= 900: W.append([i, c[0], d, c[1], s, c[2], tur])
    for i in set(K) | set(N) | set(tag):
        X = sorted(tag.get(i, []), key=lambda x: x[0]); gar = next((x for x in X if (x[2][0][0] > 1 or x[0] <= nu) and x[1] > nu), None)
        # väntad ankomst som har passerat, och turen är inte längre igång
        if i in K and K[i][0] <= nu and not (gar and gar[3] == K[i][2]): C[i] = K.pop(i)
        if i in N and N[i][0] <= nu and i in C and (not gar or gar[3] == N[i][2]) and C[i][2] != N[i][2]:
            d, s, t = N.pop(i); d = gar[0] if gar and gar[2][0][0] == 1 else d; in_(i, d, s, t)
        if gar:
            if gar[2][0][0] == 1:
                if i in C and C[i][2] != gar[3] or i not in C and L["gick"].get(i) != gar[3] and i not in K: in_(i, gar[0], gar[2][0][1], gar[3])
            elif i in C and C[i][2] != gar[3]: C.pop(i)
            L["gick"][i] = gar[3]
            K[i] = [gar[1], gar[2][-1][1], gar[3]]
        n = next((x for x in X if x[0] > nu and x[2][0][0] == 1), None)
        if n: N[i] = [n[0], n[2][0][1], n[3]]
        elif i in N and N[i][0] < nu - 1200: del N[i]
        if i in C and nu - C[i][0] > 72000: del C[i]
        if i in K and nu - K[i][0] > 3600: del K[i]
    L["vand"] = [w for w in W if nu - w[1] < 100800]
    for k in ("kvar", "ut"): L[k] = [x for x in L[k] if nu - x[1] < 72000]
    L["gick"] = {i: t for i, t in L["gick"].items() if i in tag}


def steg(L, nu, V, T, A, st, pl):
    """uppdaterar läget L. st: station -> (lat, lon), pl: hållplats -> stationsnamn"""
    forra = L.get("t", 0); glapp = nu - forra > 600; G = L.setdefault("tag", {})
    if nu - forra > 3600: G.clear(); L["arr"] = {}; L["sedan"] = nu
    L["t"] = nu; L.setdefault("sedan", nu)
    if glapp: L["glapp"] = nu
    if A is not None:
        S = {s["id"]: s for s in L.get("stor", [])}
        for a in A: S[a["id"]] = {**a, "sist": nu}
        L["stor"] = [s for s in S.values() if nu - s["sist"] < 86400]   # ett dygn, så att appen kan visa vad som hänt
    for i, (t, tur, la, lo) in V.items():
        if nu - t > 900: continue
        f, p = G.get(i), [la, lo]
        if f and t <= f["t"]: continue
        if not f or f.get("tyst"):
            f = G[i] = dict(t0=t, p0=p, s0=t, sp=p, u=None, m=0, tur=tur)
        elif not tur and not f["u"]:
            f["u"] = dict(p=f["p"] if t - f["t"] < 900 else p, t=f["t"])
        f.update(t=t, p=p)
        if ds(p, f["sp"]) > 40: f["s0"], f["sp"] = t, p; f.pop("for", None)
        if tur: f.update(u=None, m=0, tur=tur)
        else:
            f["u"] = f["u"] or dict(p=p, t=t); f["m"] = round(max(f["m"], ds(p, f["u"]["p"]))); f["tur"] = ""
    # vilka tåg har passerat vilken station sedan sist, enligt stationstiderna
    P = {}
    for i, tur, rel, S in T:
        for q, s, a, d in S:
            x = d or a
            if x and x <= nu and pl.get(s): P.setdefault((pl[s], i[0]), []).append((x, i))
    nara = lambda p: min((ds(p, q), n) for n, q in st.items())
    for i, f in list(G.items()):
        if nu - f["t"] > 14400: del G[i]; continue
        if not f.get("tyst") and nu - f["t"] >= 480:
            f["tyst"] = 1; f["pass"] = []
            if delvis(L, nu, i, f, st): f["varv"] = 1
            if glapp: f["os"] = 1   # för långt mellan titt och titt: sista platsen är osäker
        d, n = nara(f["p"])
        if d > 900: continue
        fr, k = (f["t"], "pass") if f.get("tyst") else (f["s0"], "for")
        if not f.get("tyst") and nu - f["s0"] < 420: continue
        f[k] = sorted(set(f.get(k, [])) | {j for x, j in P.get((n, i[0]), []) if x > fr + 60 and j != i})
        if f.get("tyst"):
            for j, g in G.items():
                if j == i or g.get("tyst") or j[0] != i[0]: continue
                w = g["t0"] - f["t"]
                if -120 < w < 900 and ds(g["p0"], f["p"]) < 3500 and not any(ds(g["p0"], st[n]) < 400 and ds(f["p"], st[n]) > 1000 for n in SLUT if n in st): f["tog"] = 1   # start vid en slutstation längre bort är ett annat tåg
                elif w >= 900 and ds(g["p0"], f["p"]) < 1200: f.setdefault("igen", dict(id=j, t=g["t0"]))
            if "D" not in f:
                D = [s for s in L.get("stor", []) if i[0] in s["farg"] and s["fran"] - 900 <= f["t"] <= s["sist"] + 2700]
                if D: f["D"] = {k: v for k, v in max(D, key=lambda s: s["fran"]).items() if k in ("rubrik", "text", "fran", "linjer")}
    # sista ankomst per tåg, så att appen kan klocka vändningar som började innan den öppnades
    R = L.setdefault("arr", {})
    for i, tur, rel, S in T:
        if not S: continue
        q, s, a, d = S[-1]; f = S[0]
        if rel != 1 and tur:
            if a and a <= nu and len(S) > 1 or (a and a <= nu and not d):
                if R.get(i, {}).get("a", 0) < a: R[i] = dict(a=a, s=s, tur=tur)
        elif len(S) == 1 and i in R:
            x = f[2] or f[3]
            if f[0] <= 1 and x and x <= nu and x >= R[i]["a"] - 60: R[i]["ut"] = dict(t=x, s=f[1])
            elif f[0] > 1 and x and x <= nu and "ut" in R[i] and x >= R[i]["ut"]["t"]: R[i]["inn"] = dict(t=x, s=f[1])
    if T: vandningar(L, nu, T, pl, glapp); rorelser(L, nu, T, V, pl, st, glapp)
    # bara ankomster som ännu inte följts av en avgång: annars paras de ihop med fel tur i appen
    if T:
        C = L["kom"]
        for i in [i for i in R if i not in C or C[i][2] != R[i]["tur"]]: del R[i]
        for i, (a, s, tur) in C.items():
            if i not in R and nu - a < 14400: R[i] = dict(a=a, s=s, tur=tur)
    for i in [i for i, r in R.items() if nu - r["a"] > 14400]: del R[i]
    return L


if __name__ == "__main__":
    fil = pathlib.Path(sys.argv[1]); L = json.loads(fil.read_text()) if fil.exists() else {}
    if not os.environ.get("REALTIME_KEY", "").strip(): sys.exit("REALTIME_KEY saknas under Settings, Secrets and variables, Actions.")
    bas = json.loads(gzip.open(ROT / "app/bas.json.gz", "rt").read())
    # störningarna ändras sällan: hämta dem ungefär var tredje gång, så att kvoten räcker
    n = L.get("n", 0); L["n"] = n + 1
    nu, V, T, A = las(hamta("VehiclePositions"), hamta("TripUpdates"), hamta("ServiceAlerts") if n % 3 == 0 else None)
    steg(L, nu, V, T, A, {s[0]: (s[1], s[2]) for s in bas["st"]}, {k: v[0] for k, v in bas["pl"].items()})
    # extra koll: vid en störning tittar vi två gånger till innan nästa körning
    if any(nu - s["sist"] < 1200 for s in L.get("stor", [])) and not os.environ.get("KORT"):
        for _ in range(2):
            time.sleep(80); nu, V, T, _a = las_vp(hamta("VehiclePositions"))
            steg(L, nu, V, T, None, {s[0]: (s[1], s[2]) for s in bas["st"]}, {})
    spara(L, nu, {s[0]: (s[1], s[2]) for s in bas["st"]}, {x["n"] for x in bas["sid"] if x["k"] in ("Vändspår", "Uppställningsspår")} - VARDAG)
    fil.write_text(json.dumps(L, ensure_ascii=False, separators=(",", ":")))
    G = L["tag"].values(); print(time.strftime("%H:%M", time.localtime(nu)), len(V), "tåg i flödet,", sum(bool(f.get("tyst")) for f in G), "tysta,", sum(bool(f["u"]) for f in G), "utan tur,", len(L.get("stor", [])), "störningar,", fil.stat().st_size, "byte")
