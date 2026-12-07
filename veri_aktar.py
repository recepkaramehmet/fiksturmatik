import json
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


soup = BeautifulSoup(Path('sakarya.html').read_bytes(), 'html.parser')
maclar, puanlar = [], []

for tablo in soup.find_all('table'):
    satirlar = list(tablo_oku(tablo))
    if not satirlar:
        continue
    baslik = satirlar[0]
    for satir in satirlar[1:]:
        if len(satir) != len(baslik):
            continue
        if 'Ev Sahibi (A)' in baslik and 'Tarih' in baslik:
            maclar.append(dict(zip(baslik, satir)))
        elif 'Takım Adı' in baslik and 'P' in baslik:
            puanlar.append(dict(zip(baslik, satir)))

if not maclar:
    raise RuntimeError('Mac verisi bulunamadi; eski veri korunuyor.')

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
