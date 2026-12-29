---
title: Szybki start
description: Pierwsze 10 minut ze SkillFishOS — od pierwszego uruchomienia do pierwszej gry.
group: Wprowadzenie
order: 3
---

Zainstalowałeś SkillFishOS (zobacz [Instalacja](/pl/docs/installazione)) i jesteś przy pierwszym uruchomieniu. Ta strona to **krótka lista kontrolna**, żeby ruszyć od razu.

## W jednym zdaniu

> Włączasz → wybierasz programy → włączasz regulator GPU → podłączasz pada → dodajesz swoje gry → grasz. Bez terminala.

## 1. Pierwsze uruchomienie

Przy pierwszym uruchomieniu dostajesz pulpit **KDE Plasma 6** z motywem steampunk, nasze jądro, nasz sterownik graficzny, wszystkie 40 jednostek obliczeniowych i migawki **już włączone**. W prawym górnym rogu **HUD** pokazuje na żywo procesor, grafikę, temperatury, pamięć, wentylator i podłączone urządzenia Bluetooth.

Okno pyta, **które programy chcesz**: Steam, Heroic, przeglądarkę i kilka innych. Te najczęściej używane są już zaznaczone: sprawdź listę i potwierdź. Pobierają się z internetu, więc najpierw połącz się z siecią (następny krok).

## 2. Podłącz się do sieci

Ethernetem zarządza NetworkManager i działa od razu. Do Wi-Fi i Bluetootha użyj ikony sieci na panelu. Połączenie jest potrzebne do Steama, aktualizacji i lokalnej AI.

## 3. Podłącz pada

| Kontroler | Jak |
|---|---|
| **DualShock 4** | Bluetooth: przytrzymaj **Share + PS**, aż zacznie migać, potem sparuj z ikony Bluetooth. Ma **żyroskop**. |
| **Zwykły pad** | Przez **USB** kablem **do danych** (nie tylko do ładowania): widziany jako pad Xbox 360. |

Szczegóły i rozwiązywanie problemów → [Granie](/pl/docs/gaming) i [Rozwiązywanie problemów](/pl/docs/risoluzione-problemi).

## 4. Dodaj swoje gry

- **Steam** i **Epic / GOG** (przez [Heroic](/pl/docs/gaming)) należą do programów z okna pierwszego uruchomienia. Zaloguj się i zainstaluj swoje gry: tytuły z Windowsa działają przez **Protona**.
- **Emulacja** → otwórz Control Center → **Emulatory**, uruchom **EmuDeck**, wybierz emulatory, a potem graj z nakładki **ES-DE**. ROM-y, BIOS-y i klucze dokładasz sam (zobacz uwagę prawną w [Granie](/pl/docs/gaming)).

## 5. Włącz regulator GPU

W nowej instalacji GPU działa z zegarem sterownika, który jest bezpieczny na każdej płycie i wolniejszy, niż mógłby być. Otwórz **[Tuner](/pl/docs/control-center)** w Control Center i włącz **Governor**: używa naszej krzywej z sufitem 2100 MHz. Jeśli masz skromne chłodzenie, wybierz niższy profil:

**Cautious → Balanced → Performance**

Gdy zmieniasz krzywą, Tuner **sprawdza ją na twojej własnej BC-250** przez 25 sekund i automatycznie **cofa zmiany**, jeśli płyta sobie nie radzi (zobacz [GPU i podkręcanie](/pl/docs/gpu-overclock)). Na tej samej stronie **Rdzenie** → **Odblokuj 8 rdzeni** przestawia procesor z 6 na 8 rdzeni.

## 6. (Opcjonalnie) Włącz lokalną AI

Gdy potrzebujesz asystenta AI bez internetu, otwórz Control Center → **AI** i naciśnij **Zainstaluj**: pobierze [Unsloth Studio](/pl/docs/ai-locale). Pamiętaj: AI i wymagających gier **nie** używa się jednocześnie (ta sama grafika i ta sama pamięć). Po wyłączeniu silnika grafika wraca w całości do grania.

## Co warto wiedzieć od razu

- **Nie włączaj z powrotem wstrzymywania**: na BC-250 jest zepsute i płyta się nie obudzi (zobacz [Pulpit](/pl/docs/desktop)).
- Używaj monitora **DisplayPort** albo przejściówki **pasywnej**; **aktywne** przejściówki DP→HDMI psują dźwięk.
- Masz **siatkę bezpieczeństwa**: migawka Btrfs powstaje przed każdą aktualizacją i po niej; jeśli coś pójdzie źle, otwórz Control Center → **Migawki** i naciśnij **Wróć do tej** (zobacz [Dyski i migawki](/pl/docs/storage-snapshot)).

## Co dalej?

- Chcesz zrozumieć, **czego** właściwie używasz? → [Sprzęt BC-250](/pl/docs/hardware-bc250)
- Chcesz prawdziwe **liczby** wydajności? → [Wydajność i testy](/pl/docs/prestazioni)
- Masz krótkie **pytanie**? → [FAQ](/pl/docs/faq)
- Nie znasz jakiegoś **terminu**? → [Słowniczek](/pl/docs/glossario)
