"""Read the public Sakarya women's youth standings via the site's own filters.

The homepage exposes a changing single group. Never use that unlabelled table.
Each selected regular-season group is read in the official row order.
"""
import re
import time
from datetime import datetime, timezone
from http.cookiejar import CookieJar
from urllib.parse import urlencode, urljoin
from urllib.request import Request, build_opener, HTTPCookieProcessor
from bs4 import BeautifulSoup

URL = 'https://sakarya.voleyboliltemsilciligi.com/PuanDurumu'
CATEGORIES = {'GK': 'GKSL', 'YK': 'YKSL', 'KK': 'KKSL', 'MdK': 'MDKSL', 'MnK': 'MNKSL'}
GENDER = 'icerik_ddlsbe'
CATEGORY = 'icerik_ddlSkategori'
LEAGUE = 'icerik_ddlskume'
GROUP = 'icerik_ddlSyarismaadi'
COLUMNS = ('Takım Adı', 'O', 'G', 'M', 'A', 'V', 'P', 'SAV', 'ASP', 'VSP', 'SPAV')
GROUP_RE = re.compile(r'\b([A-Z])\s+G(?:ru|ur)', re.I)

def options(soup, select_id):
    select = soup.find('select', id=select_id)
    if select is None:
        raise ValueError('Missing public selector: ' + select_id)
    return [(opt.get('value', ''), ' '.join(opt.stripped_strings), opt.has_attr('selected'))
            for opt in select.find_all('option') if not opt.has_attr('disabled')]

def selected(soup, select_id):
    opts = options(soup, select_id)
    return next((val for val, _, is_selected in opts if is_selected), opts[0][0] if opts else '')

def group_label(label):
    found = GROUP_RE.search(label)
    return found.group(1).upper() if found else None

def verify_selection(soup, category, league, competition):
    if (selected(soup, GENDER), selected(soup, CATEGORY), selected(soup, LEAGUE),
            selected(soup, GROUP)) != ('B', category, league, competition):
        raise ValueError('Public standings selection did not match requested group')

def parse_group(soup, category, league, label, competition):
    verify_selection(soup, category, league, competition)
    code = group_label(label)
    if category not in CATEGORIES or CATEGORIES[category] != league or not code:
        raise ValueError('Unsupported or unverified group')
    table = soup.find('table', id='icerik_GvTemplate_2' if category == 'MnK' else 'icerik_GvTemplate_1')
    if table is None:
        raise ValueError('Official standings table missing: ' + label)
    rows = [[' '.join(cell.stripped_strings) for cell in tr.find_all(['th','td'], recursive=False)]
            for tr in table.find_all('tr')]
    if not rows or not set(COLUMNS).issubset(rows[0]):
        raise ValueError('Unexpected standings headers: ' + label)
    header = rows[0]
    result = []
    seen = set()
    for row in rows[1:]:
        if not row or not any(row):
            continue
        if len(row) != len(header):
            raise ValueError('Incomplete standings row: ' + label)
        item = dict(zip(header, row))
        name = item['Takım Adı'].strip()
        if not name or name.casefold() in seen:
            raise ValueError('Empty or duplicate team: ' + label)
        if not all(re.fullmatch(r'\d+', item[x]) for x in ('O','G','M','A','V')):
            raise ValueError('Invalid match/set count: ' + label)
        if int(item['O']) != int(item['G']) + int(item['M']) or not re.fullmatch(r'-?\d+(?:[.,]\d+)?', item['P']):
            raise ValueError('Inconsistent match count or invalid points: ' + label)
        seen.add(name.casefold())
        result.append({**{key:item[key] for key in COLUMNS}, 'S':str(len(result)+1),
                       'Ktg':category, 'Gr':code, 'Küme':league, 'Yarisma':label,
                       'C':'B', 'kaynak':'Sakarya'})
    if not result:
        raise ValueError('Empty standings table: ' + label)
    return result

