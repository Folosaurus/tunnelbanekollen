# Tunnelbanekollen

Hämtar historisk trafikdata för Stockholms tunnelbana från Trafiklabs arkiv KoDa och letar efter vändningar och långa stopp.

- **Starta:** Actions, *Hämta historik*, *Run workflow*. Ange första och sista datum.
- **Resultat:** grenen `data`, en liten fil per dag med bara tunnelbanan.
- **Nyckel:** ligger som hemligheten `KODA_KEY` under Settings, Secrets and variables, Actions. Skriv den aldrig i en fil.
- Redan hämtade dagar hoppas över, så en avbruten körning kan startas om.

Data: SL via Trafiklab, CC0 1.0. Inofficiellt projekt utan koppling till SL.
