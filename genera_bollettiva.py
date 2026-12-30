
# Bollettiva - Prova classifiche variabili prudenti: luce indice 12, gas indice 14
# Legge soltanto. Scrive classifica-ufficiale-v3.txt
import re, json, glob, collections
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import date, datetime
BASE=Path(__file__).resolve().parent
OFFERTE=BASE/"offerte"
if not OFFERTE.exists(): OFFERTE=BASE
NS="{http://www.acquirenteunico.it/schemas/SII_AU/OffertaRetail/01}"
OGGI=date.today(); CONSUMO=2700; CONSUMO_GAS=1100
# Valori novembre 2026, mese precedente: PUN Index GME e gas ARERA CMEM convertito
_ind=json.loads((BASE/"indici.json").read_text(encoding="utf-8")) if (BASE/"indici.json").exists() else {"mese":"novembre 2026","PUN":0.24885,"PUN_F1":0.27427,"PUN_F2":0.25916,"PUN_F3":0.22505,"PSV":0.964319,"fonte":"PUN Index GME e gas ARERA CMEM convertito"}
PUN=_ind["PUN"]; PUN_F1=_ind["PUN_F1"]; PUN_F2=_ind["PUN_F2"]; PUN_F3=_ind["PUN_F3"]; PSV=_ind["PSV"]; MESE_INDICI=_ind.get("mese",""); FONTE_INDICI=_ind.get("fonte","")
V2_CONTEGGI=collections.Counter()
V2_PRIMI={}
V2_CLASSIFICHE=[]
CODICE_REGIONE="16"; CODICE_PROVINCIA="073"; CODICE_COMUNE="073007"
def testo(el,nome):
    e=el.find(f".//{NS}{nome}")
    return e.text.strip() if e is not None and e.text else ""
def tutti(el,nome):
    return [e.text.strip() for e in el.findall(f".//{NS}{nome}") if e.text and e.text.strip()]
def norm_piva(v):
    s=re.sub(r"\D","",str(v or "")); return s.zfill(11) if s else ""
def ultimo(pat):
    f=sorted(glob.glob(str(OFFERTE/pat))); return Path(f[-1]) if f else None
def parse_data(s):
    try: return datetime.strptime(s.strip().split("_")[0],"%d/%m/%Y").date()
    except Exception: return None
def num(s):
    try: return float(str(s).replace(",","."))
    except Exception: return None
def euro(v): return f"{v:,.2f}".replace(",","X").replace(".",",").replace("X",".")
NEG=[r"nessun\w*\s+(penale|penali|onere|oneri|costo|costi)",r"senza\s+(penale|penali|onere|oneri)",r"non\s+(sono previsti|e previsto|è previsto|sono previste).{0,40}(penale|penali|onere|oneri)",r"reced\w+.{0,60}senza\s+(penale|penali|onere|oneri|costi)"]
def esito_penali(el):
    testi=[testo(el,"DESCRIZIONE")]; tipi=[]
    for c in el.findall(NS+"CondizioniContrattuali"):
        testi.append((c.findtext(NS+"DESCRIZIONE") or "").strip())
        tipi.append((c.findtext(NS+"TIPOLOGIA_CONDIZIONE") or "-").strip())
    trovato=[]
    for txt in testi:
        b=txt.lower()
        for cat,pat in [("PENALE",r"penale|penali"),("ONERE",r"oner[ei].{0,80}recesso|recesso.{0,80}oner[ei]"),("DA VERIFICARE",r"recesso anticipato|uscita anticipata|reced\w+ anticipatamente")]:
            for m in re.finditer(pat,b):
                estratto=txt[max(0,m.start()-160):m.end()+260]
                trovato.append("NESSUNA PENALE/ONERE DICHIARATO" if any(re.search(n,estratto.lower()) for n in NEG) else cat)
                break
    if "PENALE" in trovato: return "PENALE"
    if "ONERE" in trovato: return "ONERE"
    if "DA VERIFICARE" in trovato: return "DA VERIFICARE"
    if trovato: return "NESSUNA PENALE/ONERE DICHIARATO"
    if "05" in tipi: return "DA VERIFICARE"
    return "NESSUN SEGNALE NEI TESTI"
PULITE={"NESSUN SEGNALE NEI TESTI","NESSUNA PENALE/ONERE DICHIARATO"}