class PublicStandings:
    def __init__(self):
        self.opener = build_opener(HTTPCookieProcessor(CookieJar()))
        self.opener.addheaders = [('User-Agent','Fiksturmatik public standings reader/1.9.8')]
        self.soup = self.request(URL)

    def request(self, url, data=None):
        headers = {'Referer':URL, 'Cache-Control':'no-cache'}
        if data is not None:
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
            headers['Origin'] = 'https://sakarya.voleyboliltemsilciligi.com'
        with self.opener.open(Request(url, data=data, headers=headers), timeout=20) as response:
            if response.geturl().split('?')[0].rstrip('/') != URL:
                raise ValueError('Unexpected public standings redirect')
            return BeautifulSoup(response.read(), 'html.parser')

    def choose(self, select_id, value):
        form = self.soup.find('form', id='Guestvitfroms')
        select = self.soup.find('select', id=select_id)
        if form is None or select is None or not select.get('name'):
            raise ValueError('Public form not found')
        if value not in {val for val, _, _ in options(self.soup, select_id)}:
            raise ValueError('Requested option is not offered by the public form')
        if selected(self.soup, select_id) == value:
            return
        action = urljoin(URL, form.get('action') or URL)
        if action.split('?')[0].rstrip('/') != URL:
            raise ValueError('Unexpected public form destination')
        # Ordinary WebForms postback with the page's issued hidden values,
        # cookie session and current dropdowns. No account or login data.
        fields = {}
        for hidden in form.find_all('input', type='hidden'):
            if hidden.get('name') and not hidden.has_attr('disabled'):
                fields[hidden['name']] = hidden.get('value', '')
        for dropdown in form.find_all('select'):
            if dropdown.get('name') and not dropdown.has_attr('disabled'):
                opts = options(self.soup, dropdown['id'])
                if opts:
                    fields[dropdown['name']] = selected(self.soup, dropdown['id'])
        fields[select['name']] = value
        fields['__EVENTTARGET'] = select['name']
        fields['__EVENTARGUMENT'] = ''
        fields.pop('__ASYNCPOST', None)
        time.sleep(0.2)
        self.soup = self.request(action, urlencode(fields).encode('utf-8'))
        if selected(self.soup, select_id) != value:
            raise ValueError('Public form did not apply selection: ' + select_id)

    def collect(self):
        season_match = re.search(r'\b(20\d{2})\s*-\s*(20\d{2})\b', self.soup.get_text(' ', strip=True))
        if season_match is None:
            raise ValueError('Season not identified')
        season = '-'.join(season_match.groups())
        self.choose(GENDER, 'B')
        result = []
        seen = set()
        for category, league in CATEGORIES.items():
            self.choose(CATEGORY, category)
            self.choose(LEAGUE, league)
            groups = [(value, label) for value, label, _ in options(self.soup, GROUP)
                      if value not in ('','0','-1') and group_label(label)]
            if not groups:
                raise ValueError('No regular groups for ' + category)
            for competition, label in groups:
                key = (category, group_label(label))
                if key in seen:
                    raise ValueError('Duplicate competition group: ' + label)
                self.choose(GROUP, competition)
                result.extend(parse_group(self.soup, category, league, label, competition))
                seen.add(key)
        return season, result

def is_verified(row):
    return (row.get('kaynak') == 'Sakarya' and row.get('C') == 'B'
            and row.get('Ktg') in CATEGORIES and re.fullmatch(r'[A-Z]', str(row.get('Gr','')))
            and re.fullmatch(r'\d+', str(row.get('S',''))) and all(k in row for k in COLUMNS))

def update_standings(previous, collector=None):
    """Keep the last successful snapshot intact if a source read is incomplete."""
    old = [row for row in previous.get('puanlar', []) if is_verified(row)]
    try:
        season, result = (collector or (lambda: PublicStandings().collect()))()
        if not result or not all(is_verified(row) for row in result):
            raise ValueError('No validated standings')
        groups = {(r['Ktg'],r['Gr']) for r in result}
        if {r['Ktg'] for r in result} != set(CATEGORIES):
            raise ValueError('One or more categories missing')
        old_groups = {(r['Ktg'],r['Gr']) for r in old}
        if previous.get('puan_sezon') == season and not old_groups.issubset(groups):
            raise ValueError('Previously verified group missing; keeping last complete snapshot')
        for group in groups:
            ranks = [int(r['S']) for r in result if (r['Ktg'],r['Gr']) == group]
            if ranks != list(range(1,len(ranks)+1)):
                raise ValueError('Unexpected rank order')
        print(f'{len(groups)} dogrulanmis grup, {len(result)} puan satiri alindi.')
        return {'puanlar':result, 'puan_guncelleme':datetime.now(timezone.utc).isoformat(),
                'puan_sezon':season, 'puan_durum':'guncel', 'puan_kaynak':URL}
    except Exception as err:
        print(f'Puan aktarimi tamamlanamadi ({type(err).__name__}: {err}); onceki dogrulanmis tablo korunuyor.')
        return {'puanlar':old, 'puan_guncelleme':previous.get('puan_guncelleme') if old else None,
                'puan_sezon':previous.get('puan_sezon') if old else None,
                'puan_durum':'onceki' if old else 'yok', 'puan_kaynak':URL}
