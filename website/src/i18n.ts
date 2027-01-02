// SkillFishOS i18n dictionary + helpers.
// Strings keep the original {it, en} shape ported from the legacy landing.
// Values may contain inline HTML → render with `set:html`.

import { pl } from "./i18n.pl";
import { uk } from "./i18n.uk";
import { ru } from "./i18n.ru";
import { es } from "./i18n.es";
import { pt } from "./i18n.pt";
import { de } from "./i18n.de";
import { fr } from "./i18n.fr";

// pl/uk arrived after it/en and live in their own files as flat key→string maps.
// Anything they don't translate falls back to English, so a partial dictionary
// degrades to English instead of showing a raw key.
export type Lang = "it" | "en" | "pl" | "uk" | "ru" | "es" | "pt" | "de" | "fr";
export const defaultLang: Lang = "it";
export const languages: Record<Lang, string> = {
  it: "Italiano",
  en: "English",
  pl: "Polski",
  uk: "Українська",
  ru: "Русский",
  es: "Español",
  pt: "Português (BR)",
  de: "Deutsch",
  fr: "Français",
};

// L'ordine in cui le lingue compaiono nel menu'. Italiano e inglese davanti
// perché sono le due complete; le altre in ordine di quanto pesano nei
// download, che è il motivo per cui esistono.
// ⚠️ Il francese non arriva dai numeri come le altre: la Francia non e' nella
// nostra classifica dei download. E' proprio il motivo per cui c'e' — da un
// paese la cui lingua il sito non parla non arriva nessuno. Sta in ordine
// alfabetico con le altre, dopo italiano e inglese che sono le due complete.
export const langOrder: Lang[] = ["it", "en", "de", "es", "fr", "pl", "pt", "ru", "uk"];

const extra: Partial<Record<Lang, Record<string, string>>> = { pl, uk, ru, es, pt, de, fr };

// Centralized site config (download URL finalized later — see DESIGN notes).
export const SITE = {
  github: "https://github.com/MTSistemi/SkillFishOS",
  domain: "skillfishos.com",
  // 26.06.5 "Aetherium" — due edizioni (la Slim non si pubblica piu' come immagine:
  // non dava vantaggi, il kernel slim resta nel repository). Su SourceForge.
  isoUrl:
    "https://sourceforge.net/projects/skillfishos/files/26.06.5-Aetherium/SkillFishOS-26.06.5-Aetherium-BC250-amd64.iso/download",
  isoUrlGeneric:
    "https://sourceforge.net/projects/skillfishos/files/26.06.5-Aetherium/SkillFishOS-26.06.5-Aetherium-Generic-amd64.iso/download",
  // I .torrent li ospitiamo noi: sono 25 KB, e cosi' il torrent parte anche se
  // SourceForge e' lento. Dentro hanno i due mirror SourceForge come sorgente
  // HTTP (web seed), quindi il file si scarica anche quando non c'e' nessun
  // peer - che con un progetto di questa dimensione e' la norma.
  //
  // ⚠️ Quelli della 26.06.3 erano stati RITIRATI il 16/08/2026 insieme alle
  // immagini: contenevano file privati della macchina di costruzione. Questi
  // sono nuovi, generati dalle 26.06.5 pulite, e li semina il container dei
  // servizi - non la scheda, che deve restare libera.
  torrentBc250:
    "/torrent/SkillFishOS-26.06.5-Aetherium-BC250-amd64.iso.torrent",
  torrentGeneric:
    "/torrent/SkillFishOS-26.06.5-Aetherium-Generic-amd64.iso.torrent",
  magnetBc250:
    "magnet:?xt=urn:btih:0f94f823c41bd1fb0099e052af9bdea7d6e58729&dn=SkillFishOS-26.06.5-Aetherium-BC250-amd64.iso&tr=udp%3A%2F%2Ftracker.opentrackr.org%3A1337%2Fannounce&tr=udp%3A%2F%2Fopen.tracker.cl%3A1337%2Fannounce&tr=udp%3A%2F%2Ftracker.openbittorrent.com%3A6969%2Fannounce&tr=udp%3A%2F%2Fexodus.desync.com%3A6969%2Fannounce&tr=udp%3A%2F%2Ftracker.torrent.eu.org%3A451%2Fannounce&tr=udp%3A%2F%2Fopen.demonii.com%3A1337%2Fannounce&ws=https%3A%2F%2Farchive.org%2Fdownload%2Fskillfishos-26.06.5-aetherium%2FSkillFishOS-26.06.5-Aetherium-BC250-amd64.iso&ws=https%3A%2F%2Fmaster.dl.sourceforge.net%2Fproject%2Fskillfishos%2F26.06.5-Aetherium%2FSkillFishOS-26.06.5-Aetherium-BC250-amd64.iso&ws=https%3A%2F%2Fdownloads.sourceforge.net%2Fproject%2Fskillfishos%2F26.06.5-Aetherium%2FSkillFishOS-26.06.5-Aetherium-BC250-amd64.iso",
  magnetGeneric:
    "magnet:?xt=urn:btih:e33878153f8ad53b4687b0faa75a18cb8f65e83b&dn=SkillFishOS-26.06.5-Aetherium-Generic-amd64.iso&tr=udp%3A%2F%2Ftracker.opentrackr.org%3A1337%2Fannounce&tr=udp%3A%2F%2Fopen.tracker.cl%3A1337%2Fannounce&tr=udp%3A%2F%2Ftracker.openbittorrent.com%3A6969%2Fannounce&tr=udp%3A%2F%2Fexodus.desync.com%3A6969%2Fannounce&tr=udp%3A%2F%2Ftracker.torrent.eu.org%3A451%2Fannounce&tr=udp%3A%2F%2Fopen.demonii.com%3A1337%2Fannounce&ws=https%3A%2F%2Farchive.org%2Fdownload%2Fskillfishos-26.06.5-aetherium%2FSkillFishOS-26.06.5-Aetherium-Generic-amd64.iso&ws=https%3A%2F%2Fmaster.dl.sourceforge.net%2Fproject%2Fskillfishos%2F26.06.5-Aetherium%2FSkillFishOS-26.06.5-Aetherium-Generic-amd64.iso&ws=https%3A%2F%2Fdownloads.sourceforge.net%2Fproject%2Fskillfishos%2F26.06.5-Aetherium%2FSkillFishOS-26.06.5-Aetherium-Generic-amd64.iso",
  isoFilesUrl:
    "https://sourceforge.net/projects/skillfishos/files/26.06.5-Aetherium/",
  isoSizeGb: "2.9",
  repoUrl: "https://mtsistemi.github.io/SkillFishOS",
  // Donations — PayPal personal QR for Mattia Tadini (scan-to-pay). The "managed QR"
  // URL only works when scanned by a phone camera, so the QR image is the primary path.
  // donateUrl stays empty until a clickable PayPal.Me handle / email is provided.
  donateName: "Mattia Tadini",
  donateQr: "/img/donate-qr.png",
  // PayPal.Me — clickable, works in any browser; append /<n>EUR for a preset amount.
  donateUrl: "https://www.paypal.com/paypalme/MattiaTadini81",
  donateAmounts: ["1", "2", "5", "10"],
  // Free ways to help: star, review, suggest features.
  ghStar: "https://github.com/MTSistemi/SkillFishOS",
  reviews: "https://sourceforge.net/projects/skillfishos/reviews/new",
  discussions: "https://github.com/MTSistemi/SkillFishOS/discussions",
};

type Entry = Record<Lang, string>;

