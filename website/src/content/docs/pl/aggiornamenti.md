---
title: Aktualizacje i repozytorium
description: Jak SkillFishOS aktualizuje się bezpiecznie, nie dając się popsuć aktualizacji.
group: Używanie
order: 4
---

SkillFishOS opiera się na **Debianie 13** (*stable*), z jego poprawkami bezpieczeństwa, a w części graficznej i dźwiękowej z nowszymi pakietami z *backports*. Obrazy do 26.06.5 włącznie budowano na Debianie sid, czyli gałęzi rozwojowej: strona **Stan** w Control Center mówi, na jakiej podstawie działasz, i proponuje przejście. Na „egzotycznym” sprzęcie w rodzaju BC-250 nieudana aktualizacja (Mesy, firmware'u albo jądra) nadal potrafi popsuć system. SkillFishOS radzi sobie z tym na dwa sposoby.

## 1. Nasze własne części, z osobnego repozytorium

Najbardziej krytyczne elementy budujemy i rozprowadzamy **my sami**, z **własnego, podpisanego repozytorium APT**:

- zoptymalizowane **[jądro](/pl/docs/kernel)** (obraz + nagłówki);
- **regulator V/F** i narzędzia do podkręcania;
- **własne aplikacje** [Control Center](/pl/docs/control-center);
- **motyw steampunk** i **oznaczenia marki**;
- konfiguracja systemu.

Wydawanie części z własnego repozytorium oznacza, że możemy **najpierw sprawdzić ją** na prawdziwym sprzęcie i zaktualizować **tylko wtedy, gdy przynosi korzyść** — a nie za każdym razem, gdy coś zmieni się u źródła.

## 2. Kruche części nie ruszają się same

Niektóre pakiety, które przychodzą z Debiana, są na tym sprzęcie delikatne. Każdy jest chroniony na swój sposób:

- **jądro**: nasze jest wstrzymane (`apt-mark hold`) i zmienia się tylko wtedy, gdy wydamy nowe (zobacz [jądro](/pl/docs/kernel));
- **Mesa / sterowniki Vulkana (RADV)**: nasza mieszka w osobnym folderze, `/opt/skillfish-gfx1013`, więc aktualizacja Mesy z Debiana jej nie zastępuje;
- **KDE Plasma**: aktualizacja, która usunęłaby pulpit, zostaje odrzucona;
- **Discover**: nie ma do niego dostępu (**przypinanie APT**, priorytet -1), bo proponował właśnie taki rodzaj aktualizacji. Jego miejsce zajął Hub.

Cała reszta przychodzi z Debiana jak zwykle.

## Jak aktualizować

Otwórz **SkillFishOS Hub** i naciśnij **Aktualizuj wszystko**: zajmuje się w jednym miejscu **APT, Flatpakiem, Snapem i firmware'em**. Z terminala, jak w każdym Debianie:

```bash
sudo apt update && sudo apt full-upgrade
```

Dzięki zaczepom [Snappera](/pl/docs/storage-snapshot) migawka Btrfs powstaje **przed każdą aktualizacją i po niej**. Jeśli coś pójdzie źle, otwórz Control Center → **Migawki**, wybierz tę sprzed aktualizacji i naciśnij **Wróć do tej**.

> Krótko: **my** dajemy sprawdzone jądro, sterownik, aplikacje i motywy; **Debian** daje resztę świeżego oprogramowania; kruche części są chronione jedna po drugiej; **Btrfs** jest siatką bezpieczeństwa.

## Oficjalne repozytorium

Repozytorium APT SkillFishOS **działa**, jest podpisane GPG i stoi na **GitHub Pages** (zestaw `aetherium`):

```bash
# 1. zaimportuj klucz podpisujący
sudo curl -fsSL https://mtsistemi.github.io/SkillFishOS/skillfishos-archive-keyring.gpg \
  -o /usr/share/keyrings/skillfishos-archive-keyring.gpg
# 2. dodaj repozytorium
echo "deb [signed-by=/usr/share/keyrings/skillfishos-archive-keyring.gpg] \
https://mtsistemi.github.io/SkillFishOS aetherium main" \
  | sudo tee /etc/apt/sources.list.d/skillfishos.list
# 3. zainstaluj/zaktualizuj jądro przez apt
sudo apt update && sudo apt install skillfishos-kernel
```

Świeże wydania SkillFishOS mają je **już skonfigurowane**; w innym razie powyższe polecenia je dodadzą. [Jądro](/pl/docs/kernel) (obraz na 152 MB) publikowane jest jako *zasób wydania* na GitHubie: maleńki pakiet `skillfishos-kernel` pobiera je i instaluje samoczynnie, więc aktualizacja i tak idzie przez `apt`. Repozytorium prowadzone jest przez **[reprepro](https://salsa.debian.org/debian/reprepro)**, a klient sprawdza podpis własnym *pękiem kluczy*.

## Źródła

- [Debian 13 (trixie)](https://www.debian.org/releases/trixie/)
- [Przypinanie APT — podręcznik Debiana](https://wiki.debian.org/AptConfiguration)
- [reprepro](https://salsa.debian.org/debian/reprepro) — zarządzanie repozytorium APT
- [Snapper](http://snapper.io/) — migawki przed i po APT
