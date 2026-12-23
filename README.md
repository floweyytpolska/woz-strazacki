# WozoDruk

Skrypty do robienia modeli wozów strażackich gotowych do druku 3D, w skali 1:50, na zwykłą
drukarkę FDM. Z pliku z wymiarami powstaje model w Blenderze, a program dzieli go na części,
sprawdza w slicerze i zapisuje jako STL i 3MF.

Wszystko działa lokalnie i na darmowych programach.

![Model wozu Renault D16 4x4 OSP Gryfice, wersja kolorowa](gotowe/renault-d16-osp-gryfice/kolorowa/rendery/skos_przod_lewy.jpg)

*Pierwszy gotowy wóz: Renault D16 4x4 z OSP Gryfice, 449[Z]22 (render z Blendera).*

## Stan projektu

| co | stan |
|---|---|
| Windows 11 | ✅ działa |
| Windows Server 2025 | ✅ `run.py test` przechodzi w całości (6/6) |
| Rendery na karcie graficznej | ✅ 7 widoków bryły testowej w 43 s (RTX 5060 Laptop) |
| Linux (CachyOS) | ⏳ jeszcze niesprawdzone |
| Model prawdziwego wozu | ✅ [Renault D16 4x4, OSP Gryfice 449[Z]22](#gotowe-modele) |
| Wydruk na drukarce | ⏳ jeszcze niesprawdzone |

## Gotowe modele

### Renault D16 4x4, OSP Gryfice 449[Z]22

Podwozie Renault D16 High K 4x4, zabudowa Moto-Truck. Złożony model ma 170 x 61 x 110 mm
(z lusterkami i masztem).

| bok | tył |
|---|---|
| ![Lewy bok](gotowe/renault-d16-osp-gryfice/kolorowa/rendery/bok_lewy.jpg) | ![Skos z tyłu](gotowe/renault-d16-osp-gryfice/kolorowa/rendery/skos_tyl_prawy.jpg) |

| wersja | części | filament | czas | pliki |
|---|---|---|---|---|
| kolorowa | 43 | ok. 155 g | ok. 18 h | [kolorowa/](gotowe/renault-d16-osp-gryfice/kolorowa) |
| jednokolorowa | 27 | ok. 145 g | ok. 16,5 h | [jednokolorowa/](gotowe/renault-d16-osp-gryfice/jednokolorowa) |

Masy i czasy to wyliczenia PrusaSlicera dla ogólnego profilu PLA.

- **Zacznij od kuponu:** [`0_kupon/kupon.3mf`](gotowe/renault-d16-osp-gryfice/0_kupon/kupon.3mf) sprawdza, czy pasuje
  luz czopów.
- Drukarka bez zmieniacza filamentów: użyj `kolorowa/plyty_kolorami/`, po jednej płycie
  na kolor.
- W wersji jednokolorowej dodaj ręcznie podpory pod cztery małe wypukłości: dwie przy
  narożnikach dachu zabudowy i dwie z przodu kabiny.
- Składanie krok po kroku: [`CZYTAJ_MNIE.txt`](gotowe/renault-d16-osp-gryfice/CZYTAJ_MNIE.txt).
- Co jest pewne, a co zgadnięte: [`RAPORT.md`](gotowe/renault-d16-osp-gryfice/RAPORT.md).

## Szybki start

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
pomiar ze zdjęcia, kupon pasowania i cięcie klatek. Uruchom go też po każdym przeniesieniu
projektu na inny komputer.

## Czego potrzeba

| program | do czego | Windows | CachyOS |
|---|---|---|---|
| Python 3.11+ | `run.py` | instalator z python.org | `sudo pacman -S python` |
| Blender 5.3 | model, rendery, kontrola siatki | `run.py narzedzia --instaluj blender` (zip portable) | to samo (tar.xz z blender.org) albo `sudo pacman -S blender` |
| PrusaSlicer 2.9 | kontrola plików | `run.py narzedzia --instaluj prusaslicer` (zip portable) | `sudo pacman -S prusa-slicer` albo Flathub |
| ffmpeg (opcjonalnie) | klatki z filmów | `run.py narzedzia --instaluj ffmpeg` | `sudo pacman -S ffmpeg` |
| yt-dlp (opcjonalnie) | pobieranie filmów | `run.py narzedzia --instaluj yt-dlp` | `sudo pacman -S yt-dlp` |

Dodatkowe pakiety Pythona nie są potrzebne, bo obrazy i obliczenia robi numpy wbudowany
w Blendera.

Masz już Blendera w innym miejscu, np. na dysku D:? Wpisz ścieżkę do niego w pliku `.env`.

### Windows Server

- Monitor i karta graficzna nie są wymagane: Blender działa z `-b`, a Cycles liczy na CPU
  (na GPU, jeśli jest). Test na Server 2025 był robiony na komputerze z kartą RTX 5060.
- Bez winget wystarczy instalator Pythona z python.org, resztę pobiera `run.py`.
- Jeśli Blender albo PrusaSlicer nie startuje na czystym serwerze, doinstaluj
  Microsoft Visual C++ Redistributable ze strony Microsoftu.

## Jak dodać nowy wóz

1. Skopiuj `config/wozy/test_bryla.toml` i `modele/test_bryla.py` pod nową nazwą.
2. W pliku `.toml` zmień `model = "..."` i wpisz wymiary.
3. Uruchom całość:

```
python run.py wszystko config/wozy/X.toml
```

Wyniki trafiają do `out/<nazwa konfiguracji>/`: `stl/`, `calosc_zlozona.3mf`, `plyta_N.3mf`,
`model.blend`, `rendery/`, `nakladki/`, `kontrola.json`, `slicer.md`.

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

### Pomiar ze zdjęcia (`mierz`)

```json
{"odniesienie": [[[410, 700], [0, 0]], [[410, 630], [0, 537]],
                 [[1210, 697], [3900, 0]], [[1208, 628], [3900, 537]]],
 "zmierz": {"przod": [180, 560], "tyl": [1500, 540]},
 "odcinki": [["przod", "tyl"]]}
```

Lewa strona pary to piksel, prawa to milimetry na płaszczyźnie. Mierzone punkty muszą leżeć
na tej samej płaszczyźnie co odniesienie.

### Dopasowanie modelu do zdjęcia (`nakladka`)

```json
{"zdjecie": "referencje/foto/bok.jpg",
 "punkty": {"kolo_przod_L_srodek": [412, 633], "kolo_tyl_L_srodek": [1207, 628]},
 "dodatkowe": [[[0, -25, 60], [301, 188]]]}
```

`punkty` to nazwy z `out/<nazwa>/punkty.json`, a `dodatkowe` to pary [punkt modelu w mm
wydruku, piksel]. Potrzebne są minimum 4 pary, a najlepiej 6-10, nie wszystkie na jednej
ścianie.

## Druk

Ustawienia są w `config/druk.toml`, a profil slicera w `config/slicer/fdm04.ini`.

| ustawienie | wartość |
|---|---|
| skala | 1:50 |
| dysza | 0,4 mm |
| stół | 220 x 220 mm |
| minimalna ścianka | 1,2 mm |
| luz czopa | 0,2 mm **na stronę** |
| rowki V | 1,0 x 0,5 mm |

**Zanim wydrukujesz całość**, wydrukuj `out/kupon/kupon.3mf`. Gniazda mają luz 0,10 / 0,15 /
0,20 / 0,25 / 0,30 mm, a liczba nacięć to numer gniazda. Luz, który pasuje najlepiej, wpisz
w `luz_czopa`.

## API i klucze

Skopiuj `.env.example` jako `.env`. Klucze są opcjonalne i **na razie żaden skrypt nie wywołuje
płatnego API** (limit 0 zł). Wydatki, jeśli kiedyś będą, trafią do `KOSZTY.md`.

Pliku `.env` nie wrzucaj na GitHuba.

## Układ plików

| plik lub katalog | zawartość |
|---|---|
| `run.py` | punkt startowy |
| `woz/` | zwykły Python: narzędzia, slicer, STL/3MF, pomiary, samotest |
| `bl/` | kod w Blenderze: geometria, czopy, kontrola, orientacja, rendery, kamera |
| `modele/` | modele pojazdów (`build(ctx)`); `test_bryla.py` to bryła do testów, nie prawdziwy wóz |
| `gotowe/` | modele gotowe do druku: STL, 3MF, Blender i obrazki |
| `config/` | druk, slicer, wymiary pojazdów |
| `testy/` | test dopasowania kamery |
| `ZADANIE.md` | opis zadania dla Claude Code |
| `REFERENCJE.md` | źródła i wymiary |
| `POSTEP.md` | postęp prac |
