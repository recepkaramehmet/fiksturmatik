"""TVF public fixture source diagnostic; does not modify production JSON."""
import json
from pathlib import Path
from urllib.request import build_opener, HTTPCookieProcessor, Request
from http.cookiejar import CookieJar
from bs4 import BeautifulSoup

BASE = 'https://tvf.org.tr'
URL = BASE + '/lig/kadinlar-2-ligi?sekme=fikstur'
opener = build_opener(HTTPCookieProcessor(CookieJar()))
opener.addheaders = [('User-Agent', 'Fiksturmatik/1.5 public fixture reader')]
with opener.open(URL, timeout=45) as response:
    soup = BeautifulSoup(response.read(), 'html.parser')
token = soup.find('meta', attrs={'name': 'csrf-token'})
if not token or not token.get('content'):
    raise RuntimeError('CSRF metadata missing')
snapshots = []
for element in soup.find_all(attrs={'wire:snapshot': True}):
    raw = element['wire:snapshot']
    data = json.loads(raw).get('data', {})
    if data.get('slug') == 'kadinlar-2-ligi':
        snapshots.append(raw)
if len(snapshots) != 1:
    raise RuntimeError(f'Expected one league component, found {len(snapshots)}')
payload = {'_token': token['content'], 'components': [{'snapshot': snapshots[0], 'updates': {}, 'calls': [{'path': '', 'method': 'setFilter', 'params': ['GR', '10']}]}]}
request = Request(BASE + '/livewire/update', data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json', 'X-Livewire': 'true', 'Referer': URL, 'Origin': BASE})
with opener.open(request, timeout=45) as response:
    result = json.load(response)
html = result['components'][0]['effects']['html']
parsed = BeautifulSoup(html, 'html.parser')
if 'SERDİVAN' not in parsed.get_text(' ', strip=True).upper():
    raise RuntimeError('Serdivan not found; group not verified')
import re
from datetime import datetime, timezone
matches = []
seen = set()
for table in parsed.find_all('table'):
    for tr in table.find_all('tr'):
        row = [c.get_text(' ', strip=True) for c in tr.find_all(['td','th'], recursive=False)]
        if len(row) < 9 or not re.fullmatch(r'\d{2}\.\d{2}\.\d{4}', row[0]):
            continue
        date, time, _, hall, home, a, b, away, sets = row[:9]
        if not home or not away:
            continue
        key = (date, home, away)
        if key in seen:
            continue
        seen.add(key)
        matches.append({'Tarih':date,'Saat':time,'Salon':hall,'Ev Sahibi (A)':home,'Misafir (B)':away,'A':a,'B':b,'Set Sonuçları':sets,'Ktg':'2L','Gr':'10','kaynak':'TVF'})
if not matches or not any('SERDİVAN' in (m['Ev Sahibi (A)']+' '+m['Misafir (B)']).upper() for m in matches):
    raise RuntimeError('No verified Serdivan fixtures')
"""TVF public fixture source diagnostic; does not modify production JSON."""
import json
from pathlib import Path
from urllib.request import build_opener, HTTPCookieProcessor, Request
from http.cookiejar import CookieJar
from bs4 import BeautifulSoup

BASE = 'https://tvf.org.tr'
URL = BASE + '/lig/kadinlar-2-ligi?sekme=puan-durumu'
opener = build_opener(HTTPCookieProcessor(CookieJar()))
opener.addheaders = [('User-Agent', 'Fiksturmatik/1.5 public fixture reader')]
with opener.open(URL, timeout=45) as response:
    soup = BeautifulSoup(response.read(), 'html.parser')
token = soup.find('meta', attrs={'name': 'csrf-token'})
if not token or not token.get('content'):
    raise RuntimeError('CSRF metadata missing')
snapshots = []
for element in soup.find_all(attrs={'wire:snapshot': True}):
    raw = element['wire:snapshot']
    data = json.loads(raw).get('data', {})
    if data.get('slug') == 'kadinlar-2-ligi':
        snapshots.append(raw)
if len(snapshots) != 1:
    raise RuntimeError(f'Expected one league component, found {len(snapshots)}')
payload = {'_token': token['content'], 'components': [{'snapshot': snapshots[0], 'updates': {}, 'calls': [{'path': '', 'method': 'setFilter', 'params': ['GR', '10']}]}]}
request = Request(BASE + '/livewire/update', data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json', 'X-Livewire': 'true', 'Referer': URL, 'Origin': BASE})
with opener.open(request, timeout=45) as response:
    result = json.load(response)
html = result['components'][0]['effects']['html']
parsed = BeautifulSoup(html, 'html.parser')
if 'SERDİVAN' not in parsed.get_text(' ', strip=True).upper():
    raise RuntimeError('Serdivan not found; group not verified')
headers = ['S','Takım Adı','O','G','M','P','A','V','SAV','ASP','VSP','SPAV','3-0','3-1','3-2','2-3','1-3','0-3']
puanlar = []
for table in parsed.find_all('table'):
    rows = [[c.get_text(' ', strip=True) for c in tr.find_all(['th','td'], recursive=False)] for tr in table.find_all('tr')]
    if not rows or rows[0] != headers:
        continue
    for row in rows[1:]:
        if len(row) == len(headers) and row[0].isdigit():
            puanlar.append(dict(zip(headers,row), Ktg='2L', Gr='10', kaynak='TVF'))
if not puanlar or not any('SERDİVAN' in p['Takım Adı'].upper() for p in puanlar):
    raise RuntimeError('Standings not verified')
if len({p['S'] for p in puanlar}) != len(puanlar):
    raise RuntimeError('Duplicate standings ranks')

Path('tvf_fikstur.json').write_text(json.dumps({'guncelleme':datetime.now(timezone.utc).isoformat(),'maclar':matches,'puanlar':puanlar},ensure_ascii=False,indent=2),encoding='utf-8')
print(f'{len(matches)} unique fixtures extracted')