# --- Controllo onesta: offerte riservate / particolari / da verificare ---
RISERVATE=[
 (r"convenzione|guardia di finanza|forze armate|militari","offerta in convenzione per una categoria precisa"),
 (r"family\s*&\s*friends|family and friends","dal nome sembra riservata a familiari/amici di clienti o collaboratori: da verificare"),
 (r"soci coldiretti|soci autoproduttori|autoproduttori della cooperativa|prosumer","riservata a soci / autoproduttori (prosumer)"),
 (r"acquisto di pannelli|sottoscrivono contestualmente|contratto per l.acquisto|fotovoltaic\w*.{0,80}(acquisto|contratto|quote)|quote di fotovoltaico","legata all'acquisto di fotovoltaico o altro contratto"),
 (r"riservat\w+ ai soci|riservat\w+ agli associati|dedicat\w+ esclusivamente a","riservata a una categoria precisa, leggere la descrizione"),
 (r"guest star","nome che suggerisce un canale partner: da verificare sul sito del venditore"),
]
def motivi_particolare(nome,descrizione,condizioni,quota):
    testo_completo=(nome+" \n "+descrizione+" \n "+" \n ".join(condizioni)).lower()
    motivi=[]
    for pat,motivo in RISERVATE:
        if re.search(pat,testo_completo): motivi.append(motivo)
    nd=(nome+" "+descrizione).lower(); cond=" ".join(condizioni).lower()
    if re.search(r"collaboratori(?![a-z])|\bdipendenti\b",nd) or re.search(r"(riservat\w+|esclusiv\w+|dedicat\w+)[^.;]{0,70}(collaboratori|dipendenti)",cond):
        motivi.append("dal nome/descrizione sembra riservata a collaboratori o dipendenti")
    if "vulnerabil" in nd or re.search(r"riservat\w+[^.;]{0,90}vulnerabil",cond):
        motivi.append("dal nome/descrizione sembra per clienti vulnerabili o con provenienza precisa: da verificare")
    # quota scritta nel testo diversa da quella nei dati strutturati (caso Apiù)
    importi=[]
    for m in re.finditer(r"(\d{1,4}(?:[.,]\d{1,2})?)\s*(?:€|euro)\s*/?\s*(?:anno|pod)",descrizione.lower()):
        contesto=descrizione.lower()[max(0,m.start()-120):m.end()+40]
        if "anzich" in contesto or "invece di" in contesto: continue
        if any(k in contesto for k in ["quota","commercializzazione","corrispettivo","spese","costo fisso","componente fissa"]):
            v=num(m.group(1))
            if v is not None: importi.append(v)
    if importi and not any(abs(v-quota)<=1.0 for v in importi):
        motivi.append(f"quota scritta nella descrizione ({', '.join(euro(v) for v in importi)} euro/anno) diversa da quella nei dati ({euro(quota)} euro/anno): da verificare")
    return motivi
def etichette(nome,descrizione,condizioni):
    t=(nome+" "+descrizione+" "+" ".join(condizioni)).lower(); e=[]
    if "con fornitura in essere con altro operatore" in t or "nuovi clienti" in t: e.append("solo per chi cambia fornitore")
    if "attivano la fornitura via web" in t or "attivazione via web" in t or "solo online" in t: e.append("attivazione solo via web")
    if "obbligatorio" in t and "domiciliazione" in t: e.append("domiciliazione bancaria obbligatoria")
    if "recapito fatture a mezzo mail" in t or "bolletta web" in t: e.append("bolletta via mail/web")
    return e

