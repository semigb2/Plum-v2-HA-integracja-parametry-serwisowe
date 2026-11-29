# PLUM ecoMAX ID42 — pięć profili paliwa

Wersja **0.5.1-beta.2+id42.5**. Pełna integracja oparta na [denpamusic/homeassistant-plum-ecomax](https://github.com/denpamusic/homeassistant-plum-ecomax), z zachowaniem autorstwa i licencji MIT. Osobny katalog i domena: `plum_ecomax_id42`. Wymaga HA >=2026.11.0, Python >=3.14.2 i PyPlumIO 0.7.11.

## Pięć własnych profili

Profile są początkowo puste. Nazwy i nastawy ustalasz sam — integracja nie dostarcza gotowych receptur dla peletu, owsa ani pestek.

Na urządzeniu **PLUM ecoMAX ID42** pojawią się:

- lista **Profil paliwa** — wybór jednego z pięciu miejsc;
- pola **Nazwa profilu 1** … **Nazwa profilu 5** — własne nazwy, maksymalnie 64 znaki;
- przycisk **Zapisz bieżące nastawy do profilu** — odczytuje aktualne parametry i zapisuje je lokalnie w HA, nadpisując wybrane miejsce; nie zmienia kotła;
- przycisk **Zastosuj profil paliwa** — wysyła zapisane nastawy wybranego profilu do kotła;
- czujnik **Stan profili paliwa** — stan operacji, liczba zapisanych pól, postęp oraz ostatnio zastosowany profil w atrybutach.

Przykład: nazwij miejsce 1 „Pelet A1”, ustaw właściwe parametry kotła istniejącymi kontrolkami, wybierz miejsce 1 i naciśnij „Zapisz bieżące nastawy do profilu”. Analogicznie przygotuj pozostałe miejsca. Później wybierz profil i naciśnij „Zastosuj profil paliwa”. Sam wybór z listy nie zmienia nastaw. Restart HA także nie zastosuje profilu automatycznie.

Zapisywane są tylko dostępne, poprawnie rozpoznane nastawy z listy 60 standardowych parametrów rozszerzenia oraz kaloryczność paliwa. Obejmuje to m.in. nadmuch, moc, czasy podawania i przerw, histerezy, rozpalanie, wygaszanie i nadzór. Nie jest to kopia wszystkich 202 indeksów serwisowych ani automatyczna zmiana fabrycznego trybu paliwa. Nie zapisujemy nieznanych indeksów, kalibracji, poleceń uruchamiania urządzeń ani zabezpieczeń kotła. Nieobecnych parametrów nie zastępujemy domyślnymi wartościami.

Przed zapisaniem lub zastosowaniem profilu integracja czeka na nowy odczyt standardowej tabeli parametrów. Przed pierwszym zapisem nastaw sprawdza cały profil: obecność parametrów, tożsamość egzemplarza, model, firmware, zakresy, jednostki i kroki. Zmienione metadane blokują profil — należy zapisać go ponownie. Wartości już zgodne są pomijane.

**Wczytanie profilu nie jest atomowe.** Nastawy są wysyłane kolejno, pojedynczo i bez automatycznego ponawiania. Po braku potwierdzenia integracja przerywa resztę; część zmian mogła już wejść, w tym ostatnia niepotwierdzona próba. Stan pokaże przerwanie i liczbę potwierdzonych zmian. Nie wykonuje automatycznego cofania. „Ostatnio zastosowany” nie oznacza, że później nikt ręcznie nie zmienił nastaw.

Profile przetrwają restart HA i standardową aktualizację HACS. Są przechowywane w `.storage/plum_ecomax_id42.fuel_profiles.<entry_id>` w konfiguracji HA, oddzielnie dla wpisu i identyfikatora urządzenia. Kopia zapasowa HA powinna obejmować `.storage`.

## Instalacja lub aktualizacja

1. Wykonaj kopię HA. W swoim repozytorium umieść **tylko** katalog `custom_components/plum_ecomax_id42` z paczki, `hacs.json`, `README.md` i `LICENSE`. Usuń stary `custom_components/plum_ecomax` wyłącznie ze swojego repozytorium GitHub, jeżeli tam został.
2. Pobierz aktualizację w HACS albo podmień cały katalog `custom_components/plum_ecomax_id42` ręcznie. Nie kasuj wpisu integracji ani `.storage`.
3. Zamknij Mapper i skrypty TCP. Oryginalny wpis PLUM pozostaw wyłączony; nie uruchamiaj dwóch klientów mostu jednocześnie.
4. Zrestartuj HA i sprawdź wersję **0.5.1-beta.2+id42.5**. Istniejącego wpisu **PLUM ecoMAX ID42** nie trzeba dodawać ponownie.
5. Przy pierwszej instalacji dodaj **PLUM ecoMAX ID42** z adresem mostu `192.168.0.106`, portem `8899`, UART `115200`. Ta osobna domena nie przenosi automatyzacji z oryginalnego PLUM-a.

## Zakres i testy

Nowe kontrolki i zastosowanie profilu wymagają ecoMAX 850P2-O, ID 42, modułu A 3.12.65.P1 oraz parametrów faktycznie odebranych jako znane standardowe obiekty PyPlumIO. Nie jest to pełne mapowanie wszystkich dodatkowych ustawień serwisowych. Inne dotychczasowe funkcje integracji bazowej pozostają.

Funkcję profili sprawdzono testami w pamięci, z prawdziwymi klasami parametrów PyPlumIO i symulowanymi potwierdzeniami. Nie wykonywano zapisów do fizycznego kotła ani instalacji tej wersji na HA użytkownika.

## Powrót

Przywróć kopię poprzedniego katalogu `plum_ecomax_id42` i uruchom ponownie HA; zachowaj plik profili w `.storage`. Aby wrócić do oryginalnej integracji, wyłącz wpis ID42 i dopiero potem włącz oryginalny PLUM.

Opcjonalna karta Lovelace: [dashboard/profile_paliwa.yaml](dashboard/profile_paliwa.yaml). Podmień identyfikatory `zamien_...` na encje z Twojego urządzenia. Wynik testów lokalnych: 51 zaliczonych, w tym 12 testów profili; testy zawartości paczki: 31 zaliczonych.

## Poprawka potwierdzania zapisu id42.5

Przy braku jednoznacznego potwierdzenia nowa wersja wysyła odczyt standardowej tabeli i porównuje rzeczywistą wartość parametru. Nie uznaje samej wartości w pamięci podręcznej za potwierdzenie i nie ponawia automatycznie zapisu. Jeżeli sterownik zwróci inną wartość, błąd podaje wartość odczytaną i oczekiwaną. Przy braku odczytu wraca do ostatniego potwierdzonego odczytu w pamięci; nie jest to komenda cofająca nastawę kotła. Funkcja działa także podczas stosowania profili.

To poprawka weryfikacji, nie potwierdzona naprawa ewentualnej kolizji magistrali. Nie wykonywano fizycznych zapisów ani próby komunikacji z kotłem podczas jej przygotowania.
