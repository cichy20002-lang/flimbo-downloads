# FLIMBO Universal Downloader

Windowsowy program z graficznym interfejsem do kolejkowania i pobierania materiałów z publicznych serwisów wideo obsługiwanych przez yt-dlp. Interfejs ma ciemny motyw grafitowo-turkusowy.

## Gotowy EXE bez instalowania Pythona
Po pushu do gałęzi `main` GitHub Actions buduje plik Windows EXE. W repozytorium otwórz **Actions → Build Windows EXE → najnowsze zakończone uruchomienie → Artifacts** i pobierz paczkę `FLIMBO_TVP_Downloader_Windows`. W ZIP-ie znajduje się plik EXE.

## Użycie
1. Uruchom EXE dwuklikiem.
2. Wklej jeden lub wiele publicznych adresów http/https — każdy w osobnym wierszu.
3. Kliknij **Dodaj do kolejki**, wybierz folder, jakość i liczbę jednoczesnych pobrań (1–15).
4. Kliknij **START POBIERANIA**.
5. Dla adresu serialu TVP VOD użyj przycisku **Wybierz sezon / odcinki**.

## Obsługiwane serwisy
Program korzysta z yt-dlp i próbuje rozpoznać serwis automatycznie. Faktyczna obsługa zależy od ekstraktora, konkretnego materiału, dostępności publicznego strumienia i aktualnej wersji yt-dlp. Nie każdy adres strony jest adresem materiału możliwego do pobrania. Serwisy z DRM, wymagające płatnego dostępu lub obchodzenia zabezpieczeń nie są obsługiwane przez program. Netflix i podobne usługi należy odtwarzać/pobierać wyłącznie przez ich oficjalne funkcje.

## Prywatność
Aplikacja nie ma własnej telemetrii ani konta użytkownika i nie wysyła listy kolejki do twórcy programu. Serwisy, z których pobierasz, nadal widzą połączenia przychodzące z Twojego adresu IP (lub IP VPN, jeśli sam korzystasz z VPN). Dostawca VPN może mieć własne zasady logowania. Ograniczone logi programu nie zapewniają anonimowości w sieci.

## Ważne
Pobieraj wyłącznie materiały, do których masz dostęp i których pobieranie jest dozwolone przez prawo oraz regulamin serwisu. Program nie omija DRM, płatnych dostępów, logowania ani blokad regionalnych. Zalecane jest rozpoczęcie od 3–5 równoległych pobrań; zbyt duża liczba może powodować ograniczenia po stronie serwisu.