def raccogli(path,tipo_indice,unita_consumo,soglia_spread,fornitori,tipo_offerta="02",variabile=False):
    offerte=[]; conteggi=collections.Counter()
    if not path: return offerte,conteggi
    for event,el in ET.iterparse(path,events=("end",)):
        if el.tag!=NS+"offerta": continue
        if testo(el,"TIPO_CLIENTE")!="01":
            el.clear(); continue
        inizio=parse_data(testo(el,"DATA_INIZIO")); fine=parse_data(testo(el,"DATA_FINE"))
        if inizio is None or fine is None or fine<OGGI or inizio>OGGI:
            el.clear(); continue
        idx=testo(el,"IDX_PREZZO_ENERGIA")
        if testo(el,"TIPO_OFFERTA")!=tipo_offerta or (idx!=tipo_indice if tipo_indice else idx!=""):
            conteggi["fuori regola prudente (tipo/indice non atteso)"]+=1; el.clear(); continue
        regioni=sorted(set(tutti(el,"REGIONE"))); province=sorted(set(tutti(el,"PROVINCIA"))); comuni=sorted(set(tutti(el,"COMUNE")))
        quota=0.0; ha_quota=False; prezzi=collections.defaultdict(float); problema=False; visti=set(); nomi_componenti=[]
        for c in el.findall(NS+"ComponenteImpresa"):
            nomi_componenti.append((c.findtext(NS+"NOME") or "").strip())
            for iv in c.findall(NS+"IntervalloPrezzi"):
                prezzo=num(iv.findtext(NS+"PREZZO")); unita=(iv.findtext(NS+"UNITA_MISURA") or "").strip()
                fascia=(iv.findtext(NS+"FASCIA_COMPONENTE") or "-").strip()
                chiave=(fascia,prezzo,unita)
                if chiave in visti: problema=True
                visti.add(chiave)
                if prezzo is None or prezzo<0: problema=True
                elif unita=="01": quota+=prezzo; ha_quota=True
                elif unita==unita_consumo:
                    if prezzo>soglia_spread: problema=True
                    prezzi[fascia]+=prezzo
                else: problema=True
        penali=esito_penali(el)
        condizioni=[(c.findtext(NS+"DESCRIZIONE") or "").strip() for c in el.findall(NS+"CondizioniContrattuali")]
        motivi=motivi_particolare(testo(el,"NOME_OFFERTA"),testo(el,"DESCRIZIONE"),condizioni,quota)
        if quota==0 or quota<24 or quota>240:
            motivi.append(f"quota fissa anomala: {euro(quota)} euro/anno, da verificare"); V2_CONTEGGI["quota anomala"]+=1
        if variabile:
            testo_orario=(testo(el,"NOME_OFFERTA")+" "+testo(el,"DESCRIZIONE")+" "+" ".join(nomi_componenti)).lower()
            if re.search(r"\b(orario|oraria|giornaliero|giornaliera|profilo)\b|day[ -]ahead",testo_orario):
                motivi.append("indice orario/giornaliero: non confrontabile con PUN/PSV mensile"); V2_CONTEGGI["indice orario/giornaliero"]+=1
        etich=etichette(testo(el,"NOME_OFFERTA"),testo(el,"DESCRIZIONE"),condizioni)
        if penali not in PULITE: motivi.append(f"penali/recesso non pulito nei testi ({penali.lower()}): verificare le condizioni")
        if problema: motivi.append("prezzi nei dati anomali o duplicati: non confrontabile")
        if not ha_quota: motivi.append("quota fissa assente nei dati strutturati")
        if problema: conteggi["problema prezzi/spread strano"]+=1
        if not ha_quota: conteggi["senza quota fissa"]+=1
        if penali not in PULITE: conteggi[f"penali non pulite: {penali}"]+=1
        offerte.append({"fasce":testo(el,"TIPOLOGIA_FASCE"),"azienda":fornitori.get(norm_piva(testo(el,"PIVA_UTENTE")),"NOME NON TROVATO"),
            "offerta":testo(el,"NOME_OFFERTA"),"quota":quota,"ha_quota":ha_quota,"prezzi":dict(prezzi),
            "problema":problema,"penali":penali,"motivi":motivi,"etichette":etich,"descrizione":testo(el,"DESCRIZIONE"),
            "zone":{"regioni":regioni,"province":province,"comuni":comuni},"durata":testo(el,"DURATA"),"url":testo(el,"URL_OFFERTA") or testo(el,"URL_SITO_VENDITORE"),"fine":testo(el,"DATA_FINE"),"pagamento":"+ ".join(sorted(set(tutti(el,"MODALITA_PAGAMENTO"))))})
        el.clear()
    # doppioni identici azienda+nome+quota+prezzi: tieni uno
    visti=set(); uniche=[]
    for o in offerte:
        chiave=(o["azienda"],o["offerta"],round(o["quota"],4),tuple(sorted((k,round(v,6)) for k,v in o["prezzi"].items())))
        if chiave in visti:
            conteggi["doppione identico scartato"]+=1; continue
        visti.add(chiave); uniche.append(o)
    # stesso nome+fasce+durata ma prezzi/oneri diversi: ambiguo, fuori classifica
    gruppi={}
    for o in uniche: gruppi.setdefault((o["azienda"],o["offerta"],o["fasce"],o["durata"]),[]).append(o)
    for gruppo in gruppi.values():
        versioni={(round(o["quota"],4),tuple(sorted((k,round(v,6)) for k,v in o["prezzi"].items())),o["penali"]) for o in gruppo}
        if len(gruppo)>1 and len(versioni)>1:
            for o in gruppo: o["motivi"].append("stesso nome con versioni diverse nei dati ARERA (prezzo/onere diversi): da chiarire col fornitore")
    return uniche,conteggi


def precipita_piu_fasce(offerte):
    gruppi={}
    for o in offerte:
        if o["fasce"] not in ("01","91","03"): continue
        valori=tuple(sorted(set(round(v,6) for v in o["prezzi"].values())))
        chiave=(o["azienda"],o["offerta"],round(o["quota"],4),valori)
        gruppi.setdefault(chiave,[]).append(o)
    for gruppo in gruppi.values():
        if len({o["fasce"] for o in gruppo})>1:
            for o in gruppo:
                if not any("stessa offerta presente in più fasce" in m for m in o["motivi"]):
                    o["motivi"].append("stessa offerta presente in più fasce: da verificare"); V2_CONTEGGI["stessa offerta in più fasce"]+=1

