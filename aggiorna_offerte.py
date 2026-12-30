# Bollettiva - scarica offerte ARERA aggiornate (Portale Offerte open data)
import urllib.request, ssl, sys
from pathlib import Path
from datetime import date, timedelta
BASE=Path(__file__).resolve().parent
DEST=BASE/"offerte"; DEST.mkdir(exist_ok=True)
ctx=ssl.create_default_context()
mancanti=[]
for tipo in ["E","G"]:
    fatto=False
    for indietro in range(0,8):
        d=date.today()-timedelta(days=indietro)
        nome=f"PO_Offerte_{tipo}_MLIBERO_{d:%Y%m%d}.xml"
        url=f"https://www.ilportaleofferte.it/portaleOfferte/resources/opendata/csv/offerteML/{d:%Y}_{d.month}/{nome}"
        try:
            print("Scarico",nome,"...",flush=True)
            req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 Bollettiva"})
            dati=urllib.request.urlopen(req,context=ctx,timeout=120).read()
            if len(dati)<10000 or b"<" not in dati[:200]:
                print("  file non valido, provo il giorno prima"); continue
            (DEST/nome).write_bytes(dati)
            print("  OK",len(dati)//1024,"KB ->",DEST/nome)
            fatto=True; break
        except Exception as e:
            print("  non trovato:",e)
    if not fatto:
        mancanti.append(tipo)
        print("ATTENZIONE: offerte",tipo,"non scaricate.")
if mancanti:
    print("FERMO: scarico incompleto",mancanti,"- il generatore non deve partire")
    sys.exit(1)
print("Download finito.")
