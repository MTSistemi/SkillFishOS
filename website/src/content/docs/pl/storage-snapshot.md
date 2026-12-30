---
title: Dyski i migawki Btrfs
description: "Siatka bezpieczeństwa SkillFishOS: samoczynne migawki i cofanie zmian już przy starcie."
group: System
order: 3
---

Jedną z głównych myśli SkillFishOS jest to, żeby dało się **grzebać bez strachu**. Umożliwia to system plików **[Btrfs](https://btrfs.readthedocs.io/)** z samoczynnymi migawkami: każda zmiana w zainstalowanym oprogramowaniu zostaje uchwycona, a gdy coś się popsuje, wracasz z Control Center.

## Osobne podwoluminy

Dysk ma jedną partycję Btrfs, podzieloną na odrębne podwoluminy:

- **`@`** — system operacyjny;
- **`@home`** — dane użytkownika;
- **`@cache`** i **`@log`** — pamięci podręczne i dzienniki, trzymane poza migawkami, żeby cofnięcie nie przywlekło ze sobą wczorajszych dzienników;
- **`@games`** — biblioteka gier, która inaczej rozdęłaby każdą migawkę;
- **`@swap`** — plik wymiany.

Trzymanie ich osobno jest kluczowe: cofnięcie systemu **nie rusza plików osobistych**. Możesz wrócić do systemu „z wczoraj”, zachowując dzisiejsze dokumenty, zapisy gier i ustawienia.

## Samoczynne migawki ze Snapperem

SkillFishOS używa **[Snappera](http://snapper.io/)** z konfiguracją `root` i **zaczepami przed i po APT**: za każdym razem, gdy instalujesz albo aktualizujesz pakiety, migawka powstaje samoczynnie *przed* i *po*, a jeszcze jedna przy każdym uruchomieniu. Jeśli więc aktualizacja narobi kłopotów, migawka „sprzed” już czeka.

Zarządzasz nimi w sekcji **Migawki** [Control Center](/pl/docs/control-center): lista mówi, kiedy i po co powstała każda z nich, **Zrób migawkę teraz** dodaje twoją własną, a **Wróć do tej** przywraca system.

## Ile ich zostaje

Samoczynnych jest celowo niewiele: zostają najnowsze, a najstarsze są
usuwane same, żeby dysk się nie zapełnił. Ponad nimi stoi punkt
*„SkillFishOS — czysta instalacja”*, który nigdy nie wygasa: droga powrotna do
systemu prosto z pudełka.

Godzinowa oś czasu jest **wyłączona**. Na domowej konsoli tylko zjada dysk, a i
tak nikt do tych migawek nie zagląda. Migawki tworzone **ręcznie** nigdy nie są
usuwane samoczynnie: jeśli zrobiłeś ją świadomie, zostaje, dopóki jej nie
skasujesz. Przed zmianą, której nie jesteś pewien, zrób jedną.

## Cofanie zmian z menu startowego

Dzięki **[grub-btrfs](https://github.com/Antynea/grub-btrfs)** migawki pojawiają się wprost w menu **GRUB**, pod pozycją *„SkillFishOS snapshots”*. Uruchom ponownie, wybierz migawkę sprzed kłopotów i już w niej jesteś.

Dwie rzeczy warto wiedzieć, zanim na tym polegniesz:

- **To, co uruchamiasz, jest tylko do odczytu.** To środowisko ratunkowe: rozejrzyj się, sprawdź, czy starszy stan naprawdę był w porządku, skopiuj potrzebne pliki. Kilka usług zgłosi przy starcie błąd — po prostu nie mogą pisać. Tak ma być, to nie usterka.
- **Menu startowe odświeża się po każdej operacji `apt`**, więc migawka zrobiona *przed* aktualizacją jest na liście dokładnie wtedy, gdy jej potrzebujesz.

## Jak uczynić powrót trwałym

Najprościej: Control Center → **Migawki** → **Wróć do tej**,
a potem restart. Z terminala to `skillfish-rollback`. Uruchomienie migawki
samo w sobie niczego nie zmienia, a `snapper rollback` tu nie pomoże: podmienia
domyślny podwolumin, podczas gdy nasz wpis w GRUB-ie przypina `subvol=@` i wygrywa.

```bash
sudo /usr/local/bin/skillfish-rollback --list    # które migawki są dostępne
sudo /usr/local/bin/skillfish-rollback 12        # migawka 12 staje się systemem, od następnego uruchomienia
```

Odsuwa ono bieżący system na bok — nie kasuje go, tylko zmienia w `@-rotto-<data>` — i buduje z wybranej migawki nowy, zapisywalny `@`, przenosząc razem z nim całą historię migawek. Jeśli starszy stan też okaże się nie tym, `sudo /usr/local/bin/skillfish-rollback --undo` przywraca wszystko z powrotem, a `--clean` zwalnia miejsce, gdy już masz pewność.

Działa i z normalnego systemu, i z wnętrza migawki uruchomionej tylko do odczytu.

## Naprawa systemu, który nie startuje

Jeśli nie startuje ani system, ani jego migawki, użyj pendrive'a, z którego
instalowałeś:

1. uruchom płytę z pendrive'a, aż do pulpitu w trybie live;
2. otwórz Control Center → **Migawki**: obok *System do naprawy:* wybierz swój dysk;
3. wybierz migawkę sprzed kłopotów i naciśnij **Wróć do tej**;
4. wyłącz, wyjmij pendrive'a i włącz płytę.

Z terminala to to samo narzędzie:

```bash
sudo /usr/local/bin/skillfish-rollback --disks                    # zainstalowane systemy, które znajdzie
sudo /usr/local/bin/skillfish-rollback --disk /dev/sdX2 --list    # ich migawki
sudo /usr/local/bin/skillfish-rollback --disk /dev/sdX2 12        # przywraca migawkę 12
```

> **Katalog domowy nie jest nigdy ruszany.** `@home` to osobny podwolumin: system cofa się w czasie, twoje pliki zostają takie, jakie są. Dobrze o tym wiedzieć — i pamiętać, zanim policzysz na cofnięcie, że przywróci skasowany dokument. Nie przywróci.

> To ta siatka bezpieczeństwa, dzięki której nawet najmłodsi mogą badać system bez strachu, że popsują go nieodwracalnie.

## Dlaczego Btrfs, a nie Timeshift

SkillFishOS wybrał **Btrfs + Snapper + grub-btrfs** zamiast rozwiązań w rodzaju Timeshifta, bo:

- integracja z APT jest samoczynna (migawka przy każdej operacji na pakietach);
- migawki są rodzime dla systemu plików (natychmiastowe, *copy-on-write*, tanie);
- powrót działa nawet wtedy, gdy system przestał normalnie startować: z migawki albo z pendrive'a w trybie live.

## Źródła

- [dokumentacja Btrfs](https://btrfs.readthedocs.io/)
- [Snapper](http://snapper.io/)
- [grub-btrfs (Antynea)](https://github.com/Antynea/grub-btrfs)