def analizza(el,unita_consumo,soglia,variabile):
    quota=0.0; ha_quota=False; prezzi={}; problema=False; nomi=[]
    for c in el.findall(NS+"ComponenteImpresa"):
        nomi.append((c.findtext(NS+"NOME") or "").strip())
        for iv in c.findall(NS+"IntervalloPrezzi"):
            prezzo=num(iv.findtext(NS+"PREZZO")); unita=(iv.findtext(NS+"UNITA_MISURA") or "").strip()
            fascia=(iv.findtext(NS+"FASCIA_COMPONENTE") or "-").strip()
            if prezzo is None or prezzo<0: problema=True
            elif unita=="01": quota+=prezzo; ha_quota=True
            elif unita==unita_consumo:
                if prezzo>soglia: problema=True
                prezzi[fascia]=prezzi.get(fascia,0)+prezzo
            else: problema=True
    penali=esito_penali(el)
    condizioni=[(c.findtext(NS+"DESCRIZIONE") or "").strip() for c in el.findall(NS+"CondizioniContrattuali")]
    motivi=motivi_particolare(testo(el,"NOME_OFFERTA"),testo(el,"DESCRIZIONE"),condizioni,quota)
    if quota<24 or quota>240: motivi.append(f"quota fissa anomala: {euro(quota)} euro/anno")
    if variabile:
        t=(testo(el,"NOME_OFFERTA")+" "+testo(el,"DESCRIZIONE")+" "+" ".join(nomi)).lower()
        if re.search(r"\b(orario|oraria|giornaliero|giornaliera|profilo)\b|day[ -]ahead",t):
            motivi.append("indice orario/giornaliero: non confrontabile con PUN/PSV mensile")
    if penali not in PULITE: motivi.append(f"penali/recesso non pulito ({penali.lower()})")
    if problema: motivi.append("prezzi nei dati anomali: non confrontabile")
    if not ha_quota: motivi.append("quota fissa assente nei dati")
    return {"nome":testo(el,"NOME_OFFERTA"),"tipo":testo(el,"TIPO_OFFERTA"),"idx":testo(el,"IDX_PREZZO_ENERGIA"),
            "fasce":testo(el,"TIPOLOGIA_FASCE"),"quota":quota,"prezzi":prezzi,"motivi":motivi,"penali":penali,
            "zone":{"regioni":sorted(set(tutti(el,"REGIONE"))),"province":sorted(set(tutti(el,"PROVINCIA"))),"comuni":sorted(set(tutti(el,"COMUNE")))}}
def carica_codici(pattern):
    d={}
    for path in sorted(glob.glob(str(OFFERTE/pattern))):
        for _,el in ET.iterparse(path,events=("end",)):
            if el.tag!=NS+"offerta": continue
            cod=testo(el,"COD_OFFERTA")
            if cod:
                import copy; d[cod]=ET.fromstring(ET.tostring(el))
            el.clear()
    return d

