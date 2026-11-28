# PLUM ecoMAX 850P2-O — Home Assistant

Wersja lokalna: **0.5.1-beta.2+id42.2**. Rozszerzenie integracji [denpamusic/homeassistant-plum-ecomax](https://github.com/denpamusic/homeassistant-plum-ecomax), na licencji MIT. Oryginalne autorstwo i licencję zachowano.

Dodaje do 60 kontrolek standardowych parametrów już nazwanych przez PyPlumIO, z polskimi i angielskimi nazwami, oraz diagnostykę surowej tabeli serwisowej. Nowe kontrolki powstają tylko dla faktycznie odebranych, poprawnych parametrów modelu ecoMAX 850P2-O, ID 42, modułu A 3.12.65.P1. Nie jest to pełne mapowanie 202 dodatkowych indeksów serwisowych. Nie wykonano fizycznych testów zapisu tej wersji ani instalacji na HA użytkownika. Lokalne testy: 33 zaliczone; testy patcha na czystej bazie: 13 zaliczone.

## Instalacja

Wymagany HA >=2026.11.0 i Python >=3.14.2. Biblioteka PyPlumIO 0.7.11 jest instalowana przez HA z manifestu.

1. Wykonaj kopię HA i dotychczasowego katalogu custom_components/plum_ecomax.
2. HACS: dodaj URL tego repozytorium jako repozytorium niestandardowe, typ Integracja, następnie pobierz integrację. Nie zarządzaj jednocześnie oryginalnym repozytorium i tym forkiem dla tej samej domeny plum_ecomax.
3. Alternatywa ręczna: skopiuj cały custom_components/plum_ecomax do katalogu konfiguracji HA.
4. Nie usuwaj istniejącego wpisu PLUM z Urządzenia i usługi. Zamknij Mapper i inne skrypty TCP, uruchom ponownie HA i sprawdź wersję 0.5.1-beta.2+id42.2.
5. Wyszukaj encje konfiguracji, np. Nadmuch przy 100% mocy. Pojawiają się wyłącznie parametry rzeczywiście udostępniane przez bibliotekę i sterownik. Zakresy, jednostki i kroki są pobierane z obiektów parametrów.

Nowe kontrolki zapisują nastawy po działaniu użytkownika, walidują zakres i krok oraz oczekują potwierdzenia bez automatycznego ponawiania. Nie dodano bezpośredniego uruchamiania podajnika, wentylatora, palnika ani kalibracji. Bazowa integracja zachowuje dotychczasowe funkcje.

## Powrót

Przywróć cały poprzedni katalog integracji z kopii i zrestartuj HA. Wpisu integracji i konfiguracji połączenia nie trzeba usuwać. W HACS świadomie wybierz repozytorium, które ma zarządzać plikami. Aktualizacja z oryginalnego projektu może nadpisać lokalne rozszerzenie.