export const strings: Record<string, Entry> = {
  title: {
    it: "SkillFishOS — Gaming Linux per l'AMD BC-250",
    en: "SkillFishOS — Gaming Linux for the AMD BC-250",
  },
  "meta.desc": {
    it: "SkillFishOS: il sistema operativo gaming steampunk per la scheda AMD BC-250. Tutto pronto e ottimizzato, senza smanettare. Emulazione, Steam, AI locale. Basato su Debian + KDE Plasma.",
    en: "SkillFishOS: the steampunk gaming operating system for the AMD BC-250 board. Pre-tuned and ready, no tinkering. Emulation, Steam, on-device AI. Built on Debian + KDE Plasma.",
  },

  "nav.feat": { it: "Funzioni", en: "Features" },
  "nav.shots": { it: "Screenshot", en: "Screenshots" },
  "nav.hw": { it: "Hardware", en: "Hardware" },
  "nav.download": { it: "Download", en: "Download" },
  "nav.docs": { it: "Documentazione", en: "Docs" },
  "nav.gallery": { it: "Galleria", en: "Gallery" },
  "nav.contact": { it: "Contatti", en: "Contact" },
  "nav.donate": { it: "Sostienici", en: "Support us" },

  "hero.soon": {
    it: "Release 26.06 «Aetherium»",
    en: "Release 26.06 “Aetherium”",
  },
  "hero.tag": {
    it: "Il sistema operativo gaming forgiato per l'<b>AMD BC-250</b>.",
    en: "The gaming operating system forged for the <b>AMD BC-250</b>.",
  },
  "hero.sub": {
    it: "Linux steampunk, pronto al gioco dal primo avvio. Tutto già ottimizzato, senza smanettare. Emulazione, Steam e AI locale. Basato su Debian e KDE&nbsp;Plasma.",
    en: "Steampunk Linux, ready to play from the first boot. Everything pre-tuned, no tinkering needed. Emulation, Steam and on-device AI. Built on Debian and KDE&nbsp;Plasma.",
  },
  "hero.btn1": { it: "Guarda il sistema", en: "See it in action" },
  "hero.btn2": { it: "Cosa offre", en: "What's inside" },
  "hero.pill": {
    it: "APU AMD · Zen&nbsp;2 + RDNA&nbsp;2 · 16&nbsp;GB GDDR6",
    en: "AMD APU · Zen&nbsp;2 + RDNA&nbsp;2 · 16&nbsp;GB GDDR6",
  },

  "intro.eye": { it: "Che cos'è", en: "What it is" },
  "intro.h2": {
    it: "Una console-PC,<br>pronta all'uso.",
    en: "A console-PC,<br>ready to use.",
  },
  "intro.p1": {
    it: "SkillFishOS trasforma la scheda <strong>AMD BC-250</strong> — un'APU semi-custom della famiglia <strong>AMD Zen&nbsp;2 + RDNA&nbsp;2</strong> (CPU «Oberon», grafica «Cyan&nbsp;Skillfish», 16&nbsp;GB GDDR6) — in un sistema completo per giocare e usare il PC.",
    en: "SkillFishOS turns the <strong>AMD BC-250</strong> board — a semi-custom APU from the <strong>AMD Zen&nbsp;2 + RDNA&nbsp;2 family</strong> (CPU “Oberon”, “Cyan&nbsp;Skillfish” graphics, 16&nbsp;GB GDDR6) — into a complete system to play and get things done.",
  },
  "intro.p2": {
    it: "Governor, patch del kernel, overclock e profili termici sono <strong>già pronti e ottimizzati</strong>: un sistema che gira al massimo <strong>senza dover smanettare</strong>. Estetica <strong>steampunk</strong> coerente dal boot al desktop, pensata anche per far <strong>imparare Linux ai più piccoli</strong> mentre giocano.",
    en: "Governors, kernel patches, overclock and thermal profiles come <strong>pre-tuned and ready</strong>: a system that runs at its best <strong>with no tinkering</strong>. A consistent <strong>steampunk</strong> look from boot to desktop, also designed to help <strong>kids learn Linux</strong> while they play.",
  },

  "feat.eye": { it: "Funzioni", en: "Features" },
  "feat.h2": {
    it: "Tutto pronto, fuori dalla scatola.",
    en: "Everything ready, out of the box.",
  },
  "feat.sub": {
    it: "Niente da configurare a mano: il sistema è già ottimizzato per la BC-250.",
    en: "Nothing to set up by hand: the system is already tuned for the BC-250.",
  },
  "f1.t": { it: "Gaming pronto", en: "Ready to game" },
  "f1.d": {
    it: "Steam, EmuDeck, ES-DE, Heroic e Proton pronti all'uso. Con EmuDeck installi e configuri gli emulatori in pochi clic — i tuoi giochi e le tue ROM li aggiungi tu.",
    en: "Steam, EmuDeck, ES-DE, Heroic and Proton ready to go. EmuDeck installs and configures the emulators in a few clicks — you bring your own games and ROMs.",
  },
  "f2.t": { it: "Kernel su misura", en: "Tailored kernel" },
  "f2.d": {
    it: "Kernel tkg ottimizzato per la BC-250: <b>40 Compute Unit</b> sbloccate, overclock CPU/GPU e governor SMU dedicato per spremere ogni TFLOP.",
    en: "A tkg kernel tuned for the BC-250: <b>40 Compute Units</b> unlocked, CPU/GPU overclock and a dedicated SMU governor to squeeze every TFLOP.",
  },
  "f3.t": { it: "Pronto, senza smanettare", en: "Ready, no tinkering" },
  "f3.d": {
    it: "Governor, patch, overclock e thermal-guard <b>già configurati e testati</b>. Accendi e funziona al massimo: niente terminale, niente tuning manuale.",
    en: "Governors, patches, overclock and a thermal-guard <b>already configured and tested</b>. Power on and it runs at full speed: no terminal, no manual tuning.",
  },
  "f4.t": { it: "Tema Steampunk", en: "Steampunk theme" },
  "f4.d": {
    it: "Desktop KDE&nbsp;Plasma scuro a tema steampunk: icone, cursori, wallpaper e HUD di sistema in stile meccanico-vittoriano.",
    en: "A dark, steampunk-themed KDE&nbsp;Plasma desktop: icons, cursors, wallpaper and a system HUD in a mechanical-Victorian style.",
  },
  "f5.t": { it: "Snapshot Btrfs", en: "Btrfs snapshots" },
  "f5.d": {
    it: "Smanetta senza paura: ogni modifica è protetta da snapshot automatici. Qualcosa va storto? <b>Rollback in un clic</b> dal menu di avvio.",
    en: "Tinker fearlessly: every change is protected by automatic snapshots. Something broke? <b>One-click rollback</b> from the boot menu.",
  },
  "f6.t": { it: "AI in locale", en: "On-device AI" },
  "f6.d": {
    it: "<b>Unsloth Studio</b> accelerato in <b>Vulkan</b> sulla GPU integrata: <b>5,1×</b> più veloce della CPU, misurato. Modelli di chat e coding che girano in casa, senza cloud.",
    en: "<b>Unsloth Studio</b> accelerated in <b>Vulkan</b> on the integrated GPU: <b>5.1×</b> faster than CPU, measured. Chat and coding models running at home, no cloud.",
  },
  "f7.t": { it: "Controllo remoto", en: "Remote control" },
  "f7.d": {
    it: "<b>Remote Manager</b>: dashboard web per controllare la board dal browser o dal telefono — telemetria, KVM, terminale, Tuner, app store e AI. Login di sistema su HTTPS, e da ovunque con ZeroTier.",
    en: "<b>Remote Manager</b>: a web dashboard to control the board from your browser or phone — telemetry, KVM, terminal, Tuner, app store and AI. System login over HTTPS, and from anywhere with ZeroTier.",
  },

  "show.eye": { it: "Screenshot", en: "Screenshots" },
  "show.h2": {
    it: "Bello da vedere, comodo da usare.",
    en: "Great to look at, easy to use.",
  },
  "s1.t": { it: "Il desktop steampunk", en: "The steampunk desktop" },
  "s1.d": {
    it: "KDE Plasma in stile steampunk: wallpaper a tema, accenti dorati e un HUD live con CPU, GPU, temperature, ventola e batteria dei controller Bluetooth, sempre sott'occhio.",
    en: "Steampunk-styled KDE Plasma: themed wallpaper, golden accents and a live HUD with CPU, GPU, temperatures, fan and Bluetooth controller battery, always in view.",
  },
  "s2.t": {
    it: "Emulazione facile con EmuDeck",
    en: "Easy emulation with EmuDeck",
  },
  "s2.d": {
    it: "Con EmuDeck installi e configuri gli emulatori (RetroArch, Dolphin, PCSX2, PPSSPP, RPCS3 e altri) e il frontend ES-DE in pochi clic. Il sistema offre gli strumenti: i giochi e le ROM li metti tu.",
    en: "EmuDeck installs and configures the emulators (RetroArch, Dolphin, PCSX2, PPSSPP, RPCS3 and more) and the ES-DE frontend in a few clicks. The system provides the tools: you supply the games and ROMs.",
  },
  "s4.t": { it: "L'AI in casa, dentro il Control Center", en: "AI at home, inside the Control Center" },
  "s4.d": { it: "La sezione AI accende il motore locale sulla GPU Vulkan, scarica i modelli e misura i token al secondo. Quando si gioca si spegne, e la memoria torna al gioco.", en: "The AI section starts the local engine on the Vulkan GPU, downloads the models and measures the tokens per second. Turn it off to play, and the memory goes back to the game." },
  "s5.t": { it: "Tuning a portata di clic", en: "Tuning a click away" },
  "s5.d": { it: "Il Tuner disegna la curva tensione/frequenza del governor, con il tetto e tre preset. Applica è una prova a tempo: se non confermi, al riavvio torna la curva di prima.", en: "The Tuner draws the voltage/frequency curve of the governor, with the ceiling and three presets. Apply is a timed trial: without your confirmation the previous curve is what boots." },

  "hw.eye": { it: "Hardware", en: "Hardware" },
  "hw.h2": { it: "Nato per l'AMD BC-250.", en: "Born for the AMD BC-250." },
  "hw.sub": {
    it: "Tutta la potenza della famiglia AMD Zen 2 + RDNA 2, liberata su Linux.",
    en: "All the power of the AMD Zen 2 + RDNA 2 family, unleashed on Linux.",
  },
  "hw.c1": {
    it: 'CPU "Oberon" · fino a 4.0 GHz',
    en: 'CPU "Oberon" · up to 4.0 GHz',
  },
  "hw.c2": {
    it: 'GPU "Cyan Skillfish" · 40 CU',
    en: 'GPU "Cyan Skillfish" · 40 CU',
  },
  "hw.c3": {
    it: "FP32 · accelerazione Vulkan",
    en: "FP32 · Vulkan acceleration",
  },
  "hw.c4": { it: "GDDR6 condivisa", en: "shared GDDR6" },

  "cta.h2": {
    it: 'Accendi. <span class="gold-text">Gioca.</span> Impara.',
    en: 'Power on. <span class="gold-text">Play.</span> Learn.',
  },
  "cta.p": {
    it: "Un sistema operativo open-source che rende una scheda essenziale una vera console-PC. Disponibile in due edizioni: AMD BC-250 e Generic (qualsiasi PC/VM x86-64).",
    en: "An open-source operating system that turns a bare board into a real console-PC. Available in two editions: AMD BC-250 and Generic (any x86-64 PC/VM).",
  },
  "cta.btn": { it: "Scarica SkillFishOS", en: "Download SkillFishOS" },

  "foot.based": {
    it: "Open-source · Basato su Debian · KDE Plasma · © 2026 SkillFishOS",
    en: "Open-source · Based on Debian · KDE Plasma · © 2026 SkillFishOS",
  },

  // --- Download page ---
  "dl.title": { it: "Download — SkillFishOS", en: "Download — SkillFishOS" },
  "dl.eye": { it: "Download", en: "Download" },
  "dl.h2": {
    it: 'Scarica SkillFish<span class="gold-text">OS</span>',
    en: 'Download SkillFish<span class="gold-text">OS</span>',
  },
  "dl.sub": {
    it: "Le ISO installabili, brandizzate e pronte all'uso — per l'AMD BC-250 e per qualsiasi PC x86-64.",
    en: "The installable, branded, ready-to-use ISOs — for the AMD BC-250 and for any x86-64 PC.",
  },
  // Novità e roadmap: i contenuti stanno in news.ts, qui solo la cornice.
  "news.title": { it: "Novità", en: "News" },
  "news.eye": { it: "Aggiornato di continuo", en: "Kept up to date" },
  "news.h1": {
    it: "Cosa è cambiato,<br>e quando",
    en: "What changed,<br>and when",
  },
  "news.sub": {
    it: "Un progetto piccolo si giudica anche da quanto spesso dà notizie. Qui trovi le novità in ordine di data e la strada che stiamo facendo, con lo stato di ogni cosa — comprese quelle non ancora pronte.",
    en: "A small project is judged partly on how often it says something. Here are the news in date order and the road ahead, with the state of each item — including the ones that are not ready.",
  },
  "news.h.news": { it: "Novità", en: "News" },
  "news.h.road": { it: "Roadmap", en: "Roadmap" },
  "news.road.sub": {
    it: "Quello che stiamo facendo adesso, quello che verrà e quello che è già arrivato. Nessuna data promessa se non ce l'abbiamo davvero.",
    en: "What we are working on, what comes next and what has already landed. No dates promised unless we actually have them.",
  },
  "news.foot": {
    it: 'Hai un\'idea o ti manca qualcosa? Le richieste sono benvenute: scrivici dalla pagina <a href="/contact">contatti</a> o apri una discussione su GitHub. Costruire quello che serve a qualcuno vale più che indovinare bene.',
    en: 'Got an idea, or is something missing? Requests are welcome: write from the <a href="/en/contact">contact</a> page or open a discussion on GitHub. Building what someone actually needs beats guessing well.',
  },
  "nav.news": { it: "Novità", en: "News" },
  "nav.road": { it: "Roadmap", en: "Roadmap", pl: "Roadmapa", uk: "Плани" },

  // La roadmap sta in una pagina sua: era in fondo alle novità, dove la
  // trovava solo chi scorreva tutto, e nel frattempo è diventata la cosa che
  // ci chiedono più spesso — "il progetto è vivo? cosa arriva dopo?".
  "road.title": {
    it: "Roadmap", en: "Roadmap", pl: "Roadmapa", uk: "Плани розвитку",
  },
  "road.eye": {
    it: "Dove stiamo andando", en: "Where we are going",
    pl: "Dokąd zmierzamy", uk: "Куди ми йдемо",
  },
  "road.h1": {
    it: "Quello che arriva,<br>e quello che è già qui",
    en: "What is coming,<br>and what is already here",
    pl: "Co nadchodzi,<br>i co już jest",
    uk: "Що буде далі,<br>і що вже є",
  },
  "road.sub": {
    it: "Nessuna data promessa se non ce l'abbiamo davvero. Le voci già fatte restano in fondo, perché rispondono alla domanda che ci fanno più spesso: se il progetto è vivo.",
    en: "No dates promised unless we actually have them. Finished items stay at the bottom, because they answer the question we get asked most: whether the project is alive.",
    pl: "Żadnych obiecanych dat, których naprawdę nie mamy. Rzeczy zrobione zostają na dole, bo odpowiadają na pytanie zadawane nam najczęściej: czy projekt żyje.",
    uk: "Жодних обіцяних дат, яких у нас насправді немає. Зроблене лишається внизу, бо відповідає на питання, яке ставлять найчастіше: чи живий проєкт.",
  },
  "road.dinews": {
    it: 'Cerchi invece cosa è cambiato? Sta nelle <a href="/news">novità</a>.',
    en: 'Looking for what changed instead? That is in the <a href="/en/news">news</a>.',
    pl: 'Szukasz raczej tego, co się zmieniło? To jest w <a href="/pl/news">nowościach</a>.',
    uk: 'Шукаєте радше те, що змінилося? Це в <a href="/uk/news">новинах</a>.',
  },
  "news.diroad": {
    it: 'Vuoi sapere cosa arriva dopo? C\'è la <a href="/roadmap">roadmap</a>.',
    en: 'Want to know what comes next? There is the <a href="/en/roadmap">roadmap</a>.',
    pl: 'Chcesz wiedzieć, co dalej? Jest <a href="/pl/roadmap">roadmapa</a>.',
    uk: 'Хочете знати, що далі? Є <a href="/uk/roadmap">плани розвитку</a>.',
  },
  "sf.award": {
    it: "Premio SourceForge Favorite, settembre 2026",
    en: "SourceForge Favorite award, September 2026",
  },
  "dl.badge": { it: "26.06.5 «Aetherium»", en: "26.06.5 “Aetherium”" },
  "dl.notice": {
    it: "La release <strong>26.06.5 «Aetherium»</strong> di SkillFishOS è disponibile in <strong>due edizioni</strong>: <strong>BC-250</strong> (la scheda AMD) e <strong>Generic</strong> (qualsiasi PC o VM x86-64). Complete e pronte all'uso. Progetto <strong>open-source</strong>.",
    en: "The <strong>26.06.5 “Aetherium”</strong> release of SkillFishOS comes in <strong>two editions</strong>: <strong>BC-250</strong> (the AMD board) and <strong>Generic</strong> (any x86-64 PC or VM). Complete and ready to use. <strong>Open-source</strong> project.",
  },
  "dl.btnsoon": { it: "ISO in arrivo", en: "ISO coming soon" },
  "dl.btn": { it: "Scarica la ISO", en: "Download the ISO" },
  "dl.ed.bc250": { it: "BC-250", en: "BC-250" },
  "dl.ed.generic": { it: "Generic (PC/VM)", en: "Generic (PC/VM)" },
  "dl.ed.slim": { it: "Slim (BC-250)", en: "Slim (BC-250)" },
  "dl.fast.h": {
    it: "Il modo più veloce, dall'Europa",
    en: "The fastest way, from Europe",
  },
  "dl.fast.sub": {
    it: "Internet Archive conserva le nostre ISO e le serve dai suoi server. Misurato da una linea italiana: <strong>circa 5 MB/s</strong> contro gli 0,4 di SourceForge, che serve tutto da San Diego. Stesso file, stesso checksum.",
    en: "The Internet Archive keeps our ISOs and serves them from its own servers. Measured from an Italian line: <strong>about 5 MB/s</strong> against 0.4 from SourceForge, which serves everything from San Diego. Same file, same checksum.",
  },
  "dl.fast.bc250": { it: "BC-250", en: "BC-250" },
  "dl.fast.generic": { it: "Generic (PC/VM)", en: "Generic (PC/VM)" },
  "dl.sf.h": { it: "Oppure da SourceForge", en: "Or from SourceForge" },
  "dl.sf.sub": {
    it: "Il mirror storico del progetto: più lento dall'Europa, ma è da qui che contiamo i download.",
    en: "The project's long-standing mirror: slower from Europe, but this is where our download counts come from.",
  },
  "dl.tor.h": { it: "Oppure via torrent", en: "Or over torrent" },
  "dl.tor.sub": {
    it: "Più veloce se in tanti scaricano insieme, e riprende da dove si era interrotto. Funziona anche senza altri utenti collegati: il torrent sa attingere direttamente ai nostri mirror.",
    en: "Faster when several people download at once, and it resumes where it left off. It works even with nobody else connected: the torrent can pull straight from our mirrors.",
  },
  "dl.tor.bc250": { it: "⇅ BC-250 · torrent", en: "⇅ BC-250 · torrent" },
  "dl.tor.generic": { it: "⇅ Generic · torrent", en: "⇅ Generic · torrent" },
  "dl.tor.magnet": { it: "magnet", en: "magnet" },
  "dl.ed.all": {
    it: "Tutti i file su SourceForge →",
    en: "All files on SourceForge →",
  },
  "dl.size": {
    it: "amd64 · ~{size} GB · btrfs + KDE Plasma · 2 edizioni su SourceForge",
    en: "amd64 · ~{size} GB · btrfs + KDE Plasma · 2 editions on SourceForge",
  },
  "dl.ver": {
    it: "Versione <strong>26.06.5 «Aetherium»</strong> · <strong>2 edizioni</strong> (BC-250 · Generic) · parte in inglese, lingua selezionabile in installazione",
    en: "Version <strong>26.06.5 “Aetherium”</strong> · <strong>2 editions</strong> (BC-250 · Generic) · boots in English, language selectable at install",
  },
  "dl.bugs.h": { it: "Hai trovato un problema?", en: "Found a problem?" },
  "dl.bugs.d": {
    it: "SkillFishOS è in continuo miglioramento. Per segnalare bug o problemi apri una <em>issue</em> su GitHub. (Presto aggiungeremo anche un indirizzo email.)",
    en: "SkillFishOS is continuously improving. To report bugs or problems, open an <em>issue</em> on GitHub. (We'll add an email address soon.)",
  },
  "dl.bugs.btn": { it: "Segnala su GitHub", en: "Report on GitHub" },

  "dl.req.h": { it: "Requisiti", en: "Requirements" },
  "dl.req.d": {
    it: "Una scheda <strong>AMD BC-250</strong> (APU Zen&nbsp;2 + RDNA&nbsp;2, 16&nbsp;GB GDDR6), un SSD/NVMe, un monitor <strong>DisplayPort</strong> e una chiavetta USB da almeno 8&nbsp;GB per l'installer.",
    en: "An <strong>AMD BC-250</strong> board (Zen&nbsp;2 + RDNA&nbsp;2 APU, 16&nbsp;GB GDDR6), an SSD/NVMe, a <strong>DisplayPort</strong> monitor and an 8&nbsp;GB+ USB stick for the installer.",
  },
  "dl.inc.h": { it: "Cosa include", en: "What's included" },
  "dl.inc.d": {
    it: "Kernel ottimizzato (40&nbsp;CU, governor, OC), tema steampunk completo, Steam + EmuDeck + ES-DE, stack AI locale, snapshot Btrfs e i tool Tuner e AI già pronti.",
    en: "An optimized kernel (40&nbsp;CU, governor, OC), the full steampunk theme, Steam + EmuDeck + ES-DE, a local AI stack, Btrfs snapshots and the Tuner & AI tools ready to go.",
  },
  "dl.steps.h": { it: "Installazione", en: "Installation" },
  "dl.step1": {
    it: "Scrivi la ISO su una chiavetta USB (Etcher, Ventoy o <code>dd</code>).",
    en: "Write the ISO to a USB stick (Etcher, Ventoy or <code>dd</code>).",
  },
  "dl.step2": {
    it: "Avvia la BC-250 da USB e segui l'installer grafico (Calamares).",
    en: "Boot the BC-250 from USB and follow the graphical installer (Calamares).",
  },
  "dl.step3": {
    it: "Al primo avvio è tutto già configurato: accendi e gioca.",
    en: "On first boot everything is set up: power on and play.",
  },

  "dl.repo.h": { it: "Aggiornamenti", en: "Updates" },
  "dl.repo.d": {
    it: "SkillFishOS si aggiorna dal <strong>repository ufficiale</strong>: kernel, app e temi arrivano da noi e sono testati, così gli aggiornamenti di Debian sid non rompono il sistema.",
    en: "SkillFishOS updates from its <strong>official repository</strong>: kernel, apps and themes come from us and are tested, so Debian sid updates can't break the system.",
  },

  // --- Gallery page ---
  "gal.title": { it: "Galleria — SkillFishOS", en: "Gallery — SkillFishOS" },
  "gal.eye": { it: "Galleria", en: "Gallery" },
  "gal.h2": {
    it: "Bello da vedere, comodo da usare.",
    en: "Great to look at, easy to use.",
  },
  "gal.sub": {
    it: "Uno sguardo a SkillFishOS in azione: desktop, gaming, emulazione e strumenti.",
    en: "A look at SkillFishOS in action: desktop, gaming, emulation and tools.",
  },
  "gal.desktop.t": { it: "Il desktop steampunk", en: "The steampunk desktop" },
  "gal.desktop.d": {
    it: "KDE Plasma a tema, con HUD di sistema live in alto a destra.",
    en: "Themed KDE Plasma, with a live system HUD in the top-right.",
  },
  "gal.about.t": { it: "Informazioni di sistema", en: "System info" },
  "gal.about.d": {
    it: "Branding completo: nome, logo e hardware riconosciuti come SkillFishOS.",
    en: "Full branding: name, logo and hardware recognized as SkillFishOS.",
  },
  "gal.emudeck.t": { it: "EmuDeck", en: "EmuDeck" },
  "gal.emudeck.d": {
    it: "Installazione e configurazione degli emulatori in pochi clic.",
    en: "Emulator install and setup in a few clicks.",
  },
  "gal.esde1.t": { it: "ES-DE — Frontend", en: "ES-DE — Frontend" },
  "gal.esde1.d": {
    it: "Il frontend ES-DE per sfogliare e avviare le tue librerie.",
    en: "The ES-DE frontend to browse and launch your libraries.",
  },
  "gal.ai.t": { it: "AI — Unsloth Studio sulla GPU", en: "AI — Unsloth Studio on the GPU" },
  "gal.ai.d": { it: "Motore, modelli scaricati dall'Hub, memoria e una chat di prova con i token al secondo.", en: "Engine, models pulled from the Hub, memory and a chat test with the tokens per second." },
  "gal.abyss.t": { it: "Desktop — tema SkillFish Abyss", en: "Desktop — the SkillFish Abyss theme" },
  "gal.abyss.d": { it: "Il secondo tema, scuro: si sceglie in Impostazioni di sistema, Tema globale.", en: "The second theme, a dark one: pick it in System Settings, Global Theme." },
  "gal.coral.t": { it: "Desktop — tema SkillFish Coral", en: "Desktop — the SkillFish Coral theme" },
  "gal.coral.d": { it: "Nero e rosso corallo, con il terminale e la schermata di accesso dello stesso colore.", en: "Black and coral red; the terminal and the login screen wear it too." },
  "gal.medusa.t": { it: "Desktop — tema SkillFish Medusa", en: "Desktop — the SkillFish Medusa theme" },
  "gal.medusa.d": { it: "Indaco e viola, come una medusa di notte.", en: "Indigo and violet, like a jellyfish at night." },
  "gal.pearl.t": { it: "Desktop — tema SkillFish Pearl", en: "Desktop — the SkillFish Pearl theme" },
  "gal.pearl.d": { it: "Il primo tema chiaro: bianco e blu oceano.", en: "The first light theme: white and ocean blue." },
  "gal.aimode.t": { it: "Modalità AI — il modello e i token al secondo", en: "AI mode — the model and its tokens per second" },
  "gal.aimode.d": { it: "Il desktop è spento e la memoria è del modello: qui Qwen3.8-2B scrive 172 token al secondo.", en: "The desktop is off and its memory goes to the model: here Qwen3.8-2B writes 172 tokens per second." },
  "gal.tuner.t": { it: "Tuner — la curva del governor", en: "Tuner — the governor curve" },
  "gal.tuner.d": { it: "MHz e millivolt: i nodi si trascinano o si scrivono nella tabella, e Applica è una prova a tempo.", en: "MHz and millivolts: drag the knots or type them in the table, and Apply is a timed trial." },
  "gal.stato.t": { it: "Stato — tutto a colpo d'occhio", en: "Status — everything at a glance" },
  "gal.stato.d": { it: "Un numero per scheda: GPU e tetto, CPU, unità di calcolo, ventola, kernel e driver Vulkan.", en: "One number per card: GPU and ceiling, CPU, compute units, fan, kernel and Vulkan driver." },
  "gal.monitor.t": { it: "Monitor — un grafico per grandezza", en: "Monitor — one chart per quantity" },
  "gal.monitor.d": { it: "Temperature, frequenze, carico, potenza, tensioni, ventola e memoria, con una barra per thread.", en: "Temperatures, clocks, load, power, voltages, fan and memory, with one bar per thread." },
  "gal.giochi.t": { it: "Giochi — Mesa, scheduler e Proton", en: "Games — Mesa, scheduler and Proton" },
  "gal.giochi.d": { it: "La nostra Mesa per lanciatore o di sistema, scx_bpfland durante il gioco, FSR 4 e GE-Proton 11.", en: "Our Mesa per launcher or system-wide, scx_bpfland while a game runs, FSR 4 and GE-Proton 11." },
  "gal.wukong.t": {
    it: "Black Myth: Wukong — 112 FPS",
    en: "Black Myth: Wukong — 112 FPS",
  },
  "gal.wukong.d": {
    it: "Media a 1080p sulla BC-250 (max 128, 1% basso 101).",
    en: "1080p average on the BC-250 (max 128, 1% low 101).",
  },
  "gal.super.t": {
    it: "Unigine Superposition — 12 938",
    en: "Unigine Superposition — 12,938",
  },
  "gal.super.d": {
    it: "1080p High: prestazioni da Radeon RX 6600 su una scheda da ~50 €.",
    en: "1080p High: Radeon RX 6600-class performance on a ~€50 board.",
  },
  "gal.heaven.t": {
    it: "Unigine Heaven — 113.7 FPS",
    en: "Unigine Heaven — 113.7 FPS",
  },
  "gal.heaven.d": {
    it: "Punteggio 2865 a 1080p Ultra, 8× AA, tassellazione Extreme.",
    en: "Score 2865 at 1080p Ultra, 8× AA, Extreme tessellation.",
  },
  "gal.boot.t": { it: "Avvio steampunk", en: "Steampunk boot" },
  "gal.boot.d": {
    it: "Splash brass coerente dal GRUB al desktop.",
    en: "A consistent brass splash from GRUB to the desktop.",
  },
  "gal.b1.t": {
    it: "Stesso hardware, +34% — vs Bazzite",
    en: "Same hardware, +34% — vs Bazzite",
  },
  "gal.b1.d": {
    it: "Superposition 1080p Extreme: la stessa BC-250 segna 4102 a clock di fabbrica su un'altra distro; SkillFishOS arriva a 5513. Leaderboard ufficiale Unigine.",
    en: "Superposition 1080p Extreme: the same BC-250 scores 4102 at stock clocks on another distro; SkillFishOS reaches 5513. Official Unigine leaderboard.",
  },
  "gal.b2.t": {
    it: "Pari a una Radeon RX 6600",
    en: "On par with a Radeon RX 6600",
  },
  "gal.b2.d": {
    it: "Superposition 1080p High: la BC-250 con SkillFishOS (12 938) eguaglia una RX 6600/6600 XT (12 454) da 200 €+. Leaderboard ufficiale Unigine.",
    en: "Superposition 1080p High: the BC-250 with SkillFishOS (12,938) matches a €200+ RX 6600/6600 XT (12,454). Official Unigine leaderboard.",
  },

  // --- Hardware page ---
  "hwp.title": {
    it: "Hardware AMD BC-250 — SkillFishOS",
    en: "AMD BC-250 hardware — SkillFishOS",
  },
  "hwp.eye": { it: "Hardware", en: "Hardware" },
  "hwp.h2": {
    it: 'Nato per l\'<span class="gold-text">AMD BC-250</span>.',
    en: 'Born for the <span class="gold-text">AMD BC-250</span>.',
  },
  "hwp.sub": {
    it: "Un'APU semi-custom AMD Zen 2 + RDNA 2 con 16 GB di GDDR6, liberata su Linux.",
    en: "A semi-custom AMD Zen 2 + RDNA 2 APU with 16 GB of GDDR6, unleashed on Linux.",
  },
  "hwp.specs.h": { it: "Specifiche", en: "Specifications" },
  "hwp.cpu.t": { it: "CPU — 8× Zen 2", en: "CPU — 8× Zen 2" },
  "hwp.cpu.d": {
    it: '"Oberon", <strong>8 core / 16 thread</strong> (la scheda ne espone 6, SkillFishOS sblocca gli altri due via SMU: <strong>+20%</strong> misurato), fino a <strong>4.0 GHz all-core</strong> in overclock.',
    en: '"Oberon", <strong>8 cores / 16 threads</strong> (the board exposes 6, SkillFishOS unlocks the other two via the SMU: <strong>+20%</strong> measured), up to <strong>4.0 GHz all-core</strong> overclocked.',
  },
  "hwp.gpu.t": { it: "GPU — RDNA 2", en: "GPU — RDNA 2" },
  "hwp.gpu.d": {
    it: '"Cyan Skillfish" (gfx1013), fino a 40 Compute Unit sbloccabili.',
    en: '"Cyan Skillfish" (gfx1013), up to 40 unlockable Compute Units.',
  },
  "hwp.mem.t": { it: "Memoria — 16 GB GDDR6", en: "Memory — 16 GB GDDR6" },
  "hwp.mem.d": {
    it: "Condivisa (UMA) tra CPU e GPU; su Linux il GTT estende la memoria video.",
    en: "Shared (UMA) between CPU and GPU; on Linux the GTT extends the video memory.",
  },
  "hwp.perf.t": { it: "Potenza — ~11 TFLOPS", en: "Compute — ~11 TFLOPS" },
  "hwp.perf.d": {
    it: "FP32 a 40 CU / 2000 MHz (vkpeak), con accelerazione Vulkan.",
    en: "FP32 at 40 CU / 2000 MHz (vkpeak), with Vulkan acceleration.",
  },
  "hwp.quirks.h": {
    it: "Difetti hardware (e come li risolviamo)",
    en: "Hardware flaws (and how we fix them)",
  },
  "hwp.q1.t": { it: "DisplayPort HPD rotto", en: "Broken DisplayPort HPD" },
  "hwp.q1.d": {
    it: "Il rilevamento del monitor non funziona → demone dedicato + parametro kernel <code>video=DP-1:e</code>.",
    en: "Monitor detection doesn't work → dedicated daemon + <code>video=DP-1:e</code> kernel parameter.",
  },
  "hwp.q2.t": { it: "Sospensione guasta", en: "Broken suspend" },
  "hwp.q2.d": {
    it: "La scheda non si risveglia → tutti gli stati di sleep disabilitati in modo permanente.",
    en: "The board won't wake up → all sleep states permanently disabled.",
  },
  "hwp.q3.t": { it: "IOMMU instabile", en: "Unstable IOMMU" },
  "hwp.q3.d": {
    it: "Da non abilitare mai → il sistema parte sempre senza IOMMU.",
    en: "Must never be enabled → the system always boots without IOMMU.",
  },
  "hwp.q4.t": { it: "Raffreddamento marginale", en: "Marginal cooling" },
  "hwp.q4.d": {
    it: "Solo sensore edge, niente sensore VRAM → thermal-guard a 85 °C sempre attivo.",
    en: "Edge sensor only, no VRAM sensor → an 85 °C thermal-guard always active.",
  },
  "hwp.cta": {
    it: "Approfondisci nella documentazione →",
    en: "Read more in the documentation →",
  },

  // --- Benchmark section (on the Hardware page) ---
  "bm.h": { it: "Prestazioni misurate", en: "Measured performance" },
  "bm.sub": {
    it: "vkpeak FP32-scalar (GFLOPS) sulla <strong>stessa</strong> BC-250, prima e dopo SkillFishOS.",
    en: "vkpeak FP32-scalar (GFLOPS) on the <strong>same</strong> BC-250, before and after SkillFishOS.",
  },
  "bm.bar1": { it: "Baseline — XanMod, 24 CU", en: "Baseline — XanMod, 24 CU" },
  "bm.bar2": { it: "tkg + governor, 24 CU", en: "tkg + governor, 24 CU" },
  "bm.bar3": {
    it: "SkillFishOS — tkg + governor + 40 CU",
    en: "SkillFishOS — tkg + governor + 40 CU",
  },
  "bm.unit": { it: "GFLOPS", en: "GFLOPS" },
  "bm.s1.l": { it: "FP32 vs baseline", en: "FP32 vs baseline" },
  "bm.s2.l": {
    it: "GFLOPS FP32 (≈11.3 TFLOPS)",
    en: "GFLOPS FP32 (≈11.3 TFLOPS)",
  },
  "bm.s3.l": { it: "GFLOPS FP16 (vec4)", en: "GFLOPS FP16 (vec4)" },
  "bm.s4.l": { it: "GIOPS int8 (dot-product)", en: "GIOPS int8 (dot-product)" },
  "bm.note": {
    it: "Misure <strong>vkpeak</strong> (Vulkan compute) sulla stessa scheda, da freddo e a riposo. Con le 40 CU attive la GPU rende <strong>1.84×</strong> rispetto al sistema di partenza. A riposo il governor scende a 350 MHz; edge ~54 °C dopo il carico compute.",
    en: "<strong>vkpeak</strong> (Vulkan compute) measurements on the same board, from cold and idle. With the 40 CUs active the GPU delivers <strong>1.84×</strong> over the starting system. At idle the governor drops to 350 MHz; edge ~54 °C after the compute load.",
  },
  "bm.src": {
    it: "Fonte: misurazioni del progetto su hardware reale (vkpeak). Dettagli in",
    en: "Source: project measurements on real hardware (vkpeak). Details in",
  },
  "bm.gpulink": {
    it: "GPU, governor e overclock",
    en: "GPU, governor and overclock",
  },

  // --- Wukong real-world load panel ---
  "wk.h": {
    it: "Sotto carico reale — Black Myth: Wukong (1080p)",
    en: "Real-world load — Black Myth: Wukong (1080p)",
  },
  "wk.note": {
    it: "Telemetria di ~4 minuti di gioco: <strong>CPU e GPU restano all'overclock pieno</strong> entro il limite termico di 85 °C — governor, OC e thermal-guard reggono un AAA pesante. (Wukong è <em>CPU/draw-call bound</em>: qui conta la stabilità sotto carico, non la risoluzione.)",
    en: "~4 minutes of in-game telemetry: <strong>CPU and GPU hold full overclock</strong> within the 85 °C thermal cap — governor, OC and thermal-guard handle a demanding AAA title. (Wukong is <em>CPU/draw-call bound</em>: what matters here is stability under load, not resolution.)",
  },
  "wk.l.gpu": { it: "GPU (safe-point)", en: "GPU (safe-point)" },
  "wk.l.gpuc": { it: "GPU edge (max 81)", en: "GPU edge (max 81)" },
  "wk.l.pwr": {
    it: "Assorbimento (picco 182 W)",
    en: "Power draw (peak 182 W)",
  },
  "wk.l.cpu": { it: "CPU (overclock)", en: "CPU (overclock)" },
  "wk.l.vram": { it: "VRAM in uso", en: "VRAM in use" },
  "wk.l.fan": { it: "Ventola", en: "Fan" },

  // --- Benchmark screenshots (captured on our own BC-250) ---
  "bs.h": {
    it: "Screenshot reali — catturati sul nostro ferro",
    en: "Real screenshots — captured on our own hardware",
  },
  "bs.sub": {
    it: "Niente render né mockup: catture dello schermo durante i benchmark, sulla <strong>nostra</strong> BC-250 con SkillFishOS. Tocca un'immagine per ingrandirla.",
    en: "No renders, no mockups: actual screen captures taken during the benchmarks, on <strong>our own</strong> BC-250 running SkillFishOS. Tap an image to enlarge.",
  },
  "bs.wk.c": {
    it: "Black Myth: Wukong — <strong>112 FPS</strong> di media a 1080p (max 128, 1% basso 101). APU AMD BC-250, GPU RADV gfx1013.",
    en: "Black Myth: Wukong — <strong>112 FPS</strong> average at 1080p (max 128, 1% low 101). AMD BC-250 APU, RADV gfx1013 GPU.",
  },
  "bs.hv.c": {
    it: "Unigine Heaven 4.0 — <strong>113.7 FPS</strong>, punteggio <strong>2865</strong> (1080p Ultra, 8× AA, tassellazione Extreme). Kernel 7.0.10-skillfishos (oggi spediamo la 7.4.0).",
    en: "Unigine Heaven 4.0 — <strong>113.7 FPS</strong>, score <strong>2865</strong> (1080p Ultra, 8× AA, Extreme tessellation). Kernel 7.0.10-skillfishos (we ship 7.4.0 today).",
  },
  "bs.sc.c": {
    it: "Unigine Heaven — la scena renderizzata in tempo reale sulla BC-250 durante il test.",
    en: "Unigine Heaven — the scene rendered in real time on the BC-250 during the run.",
  },

  // --- Gaming benchmarks (real results) ---
  "gb.h": {
    it: "Benchmark di gioco — risultati reali",
    en: "Game benchmarks — real results",
  },
  "gb.sub": {
    it: "Misurati sulla BC-250 con SkillFishOS, a 1080p. Una scheda da <strong>~50&nbsp;€</strong> che gioca nella fascia <strong>Radeon RX&nbsp;6600</strong>.",
    en: "Measured on the BC-250 with SkillFishOS, at 1080p. A <strong>~€50</strong> board playing in the <strong>Radeon RX&nbsp;6600</strong> class.",
  },
  "gb.wk.v": { it: "112 FPS", en: "112 FPS" },
  "gb.wk.l": {
    it: "Black Myth: Wukong · media a 1080p",
    en: "Black Myth: Wukong · 1080p average",
  },
  "gb.hv.v": { it: "2865", en: "2865" },
  "gb.hv.l": {
    it: "Unigine Heaven · 1080p Ultra/Extreme · 8× AA · 113 FPS",
    en: "Unigine Heaven · 1080p Ultra/Extreme · 8× AA · 113 FPS",
  },
  "gb.sp.v": { it: "12 938", en: "12,938" },
  "gb.sp.l": {
    it: "Unigine Superposition · 1080p High · (5513 in Extreme)",
    en: "Unigine Superposition · 1080p High · (5513 in Extreme)",
  },

  // --- Comparison: same hardware, different OS ---
  "cmp.os.h": {
    it: "Stesso hardware, +34% solo cambiando OS",
    en: "Same hardware, +34% just by changing OS",
  },
  "cmp.os.sub": {
    it: "Superposition 1080p Extreme, sulla <strong>stessa BC-250</strong>: SkillFishOS contro un'altra distro a clock di fabbrica.",
    en: "Superposition 1080p Extreme, on the <strong>same BC-250</strong>: SkillFishOS vs another distro at stock clocks.",
  },
  "cmp.os.b1": {
    it: "SkillFishOS — GPU 2230 · CPU 3900",
    en: "SkillFishOS — GPU 2230 · CPU 3900",
  },
  "cmp.os.b2": {
    it: "Altra distro (Bazzite) — GPU 2100 · CPU 3436",
    en: "Other distro (Bazzite) — GPU 2100 · CPU 3436",
  },
  "cmp.os.note": {
    it: "40 CU sbloccate, governor che spinge la GPU a 2230 MHz e overclock+undervolt CPU: <strong>+34% di prestazioni reali</strong> dallo stesso identico chip. Fonte: leaderboard ufficiale Unigine.",
    en: "Unlocked 40 CUs, a governor pushing the GPU to 2230 MHz and CPU overclock+undervolt: <strong>+34% real performance</strong> from the very same chip. Source: the official Unigine leaderboard.",
  },

  // --- Comparison: vs retail Radeons ---
  "cmp.gpu.h": {
    it: "Testa a testa con le Radeon desktop",
    en: "Head-to-head with desktop Radeons",
  },
  "cmp.gpu.sub": {
    it: "Superposition 1080p High: la BC-250 con SkillFishOS pareggia una <strong>RX&nbsp;6600/6600&nbsp;XT</strong> da 200&nbsp;€+.",
    en: "Superposition 1080p High: the BC-250 with SkillFishOS matches a <strong>RX&nbsp;6600/6600&nbsp;XT</strong> costing €200+.",
  },
  "cmp.gpu.b1": {
    it: "SkillFishOS — BC-250 (~50 €)",
    en: "SkillFishOS — BC-250 (~€50)",
  },
  "cmp.gpu.b2": {
    it: "Radeon RX 6600 / 6600 XT",
    en: "Radeon RX 6600 / 6600 XT",
  },
  "cmp.gpu.b3": {
    it: "Radeon RX 6700 / 6750 XT",
    en: "Radeon RX 6700 / 6750 XT",
  },
  "cmp.gpu.note": {
    it: "Compute grezzo da RX&nbsp;6700 (~11,3 TFLOPS), prestazioni di gioco da RX&nbsp;6600/6600&nbsp;XT — su una scheda da ~50&nbsp;€. Un die <strong>RDNA&nbsp;2 semi-custom di classe console</strong> («Oberon», gfx1013), liberato su Linux.",
    en: "Raw compute of an RX&nbsp;6700 (~11.3 TFLOPS), gaming performance of an RX&nbsp;6600/6600&nbsp;XT — on a ~€50 board. A <strong>semi-custom, console-class RDNA&nbsp;2 die</strong> (“Oberon”, gfx1013), unleashed on Linux.",
  },
  "cmp.axis": { it: "Score Superposition", en: "Superposition score" },

  // --- Overclock & Undervolt (real, hand-characterized data) ---
  "oc.h": {
    it: "Overclock & undervolt — caratterizzati a mano",
    en: "Overclock & undervolt — hand-characterized",
  },
  "oc.sub": {
    it: "Curve V/F misurate via SMU sull'APU «Oberon», con validazione termica reale. Tutto pilotabile dal <strong>Tuner</strong> con preset pronti.",
    en: "V/F curves measured via the SMU on the “Oberon” APU, with real thermal validation. All driveable from the <strong>Tuner</strong> with ready presets.",
  },
  "oc.cpu.v": { it: "4.0 GHz", en: "4.0 GHz" },
  "oc.cpu.l": {
    it: "CPU 8 core all-core · rimisurato gradino per gradino · 0 MCE",
    en: "CPU 8-core all-core · re-measured step by step · 0 MCEs",
  },
  "oc.uv.v": { it: "−194 mV", en: "−194 mV" },
  "oc.uv.l": {
    it: "Undervolt CPU a 3.7 GHz (1206→1012 mV) senza perdite",
    en: "CPU undervolt at 3.7 GHz (1206→1012 mV) with no loss",
  },
  "oc.gpu.v": { it: "2230 MHz", en: "2230 MHz" },
  "oc.gpu.l": {
    it: "GPU · 40 CU · governor SMU dedicato",
    en: "GPU · 40 CU · dedicated SMU governor",
  },
  "oc.cap.v": { it: "85 °C", en: "85 °C" },
  "oc.cap.l": {
    it: "Cap termico CPU+GPU: throttla il clock, non si spacca mai",
    en: "CPU+GPU thermal cap: throttles the clock, never breaks",
  },
  "oc.note": {
    it: "Per ogni frequenza abbiamo trovato il <strong>voltaggio minimo stabile</strong> leggendo il VID reale dall'SMU e validando con stress di 120s. I preset <strong>Stock · Performance · Turbo · Crazy</strong> applicano questi profili in un clic; un thermal-guard tiene tutto entro 85 °C. Dettagli completi nella documentazione.",
    en: "For every frequency we found the <strong>lowest stable voltage</strong> by reading the real VID from the SMU and validating with 120s stress. The <strong>Stock · Performance · Turbo · Crazy</strong> presets apply these profiles in one click; a thermal-guard keeps everything within 85 °C. Full details in the docs.",
  },

  // --- Donate / Support page ---
  "don.title": {
    it: "Sostienici — Offrici un caffè",
    en: "Support us — Buy us a coffee",
  },
  "don.eye": { it: "Sostieni il progetto", en: "Support the project" },
  "don.h2": {
    it: 'Aiutaci a forgiare il <span class="gold-text">futuro</span> di SkillFishOS',
    en: 'Help forge the <span class="gold-text">future</span> of SkillFishOS',
  },
  "don.sub": {
    it: "SkillFishOS è e resterà <strong>gratuito e open-source</strong>. Ma dietro c'è un <strong>piccolo team</strong> e una sola scheda: con un piccolo contributo lo sviluppo va più veloce e non si ferma.",
    en: "SkillFishOS is and will stay <strong>free and open-source</strong>. But behind it there's a <strong>small team</strong> and a single board: a small contribution keeps development fast — and alive.",
  },

  "don.why.h": {
    it: "Un piccolo team. Una sola scheda.",
    en: "A small team. One board.",
  },
  "don.why.p1": {
    it: "Dietro SkillFishOS c'è un <strong>piccolo team</strong>, che sviluppa, testa e mantiene tutto — kernel, app, tema, repository e sito — nel tempo libero e <strong>interamente a proprie spese</strong>. Il sistema operativo è e resterà gratuito e open-source: nessun paywall, nessuna pubblicità.",
    en: "Behind SkillFishOS there's a <strong>small team</strong> developing, testing and maintaining everything — kernel, apps, theme, repository and website — in our spare time and <strong>entirely out of our own pocket</strong>. The OS is and will remain free and open-source: no paywall, no ads.",
  },
  "don.why.p2": {
    it: "Oggi abbiamo <strong>una sola BC-250</strong>. Ogni patch al kernel, al governor o all'overclock va provata sull'unica scheda che abbiamo: se si blocca durante un test, lo sviluppo si ferma. Niente test in parallelo, niente confronto tra esemplari diversi (la «lotteria del silicio»), nessun margine per sperimentare in sicurezza. <strong>Con il tuo aiuto tutto questo cambia.</strong>",
    en: "Today we have <strong>just one BC-250</strong>. Every kernel, governor or overclock patch has to be tested on the only board we own: if it freezes mid-test, development stops. No parallel testing, no comparison between different chips (the “silicon lottery”), no room to experiment safely. <strong>Your help changes all of this.</strong>",
  },

  "don.use.h": { it: "Dove vanno le donazioni", en: "Where the money goes" },
  "don.use.sub": {
    it: "Trasparenza totale: ogni euro serve a sviluppare più in fretta e meglio.",
    en: "Full transparency: every euro goes into faster, better development.",
  },
  "don.u1.t": { it: "Altre schede BC-250", en: "More BC-250 boards" },
  "don.u1.d": {
    it: "Più schede = sviluppo più veloce e sicuro: test in parallelo, confronto del silicio e una scheda di scorta se una si guasta.",
    en: "More boards = faster, safer development: parallel testing, silicon comparison and a spare if one dies.",
  },
  "don.u2.t": { it: "Case e dissipatori", en: "Cases & heatsinks" },
  "don.u2.d": {
    it: "Raffreddamento migliore per spingere overclock e stabilità — e per validare soluzioni termiche da consigliarti.",
    en: "Better cooling to push overclock and stability — and to validate thermal solutions worth recommending to you.",
  },
  "don.u3.t": { it: "Infrastruttura", en: "Infrastructure" },
  "don.u3.d": {
    it: "Dominio, hosting, mirror e CI: i costi che tengono online sito, repository APT e download — oggi tutti a carico nostro.",
    en: "Domain, hosting, mirrors and CI: the costs that keep the website, APT repository and downloads online — all on us today.",
  },
  "don.u4.t": { it: "Tempo di sviluppo", en: "Development time" },
  "don.u4.d": {
    it: "Ogni contributo ci permette di dedicare più ore a nuove funzioni, fix e supporto, invece che ad altro.",
    en: "Every contribution lets us put more hours into new features, fixes and support, instead of elsewhere.",
  },

  "don.give.h": { it: "Offrici un caffè ", en: "Buy us a coffee " },
  "don.give.p": {
    it: "Scegli un importo: si apre PayPal con la cifra già pronta. Anche solo <strong>1, 2 o 5 €</strong> fanno una differenza enorme.",
    en: "Pick an amount: PayPal opens with the sum ready to go. Even just <strong>€1, €2 or €5</strong> makes a huge difference.",
  },
  "don.give.custom": { it: "Importo libero", en: "Any amount" },
  "don.give.or": {
    it: "oppure inquadra il QR con il telefono",
    en: "or scan the QR with your phone",
  },
  "don.give.scan": { it: "Inquadra per donare", en: "Scan to donate" },
  "don.give.note": {
    it: "Donazione una tantum tramite <strong>PayPal</strong>: nessun obbligo, nessun abbonamento. SkillFishOS resta gratuito e open-source per sempre.",
    en: "One-off donation via <strong>PayPal</strong>: no obligation, no subscription. SkillFishOS stays free and open-source forever.",
  },
  "don.thanks": {
    it: "Grazie di cuore — ogni contributo accende un altro pezzo di questa console. ",
    en: "Thank you, truly — every contribution lights up another piece of this console. ",
  },

  // --- Community / free ways to help (donate page + download page) ---
  "comm.h": {
    it: "Non puoi donare? Aiutaci lo stesso — è gratis",
    en: "Can't donate? Help anyway — it's free",
  },
  "comm.sub": {
    it: "Tre gesti da un minuto che fanno crescere il progetto tanto quanto una donazione.",
    en: "Three one-minute gestures that grow the project as much as a donation.",
  },
  "comm.star.t": { it: "Metti una stella su GitHub", en: "Star us on GitHub" },
  "comm.star.d": {
    it: "Più stelle = più visibilità = più persone che scoprono SkillFishOS e contribuiscono. È il modo più veloce per darci una mano.",
    en: "More stars = more visibility = more people discovering SkillFishOS and contributing. It's the fastest way to help.",
  },
  "comm.star.btn": { it: "Metti una stella →", en: "Star the repo →" },
  "comm.review.t": { it: "Lascia una recensione", en: "Leave a review" },
  "comm.review.d": {
    it: "Hai provato SkillFishOS? Racconta com'è andata su SourceForge: le recensioni convincono altri a provarlo e ci dicono cosa migliorare.",
    en: "Tried SkillFishOS? Tell others how it went on SourceForge: reviews convince newcomers to try it and tell us what to improve.",
  },
  "comm.review.btn": {
    it: "Recensisci su SourceForge →",
    en: "Review on SourceForge →",
  },
  "comm.idea.t": { it: "Proponi un'idea", en: "Suggest an idea" },
  "comm.idea.d": {
    it: "Quale funzione ti renderebbe la vita più facile? Apri una discussione: le idee degli utenti guidano le prossime versioni di SkillFishOS.",
    en: "Which feature would make your life easier? Start a discussion: user ideas drive the next SkillFishOS releases.",
  },
  "comm.idea.btn": { it: "Proponi una funzione →", en: "Suggest a feature →" },

  // --- Contact page ---
  "ct.title": { it: "Contatti — SkillFishOS", en: "Contact — SkillFishOS" },
  "ct.eye": { it: "Contatti", en: "Contact" },
  "ct.h2": { it: "Scrivici", en: "Get in touch" },
  "ct.sub": {
    it: "Assistenza, informazioni o altro: compila il modulo e ti risponderemo via email.",
    en: "Support, information or anything else: fill in the form and we'll reply by email.",
  },
  "ct.f.name": { it: "Nome", en: "Name" },
  "ct.f.email": { it: "La tua email", en: "Your email" },
  "ct.f.type": { it: "Tipo di richiesta", en: "Request type" },
  "ct.f.msg": { it: "Messaggio", en: "Message" },
  "ct.f.captcha": { it: "Quanto fa", en: "How much is" },
  "ct.type.support": { it: "Assistenza", en: "Support" },
  "ct.type.info": { it: "Informazioni", en: "Information" },
  "ct.type.other": { it: "Altro", en: "Other" },
  "ct.send": { it: "Invia richiesta", en: "Send request" },
  "ct.privacy": {
    it: "Non pubblichiamo la nostra email per ridurre lo spam: il modulo la inoltra in modo sicuro. I dati inseriti servono solo a risponderti.",
    en: "We don't publish our email to reduce spam: the form forwards it securely. The data you enter is only used to reply to you.",
  },
  "ct.ok": {
    it: "Messaggio inviato! Ti risponderemo al più presto.",
    en: "Message sent! We'll get back to you soon.",
  },
  "ct.err.captcha": {
    it: "Verifica anti-spam errata. Riprova.",
    en: "Anti-spam check failed. Please try again.",
  },
  "ct.err.fields": {
    it: "Controlla i campi: nome, email valida e messaggio sono obbligatori.",
    en: "Check the fields: name, a valid email and a message are required.",
  },
  "ct.err.send": {
    it: "Invio non riuscito. Riprova più tardi o scrivici su GitHub.",
    en: "Sending failed. Please try later or reach us on GitHub.",
  },
  "ct.err.generic": {
    it: "Si è verificato un errore. Riprova.",
    en: "Something went wrong. Please try again.",
  },
};

export function t(key: string, lang: Lang): string {
  const ex = extra[lang];
  if (ex && ex[key] !== undefined) return ex[key];
  const e = strings[key];
  if (!e) return key;
  // pl/uk are not in the it/en table: fall back to English, then Italian.
  return (e as Record<string, string>)[lang] ?? e.en ?? e[defaultLang];
}

/** Locale-aware path helper: non-default locales live under /<lang>. */
export function localePath(path: string, lang: Lang): string {
  const clean = path.startsWith("/") ? path : `/${path}`;
  if (lang === defaultLang) return clean;
  return `/${lang}${clean === "/" ? "" : clean}`;
}