def raccogli_dual(fornitori):
    luce=carica_codici("PO_Offerte_E_*.xml"); gas=carica_codici("PO_Offerte_G_*.xml")
    fisse=[]; variabili=[]; scartate=[]
    for path in sorted(glob.glob(str(OFFERTE/"PO_Offerte_D_*.xml"))):
        for _,el in ET.iterparse(path,events=("end",)):
            if el.tag!=NS+"offerta": continue
            inizio=parse_data(testo(el,"DATA_INIZIO")); fine=parse_data(testo(el,"DATA_FINE"))
            if testo(el,"TIPO_CLIENTE")=="01" and inizio and fine and inizio<=OGGI<=fine:
                nome=testo(el,"NOME_OFFERTA"); azienda=fornitori.get(norm_piva(testo(el,"PIVA_UTENTE")),"PIVA "+testo(el,"PIVA_UTENTE"))
                condizioni=[(c.findtext(NS+"DESCRIZIONE") or "").strip() for c in el.findall(NS+"CondizioniContrattuali")]
                motivi=motivi_particolare(nome,testo(el,"DESCRIZIONE"),condizioni,100)
                pen=esito_penali(el)
                if pen not in PULITE: motivi.append(f"dual: penali/recesso non pulito ({pen.lower()})")
                e_el=luce.get(testo(el,"OFFERTE_CONGIUNTE_EE")); g_el=gas.get(testo(el,"OFFERTE_CONGIUNTE_GAS"))
                if e_el is None: motivi.append("parte luce non trovata nei dati ARERA")
                if g_el is None: motivi.append("parte gas non trovata nei dati ARERA")
                rec={"azienda":azienda,"offerta":nome,"durata_mesi":testo(el,"DURATA"),"scadenza":testo(el,"DATA_FINE"),
                     "url_fornitore":testo(el,"URL_OFFERTA") or testo(el,"URL_SITO_VENDITORE"),
                     "zone":{"regioni":sorted(set(tutti(el,"REGIONE"))),"province":sorted(set(tutti(el,"PROVINCIA"))),"comuni":sorted(set(tutti(el,"COMUNE")))}}
                if e_el is not None and g_el is not None:
                    tipo_e=testo(e_el,"TIPO_OFFERTA"); tipo_g=testo(g_el,"TIPO_OFFERTA")
                    variabile=(tipo_e=="02" and tipo_g=="02"); fissa=(tipo_e=="01" and tipo_g=="01")
                    if not variabile and not fissa: motivi.append(f"parti miste luce tipo {tipo_e} gas tipo {tipo_g}: non pura")
                    e=analizza(e_el,"03",0.10 if variabile else 0.60,variabile)
                    g=analizza(g_el,"04",0.30 if variabile else 2.50,variabile)
                    if e["fasce"]!="01": motivi.append(f"luce non monoraria pura (fasce {e['fasce']})")
                    if fissa and (e["idx"] or g["idx"]): motivi.append(f"fissa con indice dichiarato luce {e['idx']} gas {g['idx']}")
                    if variabile and e["idx"]!="12": motivi.append(f"indice luce {e['idx']} non e PUN mese precedente (12)")
                    if variabile and g["idx"]!="14": motivi.append(f"indice gas {g['idx']} non e PSV mese precedente (14)")
                    motivi+=["luce: "+m for m in e["motivi"]]+["gas: "+m for m in g["motivi"]]
                    pe=list(e["prezzi"].values()); pg=list(g["prezzi"].values())
                    if len(pe)!=1: motivi.append("prezzi luce non singoli (fasce)")
                    if len(pg)!=1: motivi.append("prezzi gas non singoli")
                    rec.update({"quota_luce":round(e["quota"],4),"quota_gas":round(g["quota"],4),
                                "prezzo_luce":pe[0] if len(pe)==1 else None,"prezzo_gas":pg[0] if len(pg)==1 else None})
                    if len(pe)==1 and len(pg)==1:
                        rec["costo_stimato_default"]=round(e["quota"]+CONSUMO*((PUN+pe[0]) if variabile else pe[0])+g["quota"]+CONSUMO_GAS*((PSV+pg[0]) if variabile else pg[0]),2)
                    rec["motivi_da_verificare"]=sorted(set(motivi))
                    if not rec["motivi_da_verificare"] and rec.get("costo_stimato_default") is not None:
                        (fisse if fissa else variabili).append(rec)
                    else: scartate.append(rec)
                else:
                    rec["motivi_da_verificare"]=sorted(set(motivi)); scartate.append(rec)
            el.clear()
    fisse.sort(key=lambda r:r["costo_stimato_default"]); variabili.sort(key=lambda r:r["costo_stimato_default"])
    return {"fisse_pulite":fisse,"variabili_pulite":variabili,"da_verificare":scartate,
            "totale_fisse":len(fisse),"totale_variabili":len(variabili),"totale_da_verificare":len(scartate)}

