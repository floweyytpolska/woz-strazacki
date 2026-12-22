WÓZ: [podwozie, firma od zabudowy, typ, rocznik, jednostka, np. MAN TGM 18.290, Szczęśniak, GBA, rok, OSP ...]

# Zadanie
Zrób model 3D tego wozu strażackiego gotowy do druku. Ode mnie dostajesz
tylko nazwę powyżej. Zdjęcia, wymiary i resztę znajdź sam w internecie.
Działaj samodzielnie. Liczy się wierność oryginałowi.

# Ustawienia
- skala 1:50
- druk FDM, dysza 0,4 mm, stół 220 x 220 mm
- domyślnie darmowe narzędzia działające lokalnie, API opcjonalnie
- maksymalny koszt API: 0 zł (zmienię, jeśli pozwolę wydawać)
- projekt ma działać na Linuxie (CachyOS) i na Windows Server

# Czas
- Masz nieograniczony czas. Nie kończ na pierwszej działającej wersji.
- Długie rendery i zadania API uruchamiaj w tle i czekaj na wynik,
  nie przerywaj ich krótkim limitem czasu.
- Po każdej rundzie zapisz postęp w POSTEP.md i zrób commit w git.
  Po przerwie zacznij od przeczytania tego pliku.
- Skończ dopiero, gdy 3 rundy z rzędu nie dadzą poprawy widocznej
  na wydruku.

# API (opcjonalne)
- Klucze czytaj z pliku .env. Nie wypisuj ich i nie dodawaj do gita.
- Bez kluczy wszystko ma działać lokalnie.
- Z kluczem możesz używać API do wyszukiwania zdjęć i generowania 3D
  ze zdjęć (np. Meshy, Tripo).
- Model z generatora traktuj tylko jako szkic. Sprawdź jego proporcje
  z tabelą wymiarów i popraw w Blenderze.
- Przed płatnym zapytaniem sprawdź aktualny cennik. Nie przekraczaj
  limitu kosztów i zapisuj wydatki w KOSZTY.md.

# Linux i Windows Server
- Najpierw sprawdź, na jakim systemie działasz, i dobierz do niego polecenia.
- Skrypty pisz w Pythonie (ścieżki przez pathlib), nie w bashu.
  Żadnych ścieżek na sztywno, nazwy plików bez polskich znaków i spacji.
- Brakujące programy instaluj z oficjalnych źródeł. Na Windows Server
  może nie być winget, wtedy użyj wersji portable (zip).
- Zakładaj, że serwer nie ma monitora ani karty graficznej: Blender
  w trybie -b, rendery w Cycles (na CPU, na GPU jeśli jest).
- Na Windows do slicera używaj prusa-slicer-console.exe.

# Etap 1: materiały
- Znajdź zdjęcia z przodu, tyłu, obu boków, po skosie i z góry.
  Przeszukaj też filmy i wytnij z nich klatki.
- Wymiarów szukaj w rysunkach dla zabudowców od producenta podwozia,
  na stronie firmy od zabudowy, w dokumentach przetargowych i prospektach.
- Oddzielaj zdjęcia tego konkretnego egzemplarza od podobnych wozów.
- Dach: zdjęć z góry zwykle brakuje. Szukaj ujęć z drabin i podnośników,
  nagrań z drona, filmów z przekazania wozu i wozów z tej samej zabudowy.
- Zapisz REFERENCJE.md: linki do źródeł i tabelę wymiarów z oznaczeniem
  "potwierdzone", "wyliczone ze zdjęć" albo "zgadnięte".

# Etap 2: model
- Modeluj w Blenderze skryptami Python (bpy), z wymiarami jako parametrami.
- Nie opieraj się na fotogrametrii ze zdjęć z sieci. Buduj z wymiarów.
- Najpierw bryła w dobrych proporcjach, potem kabina, żaluzje skrytek,
  koła, drabina, belka sygnałowa, lusterka i wyposażenie dachu.

# Etap 3: kontrola
- Renderuj model z tych samych ujęć co zdjęcia, nakładaj i porównuj.
- Sam oglądaj rendery i poprawiaj kolejne różnice.

# Etap 4: przygotowanie do druku
- Każda część szczelna (manifold), bez przenikających się brył.
- Ścianki i cienkie elementy (poręcze, ramiona lusterek) min. 1,2 mm.
- Linie drzwi i żaluzji na tyle głębokie, żeby było je widać.
- Podziel na części: podwozie, kabina, zabudowa, koła, drabina, drobiazgi.
  Łącz je na czopy z luzem 0,2 mm.
- Ułóż części tak, żeby potrzebowały jak najmniej podpór.
- Sprawdź każdy plik w slicerze z linii poleceń (PrusaSlicer).

# Na koniec oddaj
- STL każdej części i 3MF z całością
- plik .blend, skrypty, .env.example i README (uruchomienie na obu
  systemach i ustawienie API)
- rendery porównane ze zdjęciami
- krótki raport: co jest pewne, co zgadnięte, czego nie udało się
  znaleźć i czego nie dało się sprawdzić na drugim systemie
