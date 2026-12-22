# Postęp

**Po przerwie zacznij od tego pliku.** Pełne wymagania: `ZADANIE.md`.

## Czeka na użytkownika

Nazwa wozu. W poleceniu linia `WÓZ:` zawierała sam przykład z szablonu
(„np. MAN TGM 18.290, Szczęśniak, GBA, rok, OSP ...”). Potrzebne: podwozie, firma od
zabudowy, typ, rocznik, jednostka. Użytkownik wybrał: najpierw narzędzia, nazwę poda potem.

## Runda 0 - narzędzia (2026-12-22)

Zrobione:

- PrusaSlicer 2.9.8, ffmpeg i yt-dlp w `tools/` (portable, SHA-256 sprawdzone); Blender 5.3.1
  był już zainstalowany.
- Skrypty: geometria, czopy i gniazda, kontrola siatki i ścianek, przenikanie części, wybór
  ułożenia, STL, 3MF, płyty, slicer, rendery, dopasowanie kamery, nakładka, pomiar ze zdjęcia,
  pobieranie zdjęć, klatki, kupon pasowania.
- `python run.py test` przechodzi na Windows 11: 11 części bryły testowej szczelnych,
  bez przenikania, praktycznie bez podpór (poniżej 0,1 g łącznie), dopasowanie kamery
  odtwarza znaną kamerę (błąd położenia 0,3%).

Nauki z bryły testowej (stosować w prawdziwym modelu):

- Kabina i zabudowa drukują się dachem do stołu: płaski dach, czopy od spodu, gniazda w ramie.
- Belki osi nie wystają poza ramę; do kół sięga sama oś (pręt ze spłaszczeniem).
- Rowki w profilu V 45° (płaskie dno rowka wymuszało podpory od stołu do samego rowka).
- Zaokrąglenia przy ścianie leżącej na stole kończyć skosem 45° (`round_polygon(bed=...)`).
- Listwy żaluzji 1,8 mm od osi obrysu, inaczej żeberko wychodzi za cienkie.
- Koło: czop/oś wchodzi od wewnątrz, koło drukowane licem do góry.

## Następne kroki (po podaniu nazwy)

1. Materiały: zdjęcia z 6 kierunków, filmy i klatki, rysunki dla zabudowców, przetarg,
   prospekt; `REFERENCJE.md` z tabelą wymiarów.
2. `config/wozy/<nazwa>.toml` i `modele/<nazwa>.py`: bryła w proporcjach, potem kabina,
   żaluzje, koła, drabina, belka, lusterka, dach.
3. Nakładki na zdjęcia, poprawki, rundy aż 3 z rzędu nie dadzą widocznej poprawy.
4. Druk: kontrola, slicer, rendery, raport (pewne / zgadnięte / nieznalezione).

## Ograniczenia na teraz

- Nic nie sprawdzone na Linuksie ani Windows Server.
- Nic nie wydrukowane fizycznie; luz czopa 0,2 mm trzeba potwierdzić kuponem.
- Profil slicera jest ogólny (PLA, 220 x 220), nie pod konkretną drukarkę.
