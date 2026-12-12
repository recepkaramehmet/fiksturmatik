import json
from urllib.request import Request, urlopen
from pathlib import Path
from datetime import datetime, timezone
from bs4 import BeautifulSoup


def tablo_oku(tablo):
    bekleyen = {}
    for tr in tablo.find_all('tr'):
        satir = {}
        for i, (deger, kalan) in list(bekleyen.items()):
            satir[i] = deger
            if kalan == 1:
                del bekleyen[i]
            else:
                bekleyen[i] = (deger, kalan - 1)
        i = 0
        for hucre in tr.find_all(['td', 'th'], recursive=False):
            while i in satir:
                i += 1
            deger = ' '.join(hucre.stripped_strings)
            satir[i] = deger
            sure = int(hucre.get('rowspan', 1))
            if sure > 1:
                bekleyen[i] = (deger, sure - 1)
            i += 1
        if satir:
            yield [satir.get(j, '') for j in range(max(satir)+1)]


url = 'https://sakarya.voleyboliltemsilciligi.com/MacTakvimi'
with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60) as response:
    takvim = response.read()
soup = BeautifulSoup(Path('sakarya.html').read_bytes(), 'html.parser')
takvim_soup = BeautifulSoup(takvim, 'html.parser')
maclar, puanlar = [], []

for tablo in soup.find_all('table') + takvim_soup.find_all('table'):
    satirlar = list(tablo_oku(tablo))
    if not satirlar:
        continue
    baslik = satirlar[0]
    for satir in satirlar[1:]:
        if len(satir) != len(baslik):
            continue
        if 'Ev Sahibi (A)' in baslik and 'Tarih' in baslik:
            kayit = dict(zip(baslik, satir))
            try:
                datetime.strptime(kayit['Tarih'], '%d.%m.%Y')
            except ValueError:
                continue
            if kayit.get('Ev Sahibi (A)') and kayit.get('Misafir (B)'):
                maclar.append(kayit)
        elif 'Takım Adı' in baslik and 'P' in baslik:
            puanlar.append(dict(zip(baslik, satir)))

if not maclar:
    raise RuntimeError('Mac verisi bulunamadi; eski veri korunuyor.')

def anahtar(m):
    return tuple(' '.join(m.get(k, '').split()).casefold() for k in ('Tarih', 'Saat', 'Ev Sahibi (A)', 'Misafir (B)', 'Ktg', 'Gr'))

birlesik = {}
for m in maclar:
    k = anahtar(m)
    if k not in birlesik or (m.get('A', '').strip() and m.get('B', '').strip()):
        birlesik[k] = m
maclar = sorted(birlesik.values(), key=lambda m: (datetime.strptime(m['Tarih'], '%d.%m.%Y'), m.get('Saat', '')))

veri = {
    'guncelleme': datetime.now(timezone.utc).isoformat(),
    'kaynak': 'Sakarya Voleybol Il Temsilciligi',
    'maclar': maclar,
    'puanlar': puanlar
}

Path('fikstur.json').write_text(
    json.dumps(veri, ensure_ascii=False, indent=2),
    encoding='utf-8'
)

print(f'{len(maclar)} mac, {len(puanlar)} puan satiri aktarildi.')
