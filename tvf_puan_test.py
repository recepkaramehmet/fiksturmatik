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
for table in parsed.find_all('table'):
    rows = [[c.get_text(' ', strip=True) for c in tr.find_all(['th','td'], recursive=False)] for tr in table.find_all('tr')]
    print('Table rows:', len(rows))
    for row in rows[:15]:
        print(row)
print('Diagnostic complete; production data unchanged.')
