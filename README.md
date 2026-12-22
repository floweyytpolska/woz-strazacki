# Model wozu strażackiego 1:50 do druku FDM

**Stan:** narzędzia i skrypty są gotowe i sprawdzone na bryle testowej. **Konkretny wóz nie
jest jeszcze wybrany**, więc nie ma jego zdjęć, wymiarów ani modelu. `test_bryla` ma umowne
wymiary i nie przedstawia żadnego prawdziwego pojazdu.

## Czego potrzeba

| program | do czego | Windows | CachyOS |
|---|---|---|---|
| Python 3.11+ | `run.py` | instalator z python.org | `sudo pacman -S python` |
| Blender 5.3 | model, rendery, kontrola siatki | `run.py narzedzia --instaluj blender` (zip portable) | to samo (tar.xz z blender.org) albo `sudo pacman -S blender` |
| PrusaSlicer 2.9 | kontrola plików | `run.py narzedzia --instaluj prusaslicer` (zip portable) | `sudo pacman -S prusa-slicer` albo Flathub |
| ffmpeg (opcjonalnie) | klatki z filmów | `run.py narzedzia --instaluj ffmpeg` | `sudo pacman -S ffmpeg` |
| yt-dlp (opcjonalnie) | pobieranie filmów | `run.py narzedzia --instaluj yt-dlp` | `sudo pacman -S yt-dlp` |

Dodatkowe pakiety Pythona nie są potrzebne (obrazy i obliczenia robi numpy wbudowany w Blendera).

## Uruchomienie

Windows (PowerShell):

```powershell
python run.py narzedzia --instaluj
python run.py test
```

Linux:

```bash
python run.py narzedzia
python run.py test
```

`test` buduje bryłę testową i sprawdza cały łańcuch: siatkę, slicer, dopasowanie kamery,
pomiar ze zdjęcia, kupon pasowania i cięcie klatek. Uruchom go po przeniesieniu projektu.

### Windows Server

- Nie potrzeba monitora ani karty graficznej: Blender działa z `-b`, Cycles liczy na CPU
  (na GPU, jeśli jest).
- Bez winget wystarczy instalator Pythona z python.org; resztę pobiera `run.py`.
- Jeśli Blender albo PrusaSlicer nie startuje na czystym serwerze, doinstaluj
  Microsoft Visual C++ Redistributable ze strony Microsoftu.

**Nie sprawdzono na Linuksie ani na Windows Server** - wszystko było uruchamiane tylko
na Windows 11.

## Polecenia

| polecenie | co robi |
|---|---|
| `python run.py wszystko config/wozy/X.toml` | budowa, slicer, rendery |
| `python run.py buduj config/wozy/X.toml` | model, kontrola, STL, 3MF, `model.blend` |
| `python run.py slicer config/wozy/X.toml` | każdy STL w PrusaSlicer, raport `slicer.md` |
| `python run.py rendery config/wozy/X.toml [widok ...]` | przód, tył, boki, skosy, góra |
| `python run.py pobierz referencje/lista.csv` | zdjęcia z listy (`plik,url,strona,kategoria,uwagi`) |
| `python run.py klatki film.mp4 --co 2` | klatki z filmu |
| `python run.py siatka zdjecie.jpg` | siatka z opisami do odczytu pikseli |
| `python run.py mierz pomiar.json` | wymiary z płaskiej ściany wozu na zdjęciu |
| `python run.py nakladka config/wozy/X.toml dopasowanie.json` | render nałożony na zdjęcie |
| `python run.py kupon` | płytka do sprawdzenia luzu czopów |

Wyniki trafiają do `out/<nazwa konfiguracji>/`: `stl/`, `calosc_zlozona.3mf`, `plyta_N.3mf`,
`model.blend`, `rendery/`, `nakladki/`, `kontrola.json`, `slicer.md`.

### Dopasowanie zdjęcia (`nakladka`)

```json
{"zdjecie": "referencje/foto/bok.jpg",
 "punkty": {"kolo_przod_L_srodek": [412, 633], "kolo_tyl_L_srodek": [1207, 628]},
 "dodatkowe": [[[0, -25, 60], [301, 188]]]}
```

`punkty` to nazwy z `out/<nazwa>/punkty.json`, `dodatkowe` to pary [punkt modelu w mm wydruku,
piksel]. Minimum 4 pary, sensownie 6-10, nie wszystkie na jednej ścianie.

### Pomiar ze zdjęcia (`mierz`)

```json
{"odniesienie": [[[410, 700], [0, 0]], [[410, 630], [0, 537]],
                 [[1210, 697], [3900, 0]], [[1208, 628], [3900, 537]]],
 "zmierz": {"przod": [180, 560], "tyl": [1500, 540]},
 "odcinki": [["przod", "tyl"]]}
```

Lewa strona pary to piksel, prawa to milimetry na płaszczyźnie. Mierzone punkty muszą leżeć
na tej samej płaszczyźnie co odniesienie.

## Ustawienia druku

`config/druk.toml` (skala 1:50, dysza 0,4, stół 220 x 220, min. ścianka 1,2 mm, luz czopa
0,2 mm **na stronę**, rowki V 1,0 x 0,5 mm). Profil slicera: `config/slicer/fdm04.ini`.

Przed drukiem całości wydrukuj `out/kupon/kupon.3mf`: gniazda mają luz 0,10 / 0,15 / 0,20 /
0,25 / 0,30 mm (liczba nacięć = numer gniazda). Wybrany luz wpisz w `luz_czopa`.

## API

Skopiuj `.env.example` jako `.env`. Klucze są opcjonalne i **na razie żaden skrypt nie
wywołuje płatnego API** (limit 0 zł). Wydatki, jeśli kiedyś będą, trafią do `KOSZTY.md`.

## Układ plików

| katalog | zawartość |
|---|---|
| `run.py` | punkt startowy |
| `woz/` | zwykły Python: narzędzia, slicer, STL/3MF, pomiary, samotest |
| `bl/` | kod w Blenderze: geometria, czopy, kontrola, orientacja, rendery, kamera |
| `modele/` | modele pojazdów (`build(ctx)`); na razie tylko `test_bryla.py` |
| `config/` | druk, slicer, wymiary pojazdów |
| `testy/` | test dopasowania kamery |

Nowy wóz: skopiuj `config/wozy/test_bryla.toml` i `modele/test_bryla.py`, zmień `model = "..."`
i wymiary.
