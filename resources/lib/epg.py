"""TV.SMS.cz programme guide, adapted from the supplied generator.py."""
import os
import re
import time
import unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError
from resources.lib.channels import CHANNELS, TELKUJ_CHANNELS
from resources.lib import sweet

BASE = 'http://programandroid.365dni.cz/android/'
HEADERS = {'User-Agent': 'SMSTVP/1.7.3 (242;cs_CZ) HW/Redmi Note 7 Android/10 (QKQ1.190910.002)', 'Accept': 'application/xml,text/xml,*/*'}
ALIASES = {'CH_1':['CT1'], 'CH_2':['CT2'], 'CH_4':['CT sport','CT4'], 'CH_24':['CT24'], 'CH_5':['CT :D','CT art','CT :D / CT art'], 'stvr_1':['Jednotka','STV1','STVR1'], 'stvr_2':['Dvojka','STV2','STVR2'], 'stvr_3':['STVR24','RTVS24',':24'], 'stvr_15':['STVR Sport','RTVS Sport',':Sport'], 'joj':['TV JOJ'], 'plus':['JOJ Plus','Plus'], 'wau':['JOJ Krimi','WAU'], 'nova_tn':['TN Live','Nova TN Live'], 'markiza_tn':['Markiza TN Live','TN Live SK'], 'prima_news':['CNN Prima News'], 'markiza_dajto':['Dajto','TV Dajto','Markiza Dajto','Dajto SK','Dajto (SK)']}

ALIASES.update({'ocko': ['Óčko TV', 'TV Óčko'], 'ocko_star': ['Óčko Gold'], 'ocko_expres': ['Óčko Express']})

ALIASES.update({'retro': ['Retro TV', 'Retro Music'], 'lux': ['Lux TV', 'Lux'], 'senzi': ['Senzi TV', 'TV Senzi'], 'dvtv_extra': ['DVTV Extra TV']})

ALIASES.update({'family': ['JOJ Family', 'TV JOJ Family'], 'jojko': ['JOJko', 'TV JOJko'], 'cs_mystery': ['CS Mystery']})

ALIASES.update({'hbo': ['HBO', 'HBO HD'], 'hbo2': ['HBO 2', 'HBO2'], 'hbo3': ['HBO 3', 'HBO3']})

def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii','ignore').decode().lower()
    s = re.sub(r'\b(?:hd|sd|fhd)\b','',s)
    return re.sub(r'[^a-z0-9]','',s)

def fetch(endpoint, params):
    try:
        with urlopen(Request(BASE+endpoint+'?'+urlencode(params, safe=','),headers=HEADERS),timeout=20) as r:
            return ET.fromstring(r.read())
    except HTTPError as exc:
        raise ValueError(f'{endpoint}: HTTP {exc.code}') from exc
    except (URLError, TimeoutError) as exc:
        raise ValueError(f'{endpoint}: chyba pripojenia: {exc}') from exc
    except ET.ParseError as exc:
        raise ValueError(f'{endpoint}: neplatné XML ({exc})') from exc

def mapping(root):
    result = {}
    for key,name in TELKUJ_CHANNELS.items():
        wanted = {norm(x) for x in [name]+ALIASES.get(key,[])}
        hits = [a.get('id') for a in root.iter('a') if a.get('id') and norm(a.findtext('n')) in wanted]
        if key == 'CH_5':
            for id in ('804','805'):
                if any(a.get('id')==id for a in root.iter('a')) and id not in hits: hits.append(id)
        elif key == 'markiza_dajto':
            # HD/SD simulcasts share the same schedule. Prefer Slovak entries.
            rows = [a for a in root.iter('a') if a.get('id') in hits]
            if rows:
                rows.sort(key=lambda a: (norm(a.findtext('p')) != 'slovenske', norm(a.findtext('n')) != 'dajto', 'hd' not in (a.findtext('n') or '').lower()))
                hits = [rows[0].get('id')]
        elif len(set(hits)) != 1:
            continue  # ambiguous variants must not be silently selected
        for id in hits:
            if id not in result: result[id]=key
    return result

