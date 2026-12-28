# Bollettiva - Aggiornamento automatico indici mensili (PUN GME + PSV/CMEM ARERA)
# MODALITA PROVA di default: scrive indici-prova.json e indici-log.txt, NON tocca indici.json
# Solo con --scrivi aggiorna indici.json, e solo se TUTTI i controlli passano.
import sys, json, re, calendar, urllib.request, io
from pathlib import Path
from datetime import date, timedelta
BASE=Path(__file__).resolve().parent
MESI=["gennaio","febbraio","marzo","aprile","maggio","giugno","luglio","agosto","settembre","ottobre","novembre","dicembre"]
log=[]
def L(s): log.append(str(s)); print(s)
def mese_precedente(oggi):
    primo=oggi.replace(day=1); fine=primo-timedelta(days=1); return fine.replace(day=1),fine
def fascia(dt):
    # F1 lun-ven 8-19; F2 lun-ven 7-8 e 19-23, sab 7-23; F3 resto
    g,h=dt.weekday(),dt.hour
    if g<5 and 8<=h<19: return "PUN_F1"
    if (g<5 and (h==7 or 19<=h<23)) or (g==5 and 7<=h<23): return "PUN_F2"
    return "PUN_F3"
def pun_gme(inizio,fine):
    import gmewebapi
    gme=gmewebapi.GME()
    L("GME comandi oggetto: "+str([m for m in dir(gme) if not m.startswith("_")]))
    L("GME comandi modulo: "+str([m for m in dir(gmewebapi) if not m.startswith("_")]))
    import inspect
    L("GME firma getPrices: "+str(inspect.signature(gme.getPrices)))
    for nome in ("Market","Zone","Timeframe","PriceType"):
        cls=getattr(gmewebapi,nome,None)
        try: L(f"GME {nome}: "+str([(m.name,m.value) for m in cls]))
        except Exception as e: L(f"GME {nome}: {cls} ({e})")
    if hasattr(gme,"initialize"): gme.initialize()
    dati=gme.getPrices(int(inizio.strftime("%Y%m%d")),int(fine.strftime("%Y%m%d")))
    L(f"GME risposta tipo={type(dati).__name__} anteprima={str(dati)[:500]}")
    # Formati possibili: lista di dict con data/ora e prezzo, in euro/MWh
    somme={"PUN":[],"PUN_F1":[],"PUN_F2":[],"PUN_F3":[]}
    from datetime import datetime
    righe=dati if isinstance(dati,list) else dati.get("data",[]) if isinstance(dati,dict) else []
    for r in righe:
        if not isinstance(r,dict): continue
        prezzo=None; quando=None
        for k,v in r.items():
            kl=str(k).lower()
            if prezzo is None and any(x in kl for x in ("prezzo","price","pun","valore")):
                try: prezzo=float(str(v).replace(",","."))
                except: pass
            if quando is None and any(x in kl for x in ("data","date","ora","time","datetime")):
                for fmt in ("%Y-%m-%dT%H:%M:%S","%Y-%m-%d %H:%M:%S","%Y-%m-%d %H:%M","%d/%m/%Y %H:%M","%Y%m%d%H"):
                    try: quando=datetime.strptime(str(v)[:19],fmt); break
                    except: pass
        if prezzo is None or quando is None: continue
        if prezzo>10: prezzo/=1000.0  # euro/MWh -> euro/kWh
        somme["PUN"].append(prezzo); somme[fascia(quando)].append(prezzo)
    attese=(fine-inizio).days+1
    L(f"GME valori letti={len(somme['PUN'])} giorni mese={attese}")
    if len(somme["PUN"])<attese*20: raise ValueError("Dati GME incompleti")
    return {k:round(sum(v)/len(v),5) for k,v in somme.items() if v}
