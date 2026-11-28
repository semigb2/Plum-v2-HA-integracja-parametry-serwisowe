# PLUM ecoMAX ID42

Pełna integracja oparta na denpamusic/homeassistant-plum-ecomax, z dodatkowymi kontrolkami nazwanych standardowych parametrów dla ecoMAX 850P2-O, ID 42 i modułu A 3.12.65.P1. Oryginalna licencja MIT i autorstwo zachowane. Nie stanowi pełnego mapowania 202 nieznanych indeksów serwisowych. Kontrolki powstają tylko dla obecnych, poprawnie rozpoznanych parametrów; fizyczne zapisy tej wersji nie były testowane.

Wersja: **0.5.1-beta.2+id42.3**. Osobny katalog i domena: **plum_ecomax_id42**. Wymagany HA >=2026.11.0 i Python >=3.14.2.

## Instalacja

1. W repozytorium GitHub usuń stary katalog custom_components/plum_ecomax i wgraj custom_components/plum_ecomax_id42 wraz z hacs.json, README.md i LICENSE. Repozytorium ma zawierać jedną integrację.
2. W HACS odśwież informacje repozytorium i pobierz nową wersję. Alternatywnie wgraj cały katalog custom_components/plum_ecomax_id42 ręcznie do konfiguracji HA.
3. Wyłącz stary wpis PLUM w Ustawienia → Urządzenia i usługi. Nie uruchamiaj dwóch integracji ani Mappera jednocześnie na tym samym mostku.
4. Zrestartuj HA. Dodaj integrację **PLUM ecoMAX ID42** w Ustawienia → Urządzenia i usługi → Dodaj integrację. Adres mostu: 192.168.0.106, port 8899, baudrate 115200.
5. To osobna integracja: dane konfiguracyjne, entity_id i automatyzacje nie są automatycznie przenoszone. Stare wpisy można zachować wyłączone do czasu weryfikacji nowej instalacji.

Nowe kontrolki ustawień walidują zakres i krok oraz oczekują potwierdzenia bez automatycznych powtórzeń. Nie dodano bezpośrednich poleceń uruchamiania podajnika, wentylatora, palnika ani kalibracji. Dotychczasowe funkcje bazowego projektu pozostają.

## Cofnięcie

Wyłącz PLUM ecoMAX ID 42 i ponownie włącz stary wpis PLUM. Nigdy nie włączaj obu jednocześnie. Nie musisz kasować starej konfiguracji ani rejestru encji.