def parse_time(value):
    dt = datetime.fromisoformat(value.strip())
    if dt.tzinfo is None:
        # Czech/Slovak broadcast time; EU daylight saving rules.
        year=dt.year
        def last_sunday(month):
            d=datetime(year,month,31,2 if month==3 else 3)
            return d-timedelta(days=(d.weekday()+1)%7)
        offset=2 if last_sunday(3)<=dt<last_sunday(10) else 1
        dt=dt.replace(tzinfo=timezone(timedelta(hours=offset)))
    return dt.astimezone(timezone.utc).strftime('%Y%m%d%H%M%S +0000')

def parse_programmes(root, ids):
    for p in root.iter('p'):
        key=ids.get(p.get('id_tv'))
        title=p.findtext('n')
        if not key or not title: continue
        try: start,stop=parse_time(p.attrib['o']),parse_time(p.attrib['d'])
        except (ValueError,KeyError): continue
        if stop<=start: continue
        e=ET.Element('programme',channel=key,start=start,stop=stop)
        ET.SubElement(e,'title').text=title
        if p.findtext('k'): ET.SubElement(e,'desc').text=p.findtext('k')
        yield e

def path(profile, folder=None): return os.path.join(folder or profile,'telkuj.xml')

def refresh(profile, force=False, folder=None):
    target=path(profile, folder)
    # FAST schedules are short; refresh the shared guide every 30 minutes.
    if not force and os.path.isfile(target) and time.time()-os.path.getmtime(target)<1800:
        try:
            cached_root = ET.parse(target).getroot()
            if cached_root.get('source-info-url') == sweet.BASE and {n.get('id') for n in cached_root.iter('channel')} == set(CHANNELS):
                return target
        except (OSError, ET.ParseError):
            pass
    root=ET.Element('tv',{'generator-info-name':'Telkuj.sk','source-info-name':'TV.SMS.cz + SWEET.TV','source-info-url':sweet.BASE})
    for key,name in CHANNELS.items():
        node=ET.SubElement(root,'channel',id=key)
        ET.SubElement(node,'display-name').text=name
        if sweet.LOGOS.get(key): ET.SubElement(node,'icon',src=sweet.LOGOS[key])
    errors=[]
    old=read(profile, folder)
    seen=set()
    def add(rows):
        for p in rows:
            k=(p.get('channel'),p.get('start'),p.get('stop'),p.findtext('title'))
            if k not in seen and k[0] in CHANNELS:
                root.append(p); seen.add(k)
    try:
        ids=mapping(fetch('v6-tv.php',{'locale':'cs_CZ'}))
        if not ids: raise ValueError('TV.SMS.cz: nenašli sa stanice.')
        today=datetime.now().date()
        for day in range(-1,4):
            add(parse_programmes(fetch('v6-program.php',{'datum':(today+timedelta(days=day)).isoformat(),'id_tv':','.join(ids)}),ids))
    except Exception as exc:
        errors.append('TV.SMS.cz: ' + type(exc).__name__)
        add(p for p in old if p.get('channel') in TELKUJ_CHANNELS)
    try:
        add(sweet.programmes())
    except Exception as exc:
        errors.append(str(exc) if isinstance(exc, ValueError) else 'SWEET.TV: ' + type(exc).__name__)
        add(p for p in old if p.get('channel') in sweet.CHANNELS)
    if not seen: raise ValueError('EPG: zdroje nevrátili program.')
    os.makedirs(os.path.dirname(target),exist_ok=True)
    ET.ElementTree(root).write(target+'.tmp',encoding='utf-8',xml_declaration=True)
    os.replace(target+'.tmp',target)
    if errors: raise ValueError('EPG čiastočne aktualizované: ' + '; '.join(errors))
    return target

def read(profile, folder=None):
    try:
        root = ET.parse(path(profile, folder)).getroot()
        same_region = root.get('source-info-url') == sweet.BASE
        return [p for p in root.iter('programme') if same_region or not p.get('channel','').startswith('sweet_')]
    except (OSError,ET.ParseError): return []

def current(profile, folder=None):
    now=datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S +0000')
    return {p.get('channel'):p for p in read(profile, folder) if p.get('start')<=now<p.get('stop')}

def schedule(profile,key,folder=None):
    now=datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S +0000')
    rows=[]
    for p in sorted(read(profile, folder),key=lambda p:p.get('start')):
        if p.get('channel')!=key or p.get('stop')<=now: continue
        dt=datetime.strptime(p.get('start'),'%Y%m%d%H%M%S %z').astimezone()
        rows.append(dt.strftime('%d.%m. %H:%M')+'  '+p.findtext('title',''))
    return '\n'.join(rows[:60])
