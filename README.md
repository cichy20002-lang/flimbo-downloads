# FLIMBO TVP Downloader

Windowsowy program z graficznym interfejsem do tworzenia kolejki linków TVP VOD i równoległego pobierania dostępnych materiałów.

## Gotowy EXE bez instalowania Pythona
Po każdym pushu do gałęzi `main` GitHub Actions buduje plik Windows EXE. W repozytorium otwórz **Actions → Build Windows EXE → najnowsze zakończone uruchomienie → Artifacts** i pobierz `FLIMBO_TVP_Downloader_Windows`. W ZIP-ie znajduje się `FLIMBO_TVP_Downloader.exe`.

## Użycie
1. Uruchom EXE dwuklikiem.
2. Wklej adres jednego odcinka albo strony serialu TVP VOD; wiele adresów wklej po jednym w wierszu.
3. Wybierz folder zapisu, jakość i liczbę jednoczesnych pobrań (1–15).
4. Kliknij **START POBIERANIA**.

## Ważne
Program korzysta z otwartego projektu yt-dlp. Obsługa TVP VOD może się zmieniać, a lista serialu może nie udostępniać wszystkich odcinków przez ekstraktor. Pobieranie powiedzie się tylko dla materiałów, dla których serwis udostępnia obsługiwany, dostępny strumień. Program nie omija DRM, płatnych dostępów, logowania ani blokad regionalnych. Nie gwarantuje pobrania każdego tytułu.

Zalecane jest rozpoczęcie od 3–5 równoległych pobrań. Zbyt duża liczba może przeciążyć łącze lub spowodować ograniczenia po stronie serwisu.
