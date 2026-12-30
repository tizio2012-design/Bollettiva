# Bollettiva - scarica offerte ARERA (Portale Offerte open data)
import urllib.request, urllib.error, ssl, sys, http.cookiejar
from pathlib import Path
from datetime import date, timedelta
BASE=Path(__file__).resolve().parent
DEST=BASE/"offerte"; DEST.mkdir(exist_ok=True)
ctx=ssl.create_default_context()
HEADERS={
 "User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
 "Accept":"text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
 "Accept-Language":"it-IT,it;q=0.9,en;q=0.8",
 "Referer":"https://www.ilportaleofferte.it/portaleOfferte/it/open-data.page",
 "Connection":"keep-alive",
}
opener=urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
try:
    print("Visito prima la pagina open data...")
    opener.open(urllib.request.Request("https://www.ilportaleofferte.it/portaleOfferte/it/open-data.page",headers=HEADERS),timeout=60).read()
    print("  pagina aperta")
except Exception as e:
    print("  pagina non aperta:",e)
mancanti=[]
for tipo in ["E","G"]:
    fatto=False
    for indietro in range(0,8):
        d=date.today()-timedelta(days=indietro)
        nome=f"PO_Offerte_{tipo}_MLIBERO_{d:%Y%m%d}.xml"
        url=f"https://www.ilportaleofferte.it/portaleOfferte/resources/opendata/csv/offerteML/{d:%Y}_{d.month}/{nome}"
        try:
            print("Scarico",nome,"...",flush=True)
            dati=opener.open(urllib.request.Request(url,headers=HEADERS),timeout=120).read()
            if len(dati)<10000 or b"<" not in dati[:200]:
                print("  file non valido, provo il giorno prima"); continue
            (DEST/nome).write_bytes(dati)
            print("  OK",len(dati)//1024,"KB ->",DEST/nome)
            fatto=True; break
        except Exception as e:
            print("  non trovato:",e)
    if not fatto:
        mancanti.append(tipo); print("ATTENZIONE: offerte",tipo,"non scaricate.")
if mancanti:
    print("FERMO: scarico incompleto",mancanti,"- il generatore non deve partire"); sys.exit(1)
print("Download finito.")