def main():
    fornitori={}
    p=BASE/"fornitori.json"
    if p.exists():
        try: fornitori=json.loads(p.read_text(encoding="utf-8"))
        except Exception: pass
    out=["BOLLETTIVA - CLASSIFICHE UFFICIALI V3 - SOLO FISSE E VARIABILI PURE SOLO OFFERTE PULITE",
         f"Cartella: {BASE}",
         "Regole: variabili luce indice 12, gas indice 14; fisse tipo 01 senza indice. Altro escluso/conteggiato.",
         "Nessuna zona preselezionata: ogni offerta porta le sue zone; il sito filtra per il comune scelto. Solo penali pulite. Solo parte venditore, sconti NON sottratti.",
         f"Variabili stimate con {MESE_INDICI}: PUN {PUN} (F1 {PUN_F1} F2 {PUN_F2} F3 {PUN_F3}), PSV {PSV}. Fisse: prezzo da dati ARERA.",
         "Offerte variabili luce indice 12 e gas indice 14 considerate riferite a PUN / PSV del mese precedente, salvo diversa indicazione del fornitore. In assenza di specificazioni certe del fornitore nei dati ARERA, questa è una stima trasparente, non il prezzo futuro: prima di attivare, verifica sempre l'offerta ufficiale sul sito del fornitore.",
         "ATTENZIONE: variabile e una stima col mese precedente, non il prezzo futuro."]
    def stampa(titolo,lista,costo_fn,dettaglio_fn,n=10):
        principali=[o for o in lista if not o.get("motivi")]
        particolari=sorted([o for o in lista if o.get("motivi")],key=costo_fn)
        righe=sorted(principali,key=costo_fn)[:n]
        if righe: V2_PRIMI[titolo]=f"{righe[0]['azienda']} | {righe[0]['offerta']} | {euro(costo_fn(righe[0]))} euro/anno"
        V2_CLASSIFICHE.append({"titolo":titolo,"principali":sorted(principali,key=costo_fn),"da_verificare":particolari,"costo_fn":costo_fn})
        out.append(""); out.append(titolo+f" (per tutti, calcolabili: {len(principali)}; particolari/da verificare: {len(particolari)})")
        for i,o in enumerate(righe,1):
            lab=(" | ETICHETTE: "+", ".join(o["etichette"])) if o.get("etichette") else ""
            out.append(f"{i}. {o['azienda']} | {o['offerta']} | {euro(costo_fn(o))} euro/anno | {dettaglio_fn(o)} | pagamento codici {o['pagamento']} | durata {o['durata']} | fino {o['fine']}{lab}")
        if particolari:
            out.append(f"  -- PARTICOLARI / DA VERIFICARE ({titolo}): non in classifica principale, mostriamo le prime 15 per costo stimato")
            out.append("     Se sei un'azienda e finisci qui per un testo poco chiaro su ARERA, chiariscilo: rientri in classifica.")
            for o in particolari[:15]:
                out.append(f"  * {o['azienda']} | {o['offerta']} | {euro(costo_fn(o))} euro/anno (NON confrontabile) | MOTIVO: {'; '.join(o['motivi'])} | fino {o['fine']} | Verifica sul sito del fornitore: {o.get('url','link non presente nei dati ARERA')}")
    # LUCE
    path_v=ultimo("PO_Offerte_E_MLIBERO_*.xml")
    out.append(""); out.append(f"LUCE VARIABILE file: {path_v.name if path_v else 'MANCANTE'} | consumo {CONSUMO} kWh/anno")
    offerte,conteggi=raccogli(path_v,"12","03",0.15,fornitori,variabile=True)
    precipita_piu_fasce(offerte)
    out.append(f"Offerte indice 12 zona raccolte uniche: {len(offerte)}")
    for k,v in conteggi.most_common(): out.append(f"  scarti/controlli: {k}: {v}")
    def pulite(codice,chiavi):
        return [o for o in offerte if o["fasce"]==codice and set(o["prezzi"])==set(chiavi)]
    mono=pulite("01",["01"])
    stampa("LUCE VARIABILE MONORARIA indice 12",mono,
           lambda o:o["quota"]+CONSUMO*(PUN+o["prezzi"]["01"]),
           lambda o:f"quota {euro(o['quota'])} + {CONSUMO} x (PUN {PUN} + spread {o['prezzi']['01']:.6f})")
    bio=pulite("91",["01","91"])
    # scenario equilibrato F1 33% F2+F3 67%; PUN F2+F3 stimato media F2/F3
    pun_f23=(PUN_F2+PUN_F3)/2
    stampa("LUCE VARIABILE BIORARIA indice 12 - scenario F1 33% / F2+F3 67%",bio,
           lambda o:o["quota"]+CONSUMO*(0.33*(PUN_F1+o["prezzi"]["01"])+0.67*(pun_f23+o["prezzi"]["91"])),
           lambda o:f"quota {euro(o['quota'])} | spread F1 {o['prezzi']['01']:.6f} | spread F2+F3 {o['prezzi']['91']:.6f} | PUN F2+F3 stimato {pun_f23:.6f}")
    tri=pulite("03",["01","02","03"])
    stampa("LUCE VARIABILE TRIORARIA indice 12 - scenario equilibrato F1 33 F2 33 F3 34",tri,
           lambda o:o["quota"]+CONSUMO*(0.33*(PUN_F1+o["prezzi"]["01"])+0.33*(PUN_F2+o["prezzi"]["02"])+0.34*(PUN_F3+o["prezzi"]["03"])),
           lambda o:f"quota {euro(o['quota'])} | spread F1 {o['prezzi']['01']:.6f} F2 {o['prezzi']['02']:.6f} F3 {o['prezzi']['03']:.6f}")
    cod07=[o for o in offerte if o["fasce"]=="07"]
    out.append(""); out.append(f"LUCE indice 12 codice fasce 07 DA VERIFICARE: {len(cod07)} offerte, non classificate")
    for o in cod07[:10]: out.append(f"  - {o['azienda']} | {o['offerta']} | quota {euro(o['quota'])} | spread {o['prezzi']} | penali {o['penali']}")
    # GAS
    path_vg=ultimo("PO_Offerte_G_MLIBERO_*.xml")
    out.append(""); out.append(f"GAS VARIABILE file: {path_vg.name if path_vg else 'MANCANTE'} | consumo {CONSUMO_GAS} Smc/anno")
    offerte_g,conteggi_g=raccogli(path_vg,"14","04",0.50,fornitori,variabile=True)
    out.append(f"Offerte indice 14 zona raccolte uniche: {len(offerte_g)}")
    for k,v in conteggi_g.most_common(): out.append(f"  scarti/controlli: {k}: {v}")
    gas=[o for o in offerte_g if len(o["prezzi"])==1]
    def spread_gas(o): return list(o["prezzi"].values())[0]
    stampa("GAS VARIABILE indice 14",gas,
           lambda o:o["quota"]+CONSUMO_GAS*(PSV+spread_gas(o)),
           lambda o:f"quota {euro(o['quota'])} + {CONSUMO_GAS} x (PSV {PSV} + spread {spread_gas(o):.6f})")
    # LUCE
    path=ultimo("PO_Offerte_E_MLIBERO_*.xml")
    out.append(""); out.append(f"LUCE FISSA file: {path.name if path else 'MANCANTE'} | consumo {CONSUMO} kWh/anno")
    offerte,conteggi=raccogli(path,None,"03",0.60,fornitori,tipo_offerta="01")
    precipita_piu_fasce(offerte)
    out.append(f"Offerte fisse zona raccolte uniche: {len(offerte)}")
    for k,v in conteggi.most_common(): out.append(f"  scarti/controlli: {k}: {v}")
    def pulite(codice,chiavi):
        return [o for o in offerte if o["fasce"]==codice and set(o["prezzi"])==set(chiavi)]
    mono=pulite("01",["01"])
    stampa("LUCE FISSA MONORARIA",mono,
           lambda o:o["quota"]+CONSUMO*o["prezzi"]["01"],
           lambda o:f"quota {euro(o['quota'])} + {CONSUMO} x prezzo fisso {o['prezzi']['01']:.6f} euro/kWh")
    bio=pulite("91",["01","91"])
    # scenario equilibrato F1 33% F2+F3 67%; PUN F2+F3 stimato media F2/F3
    pun_f23=(PUN_F2+PUN_F3)/2
    stampa("LUCE FISSA BIORARIA - scenario F1 33% / F2+F3 67%",bio,
           lambda o:o["quota"]+CONSUMO*(0.33*o["prezzi"]["01"]+0.67*o["prezzi"]["91"]),
           lambda o:f"quota {euro(o['quota'])} | prezzo F1 {o['prezzi']['01']:.6f} | prezzo F2+F3 {o['prezzi']['91']:.6f} euro/kWh")
    tri=pulite("03",["01","02","03"])
    stampa("LUCE FISSA TRIORARIA - scenario equilibrato F1 33 F2 33 F3 34",tri,
           lambda o:o["quota"]+CONSUMO*(0.33*o["prezzi"]["01"]+0.33*o["prezzi"]["02"]+0.34*o["prezzi"]["03"]),
           lambda o:f"quota {euro(o['quota'])} | prezzi F1 {o['prezzi']['01']:.6f} F2 {o['prezzi']['02']:.6f} F3 {o['prezzi']['03']:.6f} euro/kWh")
    cod07=[o for o in offerte if o["fasce"]=="07"]
    out.append(""); out.append(f"LUCE fissa codice fasce 07 DA VERIFICARE: {len(cod07)} offerte, non classificate")
    for o in cod07[:10]: out.append(f"  - {o['azienda']} | {o['offerta']} | quota {euro(o['quota'])} | spread {o['prezzi']} | penali {o['penali']}")
    # GAS
    path_g=ultimo("PO_Offerte_G_MLIBERO_*.xml")
    out.append(""); out.append(f"GAS FISSO file: {path_g.name if path_g else 'MANCANTE'} | consumo {CONSUMO_GAS} Smc/anno")
    offerte_g,conteggi_g=raccogli(path_g,None,"04",2.00,fornitori,tipo_offerta="01")
    out.append(f"Offerte fisse zona raccolte uniche: {len(offerte_g)}")
    for k,v in conteggi_g.most_common(): out.append(f"  scarti/controlli: {k}: {v}")
    gas=[o for o in offerte_g if len(o["prezzi"])==1]
    def spread_gas(o): return list(o["prezzi"].values())[0]
    stampa("GAS FISSO",gas,
           lambda o:o["quota"]+CONSUMO_GAS*spread_gas(o),
           lambda o:f"quota {euro(o['quota'])} + {CONSUMO_GAS} x prezzo fisso {spread_gas(o):.6f} euro/Smc")
    out.append(""); out.append("RIEPILOGO V2")
    out.append(f"- precipitate per quota anomala: {V2_CONTEGGI['quota anomala']}")
    out.append(f"- precipitate per stessa offerta in più fasce: {V2_CONTEGGI['stessa offerta in più fasce']}")
    out.append(f"- precipitate per indice orario/giornaliero: {V2_CONTEGGI['indice orario/giornaliero']}")
    for titolo in ["LUCE VARIABILE MONORARIA indice 12","LUCE VARIABILE TRIORARIA indice 12 - scenario equilibrato F1 33 F2 33 F3 34","GAS VARIABILE indice 14"]:
        out.append(f"- primo in {titolo}: {V2_PRIMI.get(titolo,'nessuno')}")
    out.append("- confronto primi posti v1: luce variabile monoraria ENGIE Italia spa | Energia VedoChiaro; luce variabile trioraria LUPATOTINA GAS E LUCE SRL | LUCE CASA WEB VARIABILE; gas variabile da confrontare nel file v1")
    _date_file=sorted(set(re.findall(r"(\d{8})", " ".join(p.name for p in OFFERTE.glob("PO_Offerte_*.xml")))))
    _data_dati=_date_file[-1] if _date_file else ""
    _data_bella=f"{_data_dati[6:8]}/{_data_dati[4:6]}/{_data_dati[0:4]}" if len(_data_dati)==8 else ""
    dati={"generato":f"dati ARERA {_data_bella}","data_dati":_data_bella,"zona":"filtro per comune scelto sul sito","consumi_default":{"luce_kwh":2700,"gas_smc":1100},
    "indici":{"mese":MESE_INDICI,"fonte":FONTE_INDICI,"PUN":PUN,"PUN_F1":PUN_F1,"PUN_F2":PUN_F2,"PUN_F3":PUN_F3,"PSV":PSV},
    "avviso_variabili":"Offerte variabili luce indice 12 e gas indice 14 considerate riferite a PUN / PSV del mese precedente, salvo diversa indicazione del fornitore. In assenza di specificazioni certe del fornitore nei dati ARERA, questa è una stima trasparente, non il prezzo futuro: prima di attivare, verifica sempre l'offerta ufficiale sul sito del fornitore.",
    "classifiche":[]}
    for c in [x for x in V2_CLASSIFICHE if x["titolo"] in ("LUCE VARIABILE MONORARIA indice 12","GAS VARIABILE indice 14","LUCE FISSA MONORARIA","GAS FISSO")]:
        def scheda(o,c=c):
            return {"azienda":o["azienda"],"offerta":o["offerta"],"quota_annua":round(o["quota"],4),
            "prezzi":o["prezzi"],"costo_stimato_default":round(c["costo_fn"](o),2),
            "pagamento_codici":o["pagamento"],"durata_mesi":o["durata"],"scadenza":o["fine"],
            "zone":o.get("zone",{"regioni":[],"province":[],"comuni":[]}),
            "etichette":o["etichette"],"motivi_da_verificare":o["motivi"],"url_fornitore":o.get("url","")}
        dati["classifiche"].append({"titolo":c["titolo"],
          "offerte_pulite":[scheda(o) for o in c["principali"]],
          "da_verificare":[scheda(o) for o in c["da_verificare"][:80]],
          "totale_calcolabili":len(c["principali"]),"totale_da_verificare":len(c["da_verificare"])})
    dati["dual"]=raccogli_dual(fornitori)
    _totale=sum(c["totale_calcolabili"]+c["totale_da_verificare"] for c in dati["classifiche"])
    print(f"CONTROLLO SICUREZZA: cartella offerte={OFFERTE} file XML={[p.name for p in sorted(OFFERTE.glob('*.xml'))]} totale offerte={_totale}")
    if _totale<100:
        raise SystemExit("FERMO: troppo poche offerte, offerte.json NON sovrascritto")
    (BASE/"offerte.json").write_text(json.dumps(dati,ensure_ascii=False,indent=1),encoding="utf-8")
    testo_out="\n".join(out)
    (BASE/"classifica-ufficiale-v3.txt").write_text(testo_out,encoding="utf-8")
    righe=["BOLLETTIVA - RIEPILOGO GENERAZIONE",f"Data dati ARERA: {_data_bella}",f"Indici: {MESE_INDICI} PUN {PUN} PSV {PSV} fonte {FONTE_INDICI}"]
    for c in dati["classifiche"]: righe.append(f"{c['titolo']}: pulite {c['totale_calcolabili']} da verificare {c['totale_da_verificare']}")
    righe.append(f"DUAL fisse pulite {dati['dual']['totale_fisse']} variabili pulite {dati['dual']['totale_variabili']} da verificare {dati['dual']['totale_da_verificare']}")
    righe.append("Creato offerte.json")
    (BASE/"riepilogo-generazione.txt").write_text("\n".join(righe),encoding="utf-8")
    print("\n".join(righe)); print("FATTO. Carica in chat riepilogo-generazione.txt")
if __name__=="__main__": main()
