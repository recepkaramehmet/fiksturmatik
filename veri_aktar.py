import json
from urllib.request import Request, urlopen
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup
from puan_aktar import update_standings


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


def kaynak_oku(ad):
    url = 'https://sakarya.voleyboliltemsilciligi.com/' + ad
    with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Cache-Control': 'no-cache'}), timeout=40) as response:
        return response.read()


def oku(html):
    maclar, puanlar = [], []
    takma_ad = {'Ev Sahibi': 'Ev Sahibi (A)', 'Misafir': 'Misafir (B)', 'G': 'Gr', 'Ktg.': 'Ktg'}
    for tablo in BeautifulSoup(html, 'html.parser').find_all('table'):
        satirlar = list(tablo_oku(tablo))
        if not satirlar:
            continue
        baslik = satirlar[0]
        for satir in satirlar[1:]:
            if len(satir) != len(baslik):
                continue
            if 'Takım Adı' in baslik and 'P' in baslik:
                puanlar.append(dict(zip(baslik, satir)))
                continue
            # The program has no scores; ignore unclassified secondary tables.
            k = {takma_ad.get(b, b): v for b, v in zip(baslik, satir)}
            if not all(k.get(f) for f in ('Tarih', 'Saat', 'Ev Sahibi (A)', 'Misafir (B)', 'Ktg', 'Gr')):
                continue
            try:
                datetime.strptime(k['Tarih'] + ' ' + k['Saat'], '%d.%m.%Y %H:%M')
            except ValueError:
                continue
            maclar.append(k)
    return maclar, puanlar


def norm(x):
    from unicodedata import normalize, combining
    s = normalize('NFKD', str(x).casefold().replace('ı', 'i'))
    return ' '.join(''.join(c for c in s if not combining(c)).split())


def kimlik(m):
    return tuple(norm(m.get(k, '')) for k in ('Ev Sahibi (A)', 'Misafir (B)', 'Ktg', 'Gr', 'Küme', 'Tür', 'C'))


def tarih(m):
    return datetime.strptime(m['Tarih'], '%d.%m.%Y')


def sonuc(m):
    return all(str(m.get(k, '')).strip().isdigit() for k in ('A', 'B'))


def birlestir(eski, *kaynaklar):
    def anahtar(m):
        return kimlik(m), m['Tarih'], m.get('Saat', '')
    rows = {anahtar(m): m for m in eski}
    for kaynak in kaynaklar:
        batch = {anahtar(m): m for m in kaynak}
        for k, m in batch.items():
            if k in rows and sonuc(rows[k]) and not sonuc(m):
                continue
            # Only reconcile an unambiguous move; preserve distinct games
            # visible together in the same source and historical results.
            aday = [a for a, v in rows.items() if a != k and a not in batch and a[0] == k[0]
                    and not sonuc(v) and abs((tarih(v) - tarih(m)).days) <= 7]
            yeni = [a for a, v in batch.items() if a[0] == k[0] and abs((tarih(v) - tarih(m)).days) <= 7]
            if len(aday) == 1 and len(yeni) == 1:
                prev = rows.pop(aday[0])
                m = {**prev, **m}
            rows[k] = {**rows.get(k, {}), **m}
    return sorted(rows.values(), key=lambda m: (tarih(m), m.get('Saat', '')))


def main():
    ana, _ = oku(Path('sakarya.html').read_bytes())
    if not ana:
        raise RuntimeError('Mac verisi bulunamadi; eski veri korunuyor.')
    takvim, _ = oku(kaynak_oku('MacTakvimi'))
    program, _ = oku(kaynak_oku('MusabakaProgram'))
    if not program:
        raise RuntimeError('Mac Programi bos; eski veri korunuyor.')
    arsiv = Path('fikstur.json')
    eski = json.loads(arsiv.read_text(encoding='utf-8')) if arsiv.exists() else {}
    maclar = birlestir(eski.get('maclar', []), takvim, ana, program)
    simdi = datetime.now(ZoneInfo('Europe/Istanbul'))
    for m in maclar:
        baslangic = datetime.strptime(m['Tarih'] + ' ' + m['Saat'], '%d.%m.%Y %H:%M').replace(tzinfo=ZoneInfo('Europe/Istanbul'))
        if baslangic > simdi:
            for alan in ('A', 'B', 'Set Sonuçları', 'Dk.'):
                m[alan] = ''
    veri = {'guncelleme': datetime.now(timezone.utc).isoformat(),
            'kaynak': 'Sakarya Voleybol Il Temsilciligi',
            'maclar': maclar, **update_standings(eski)}
    arsiv.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'{len(maclar)} mac, {len(veri["puanlar"])} puan satiri aktarildi.')


if __name__ == '__main__':
    main()