def psv_arera(inizio):
    # Comunicato ARERA CMEM: PDF con nome prevedibile, pubblicato i primi giorni del mese dopo
    mese=MESI[inizio.month-1]; anno=inizio.year
    succ=inizio.replace(day=28)+timedelta(days=4); succ=succ.replace(day=1)
    for giorno in range(1,11):
        nome=f"{str(succ.year)[2:]}.{succ.month:02d}.{giorno:02d}_Nota_CMEM_vulnerabili_gas_{mese}_{anno}_IT_eng-GB.pdf"
        url=f"https://www.arera.it/fileadmin/EN/PRESS/{succ.year}/{nome}"
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
            pdf=urllib.request.urlopen(req,timeout=30).read()
        except Exception:
            continue
        L(f"ARERA PDF trovato: {url}")
        from pypdf import PdfReader
        testo="\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(pdf)).pages)
        if mese not in testo.lower() or str(anno) not in testo: raise ValueError("PDF ARERA mese non confermato")
        m=re.search(r"CMEM[^\n]*?(\d+[.,]\d+)\s+(\d+[.,]\d+)\s+(\d+[.,]\d+)",testo)
        if not m: raise ValueError("Valore CMEM non trovato nel PDF")
        valori=[float(x.replace(".","").replace(",",".")) if x.count(",")==1 and len(x.split(",")[1])>3 else float(x.replace(",",".")) for x in m.groups()]
        # colonne: Euro/GJ, Euro/Smc, Euro/MWh -> serve Euro/Smc (0,2 - 2,5)
        candidati=[v for v in valori if 0.2<=v<=2.5]
        if len(candidati)!=1: raise ValueError(f"Colonne CMEM ambigue: {valori}")
        return round(candidati[0],6)
    raise ValueError("Comunicato ARERA CMEM non trovato (forse non ancora pubblicato)")
def main():
    scrivi="--scrivi" in sys.argv
    oggi=date.today(); inizio,fine=mese_precedente(oggi)
    etichetta=f"{MESI[inizio.month-1]} {inizio.year}"
    L(f"Indici cercati: {etichetta} | modalita={'SCRIVI' if scrivi else 'PROVA'}")
    vecchi={}
    if (BASE/"indici.json").exists(): vecchi=json.loads((BASE/"indici.json").read_text(encoding="utf-8"))
    if vecchi.get("mese")==etichetta and not scrivi:
        L("indici.json e gia a questo mese: calcolo comunque per confronto.")
    nuovi={"mese":etichetta,"fonte":"PUN Index GME e gas ARERA CMEM convertito"}
    nuovi.update(pun_gme(inizio,fine)); nuovi["PSV"]=psv_arera(inizio)
    # Controlli di sicurezza: intervallo assoluto e salto massimo 60% vs mese prima
    limiti={"PUN":(0.03,0.60),"PUN_F1":(0.03,0.70),"PUN_F2":(0.03,0.70),"PUN_F3":(0.02,0.60),"PSV":(0.20,2.50)}
    for k,(lo,hi) in limiti.items():
        v=nuovi.get(k)
        if v is None or not (lo<=v<=hi): raise ValueError(f"{k} fuori intervallo: {v}")
        old=vecchi.get(k)
        if old and vecchi.get("mese")!=etichetta and abs(v-old)/old>0.60:
            raise ValueError(f"{k} salto sospetto: {old} -> {v}")
    ordine=["mese","PUN","PUN_F1","PUN_F2","PUN_F3","PSV","fonte"]
    nuovi={k:nuovi[k] for k in ordine}
    L("Nuovi indici: "+json.dumps(nuovi,ensure_ascii=False))
    L("Vecchi indici: "+json.dumps(vecchi,ensure_ascii=False))
    (BASE/"indici-prova.json").write_text(json.dumps(nuovi,ensure_ascii=False,indent=1),encoding="utf-8")
    if scrivi:
        (BASE/"indici.json").write_text(json.dumps(nuovi,ensure_ascii=False,indent=1),encoding="utf-8")
        L("indici.json AGGIORNATO.")
    else:
        L("PROVA: indici.json NON toccato.")
if __name__=="__main__":
    try: main()
    except Exception as e:
        L(f"FERMO, niente aggiornato: {e}")
    (BASE/"indici-log.txt").write_text("\n".join(log),encoding="utf-8")
