"use strict";
// SkillFishOS Remote Manager - dynamic, module-composed dashboard frontend (IT/EN).
const $ = (s, r = document) => r.querySelector(s);
const api = (p, opt) => fetch(p, Object.assign({ credentials: "same-origin" }, opt));
const post = (p, body) => api(p, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });

// ---------------- i18n ----------------
// Detection recognised ONLY Italian and sent everyone else to English, Poles
// and Ukrainians included. Now the prefix of the browser language is checked;
// if it is not one of ours we stay in English, which is the right fallback.
let LANG = localStorage.getItem("sflang") || (function () {
  var n = (navigator.language || "en").toLowerCase();
  if (n.startsWith("it")) return "it";
  if (n.startsWith("pl")) return "pl";
  if (n.startsWith("uk") || n.startsWith("ua")) return "uk";
  if (n.startsWith("ru")) return "ru";
  if (n.startsWith("es")) return "es";
  if (n.startsWith("pt")) return "pt";
  if (n.startsWith("de")) return "de";
  if (n.startsWith("fr")) return "fr";
  return "en";
})();
const STR = {
  ai_version: { it: "Versione", en: "Version", pl: "Wersja", uk: "Версія", ru: "Версия", es: "Versión", pt: "Versão", de: "Version", fr: "Version" },
  ai_backend: { it: "Backend", en: "Backend", pl: "Backend", uk: "Бекенд", ru: "Бэкенд", es: "Backend", pt: "Backend", de: "Backend", fr: "Backend" },
  ai_avail: { it: "disponibile", en: "available", pl: "dostępna", uk: "доступна", ru: "доступна", es: "disponible", pt: "disponível", de: "verfügbar", fr: "disponible" },
  ai_needkey: { it: "serve la chiave", en: "needs the key", pl: "potrzebny klucz", uk: "потрібен ключ", ru: "нужен ключ", es: "hace falta la clave", pt: "precisa da chave", de: "Schlüssel nötig", fr: "clé requise" },
  ai_notinst: { it: "non installato", en: "not installed", pl: "nie zainstalowany", uk: "не встановлено", ru: "не установлен", es: "no instalado", pt: "não instalado", de: "nicht installiert", fr: "non installé" },
  ai_update: { it: "Aggiorna", en: "Update", pl: "Aktualizuj", uk: "Оновити", ru: "Обновить", es: "Actualizar", pt: "Atualizar", de: "Aktualisieren", fr: "Mettre à jour" },
  ai_install: { it: "Installa", en: "Install", pl: "Zainstaluj", uk: "Встановити", ru: "Установить", es: "Instalar", pt: "Instalar", de: "Installieren", fr: "Installer" },
  ai_update_q: { it: "Rilancio l'installatore ufficiale di Unsloth (qualche GB, il motore si riavvia)?", en: "Rerun the official Unsloth installer (a few GB, the engine restarts)?", pl: "Uruchomić ponownie oficjalny instalator Unsloth (kilka GB, silnik się zrestartuje)?", uk: "Запустити офіційний інсталятор Unsloth знову (кілька ГБ, рушій перезапуститься)?", ru: "Запустить официальный установщик Unsloth заново (несколько ГБ, движок перезапустится)?", es: "¿Volver a ejecutar el instalador oficial de Unsloth (varios GB, el motor se reinicia)?", pt: "Executar de novo o instalador oficial do Unsloth (alguns GB, o motor reinicia)?", de: "Den offiziellen Unsloth-Installer erneut ausführen (einige GB, der Motor startet neu)?", fr: "Relancer l'installateur officiel d'Unsloth (quelques Go, le moteur redémarre) ?" },
  ai_updating: { it: "Aggiornamento in corso…", en: "Updating…", pl: "Aktualizacja…", uk: "Оновлення…", ru: "Обновление…", es: "Actualizando…", pt: "A atualizar…", de: "Aktualisiere…", fr: "Mise à jour…" },
  ai_autostart: { it: "All'avvio", en: "At boot", pl: "Przy starcie", uk: "При запуску", ru: "При запуске", es: "Al arrancar", pt: "Na inicialização", de: "Beim Start", fr: "Au démarrage" },
  ai_lan: { it: "Raggiungibile dalla rete locale", en: "Reachable from the local network", pl: "Dostępny w sieci lokalnej", uk: "Доступний з локальної мережі", ru: "Доступен из локальной сети", es: "Accesible desde la red local", pt: "Acessível na rede local", de: "Im lokalen Netz erreichbar", fr: "Joignable depuis le réseau local" },
  ai_lan_hint: { it: "Studio chiede il suo utente e la sua password.", en: "Studio asks for its own user and password.", pl: "Studio pyta o własnego użytkownika i hasło.", uk: "Studio запитує власного користувача і пароль.", ru: "Studio спрашивает своего пользователя и пароль.", es: "Studio pide su propio usuario y contraseña.", pt: "O Studio pede usuário e senha próprios.", de: "Studio fragt nach eigenem Benutzer und Passwort.", fr: "Studio demande son propre utilisateur et mot de passe." },
  ai_slots: { it: "Chat in parallelo", en: "Parallel chats", pl: "Równoległe czaty", uk: "Паралельні чати", ru: "Параллельные чаты", es: "Chats en paralelo", pt: "Chats em paralelo", de: "Parallele Chats", fr: "Chats en parallèle" },
  ai_apply: { it: "Applica", en: "Apply", pl: "Zastosuj", uk: "Застосувати", ru: "Применить", es: "Aplicar", pt: "Aplicar", de: "Anwenden", fr: "Appliquer" },
  ai_first: { it: "Primo accesso", en: "First sign-in", pl: "Pierwsze logowanie", uk: "Перший вхід", ru: "Первый вход", es: "Primer acceso", pt: "Primeiro acesso", de: "Erste Anmeldung", fr: "Première connexion" },
  ai_first_hint: { it: "Scegli la password di Studio. La chiave API viene creata insieme.", en: "Choose the Studio password. The API key is created with it.", pl: "Wybierz hasło do Studio. Klucz API powstaje razem z nim.", uk: "Виберіть пароль Studio. Ключ API створюється разом із ним.", ru: "Выберите пароль Studio. Ключ API создаётся вместе с ним.", es: "Elige la contraseña de Studio. La clave API se crea a la vez.", pt: "Escolhe a senha do Studio. A chave API é criada com ela.", de: "Wähle das Studio-Passwort. Der API-Schlüssel entsteht dabei.", fr: "Choisis le mot de passe de Studio. La clé API est créée en même temps." },
  ai_newpw: { it: "nuova password", en: "new password", pl: "nowe hasło", uk: "новий пароль", ru: "новый пароль", es: "nueva contraseña", pt: "nova senha", de: "neues Passwort", fr: "nouveau mot de passe" },
  ai_repeat: { it: "ripeti", en: "repeat", pl: "powtórz", uk: "повторіть", ru: "повторите", es: "repite", pt: "repete", de: "wiederholen", fr: "répéter" },
  ai_setup: { it: "Imposta e crea la chiave", en: "Set and create the key", pl: "Ustaw i utwórz klucz", uk: "Задати і створити ключ", ru: "Задать и создать ключ", es: "Fijar y crear la clave", pt: "Definir e criar a chave", de: "Setzen und Schlüssel erzeugen", fr: "Définir et créer la clé" },
  ai_short: { it: "Almeno 8 caratteri.", en: "At least 8 characters.", pl: "Co najmniej 8 znaków.", uk: "Щонайменше 8 символів.", ru: "Не меньше 8 символов.", es: "Al menos 8 caracteres.", pt: "Pelo menos 8 caracteres.", de: "Mindestens 8 Zeichen.", fr: "Au moins 8 caractères." },
  ai_mismatch: { it: "Le due password non coincidono.", en: "The two passwords do not match.", pl: "Hasła się różnią.", uk: "Паролі не збігаються.", ru: "Пароли не совпадают.", es: "Las dos contraseñas no coinciden.", pt: "As duas senhas não coincidem.", de: "Die Passwörter stimmen nicht überein.", fr: "Les deux mots de passe ne correspondent pas." },
  ai_createkey: { it: "Crea la chiave", en: "Create the key", pl: "Utwórz klucz", uk: "Створити ключ", ru: "Создать ключ", es: "Crear la clave", pt: "Criar a chave", de: "Schlüssel erzeugen", fr: "Créer la clé" },
  ai_pwph: { it: "password di Studio", en: "Studio password", pl: "hasło Studio", uk: "пароль Studio", ru: "пароль Studio", es: "contraseña de Studio", pt: "senha do Studio", de: "Studio-Passwort", fr: "mot de passe Studio" },
  ai_models: { it: "Modelli", en: "Models", pl: "Modele", uk: "Моделі", ru: "Модели", es: "Modelos", pt: "Modelos", de: "Modelle", fr: "Modèles" },
  ai_none: { it: "nessun modello scaricato", en: "no model downloaded", pl: "brak pobranych modeli", uk: "жодної моделі не завантажено", ru: "модели не скачаны", es: "ningún modelo descargado", pt: "nenhum modelo baixado", de: "kein Modell geladen", fr: "aucun modèle téléchargé" },
  ai_loaded: { it: "in memoria", en: "loaded", pl: "w pamięci", uk: "у пам'яті", ru: "в памяти", es: "en memoria", pt: "em memória", de: "geladen", fr: "chargé" },
  ai_repo: { it: "repository Hugging Face, es. unsloth/Qwen3-4B-GGUF", en: "Hugging Face repository, e.g. unsloth/Qwen3-4B-GGUF", pl: "repozytorium Hugging Face, np. unsloth/Qwen3-4B-GGUF", uk: "репозиторій Hugging Face, напр. unsloth/Qwen3-4B-GGUF", ru: "репозиторий Hugging Face, напр. unsloth/Qwen3-4B-GGUF", es: "repositorio de Hugging Face, p. ej. unsloth/Qwen3-4B-GGUF", pt: "repositório Hugging Face, p. ex. unsloth/Qwen3-4B-GGUF", de: "Hugging-Face-Repository, z. B. unsloth/Qwen3-4B-GGUF", fr: "dépôt Hugging Face, ex. unsloth/Qwen3-4B-GGUF" },
  ai_lookup: { it: "Cerca", en: "Look up", pl: "Szukaj", uk: "Знайти", ru: "Найти", es: "Buscar", pt: "Procurar", de: "Suchen", fr: "Chercher" },
  ai_download: { it: "Scarica", en: "Download", pl: "Pobierz", uk: "Завантажити", ru: "Скачать", es: "Descargar", pt: "Transferir", de: "Herunterladen", fr: "Télécharger" },
  ai_dl_running: { it: "Download avviato…", en: "Download started…", pl: "Pobieranie rozpoczęte…", uk: "Завантаження почалося…", ru: "Загрузка началась…", es: "Descarga iniciada…", pt: "Transferência iniciada…", de: "Download gestartet…", fr: "Téléchargement lancé…" },
  ai_dl_done: { it: "Download finito.", en: "Download finished.", pl: "Pobieranie zakończone.", uk: "Завантаження завершено.", ru: "Загрузка завершена.", es: "Descarga terminada.", pt: "Transferência concluída.", de: "Download abgeschlossen.", fr: "Téléchargement terminé." },
  ai_openhub: { it: "Apri l'Hub", en: "Open the Hub", pl: "Otwórz Hub", uk: "Відкрити Hub", ru: "Открыть Hub", es: "Abrir el Hub", pt: "Abrir o Hub", de: "Hub öffnen", fr: "Ouvrir le Hub" },
  x_zthint: { it: "Dopo «Entra», autorizza il nodo su my.zerotier.com. Poi raggiungi la dashboard da ovunque: https://&lt;IP ZeroTier&gt;:8443",
              en: "After Join, authorize the node on my.zerotier.com. Then reach the dashboard from anywhere: https://&lt;ZeroTier IP&gt;:8443",
              pl: "Po «Dołącz» autoryzuj węzeł na my.zerotier.com. Potem otwórz panel z dowolnego miejsca: https://&lt;IP ZeroTier&gt;:8443",
              uk: "Після «Приєднатися» авторизуйте вузол на my.zerotier.com. Далі відкривайте панель звідусіль: https://&lt;IP ZeroTier&gt;:8443",
              ru: "После «Присоединиться» разрешите узел на my.zerotier.com. Дальше панель открывается откуда угодно: https://&lt;IP ZeroTier&gt;:8443", es: "Tras «Unirse», autoriza el nodo en my.zerotier.com. Luego abre el panel desde cualquier sitio: https://&lt;IP de ZeroTier&gt;:8443", pt: "Depois de “Entrar”, autorize o nó em my.zerotier.com. Aí abra o painel de qualquer lugar: https://&lt;IP do ZeroTier&gt;:8443", de: "Nach „Beitreten“ den Knoten auf my.zerotier.com freigeben. Danach erreichst du die Leiste von überall: https://&lt;ZeroTier-IP&gt;:8443",
              fr: "Après « Rejoindre », autorisez le nœud sur my.zerotier.com. Ensuite le panneau s'ouvre de n'importe où : https://&lt;IP ZeroTier&gt;:8443" },
  x_ztno: { it: "ZeroTier non è installato. «Installa» lo scarica dal sito di chi lo fa e aggiunge quel sito alle sorgenti degli aggiornamenti.",
            en: "ZeroTier is not installed. Install downloads it from its makers' site and adds that site to the sources of the updates.",
            pl: "ZeroTier nie jest zainstalowany. „Zainstaluj” pobiera go ze strony producenta i dodaje ją do źródeł aktualizacji.",
            uk: "ZeroTier не встановлено. «Встановити» завантажує його із сайту розробників і додає цей сайт до джерел оновлень.",
            ru: "ZeroTier не установлен. «Установить» загружает его с сайта разработчиков и добавляет этот сайт в источники обновлений.",
            es: "ZeroTier no está instalado. «Instalar» lo descarga del sitio de sus creadores y añade ese sitio a las fuentes de actualizaciones.",
            pt: "O ZeroTier não está instalado. “Instalar” baixa-o do site de quem o faz e adiciona esse site às fontes de atualização.",
            de: "ZeroTier ist nicht installiert. „Installieren“ lädt es von der Seite des Herstellers und nimmt diese in die Quellen der Aktualisierungen auf.",
            fr: "ZeroTier n'est pas installé. « Installer » le télécharge depuis le site de ses auteurs et ajoute ce site aux sources des mises à jour." },
  x_ztsent: { it: "Richiesta inviata — autorizza su my.zerotier.com",
              en: "Request sent — authorize on my.zerotier.com",
              pl: "Wysłano prośbę — autoryzuj na my.zerotier.com",
              uk: "Запит надіслано — авторизуйте на my.zerotier.com",
              ru: "Запрос отправлен — разрешите на my.zerotier.com", es: "Petición enviada — autoriza en my.zerotier.com", pt: "Pedido enviado — autorize em my.zerotier.com", de: "Anfrage gesendet — auf my.zerotier.com freigeben",
              fr: "Demande envoyée — autorisez sur my.zerotier.com" },
  x_kvhint2: { it: "q8_0 dimezza la KV cache (più contesto). Sbloccare la GTT permette modelli più grandi ma richiede il riavvio.", en: "q8_0 halves the KV cache (more context). Unlocking GTT allows bigger models but needs a reboot.", pl: "q8_0 zmniejsza KV cache o połowę (więcej kontekstu). Odblokowanie GTT pozwala na większe modele, ale wymaga restartu.", uk: "q8_0 зменшує KV cache удвічі (більше контексту). Розблокування GTT дозволяє більші моделі, але потребує перезавантаження.",
               ru: "q8_0 уменьшает KV cache вдвое (больше контекста). Разблокировка GTT позволяет модели побольше, но требует перезагрузки.", es: "q8_0 reduce a la mitad la KV cache (más contexto). Desbloquear el GTT permite modelos más grandes pero necesita reiniciar.", pt: "q8_0 corta a KV cache pela metade (mais contexto). Liberar o GTT permite modelos maiores, mas exige reiniciar.", de: "q8_0 halbiert den KV-Zwischenspeicher (mehr Kontext). Das Freigeben des GTT erlaubt größere Modelle, braucht aber einen Neustart.",
               fr: "q8_0 réduit de moitié le cache KV (plus de contexte). Déverrouiller le GTT permet des modèles plus gros mais demande un redémarrage." },
  x_qgtt: { it: "Sbloccare la GTT? Modifica il boot e richiede il RIAVVIO.", en: "Unlock GTT? Edits boot config, needs a REBOOT.", pl: "Odblokować GTT? Zmienia konfigurację startu i wymaga RESTARTU.", uk: "Розблокувати GTT? Змінює конфігурацію завантаження і потребує ПЕРЕЗАВАНТАЖЕННЯ.",
            ru: "Разблокировать GTT? Меняет настройки загрузки и требует ПЕРЕЗАГРУЗКИ.", es: "¿Desbloquear el GTT? Cambia la configuración de arranque y necesita REINICIAR.", pt: "Liberar o GTT? Muda a configuração de boot e exige REINICIAR.", de: "GTT freigeben? Ändert die Starteinstellungen und braucht einen NEUSTART.",
            fr: "Déverrouiller le GTT ? Modifie la configuration de démarrage et demande un REDÉMARRAGE." },
  x_qkv: { it: "KV cache → q8_0? Riavvia il motore AI locale.", en: "KV cache → q8_0? Restarts the local AI engine.", pl: "KV cache → q8_0? Uruchamia ponownie lokalny silnik SI.", uk: "KV cache → q8_0? Перезапускає локальний рушій ШІ.",
           ru: "KV cache → q8_0? Перезапустит локальный движок ИИ.", es: "¿KV cache → q8_0? Reinicia el motor de IA local.", pt: "KV cache → q8_0? Reinicia o motor de IA local.", de: "KV-Zwischenspeicher → q8_0? Startet den örtlichen KI-Motor neu.",
           fr: "Cache KV → q8_0 ? Relance le moteur d'IA local." },
  x_open: { it: "Apri ", en: "Open ", pl: "Otwórz ", uk: "Відкрити ", ru: "Открыть ", es: "Abrir ", pt: "Abrir ", de: "Öffnen ", fr: "Ouvrir " },
  // Keys that came from the pattern `const it = LANG === "it"` + `it ? ... : ...`,
  // which was text outside the dictionary: whoever did not use Italian or
  // English saw English anyway, whatever language they had chosen.
  x_ctx: { it: "Contesto", en: "Context", pl: "Kontekst", uk: "Контекст", ru: "Контекст", es: "Contexto", pt: "Contexto", de: "Kontext", fr: "Contexte" },
  x_gttcap: { it: "Cap GTT", en: "GTT cap", pl: "Limit GTT", uk: "Ліміт GTT", ru: "Предел GTT", es: "Límite del GTT", pt: "Limite do GTT", de: "GTT-Grenze", fr: "Limite du GTT" },
  x_unlocked: { it: "sbloccato", en: "unlocked", pl: "odblokowane", uk: "розблоковано", ru: "разблокировано", es: "desbloqueado", pt: "liberado", de: "freigegeben", fr: "déverrouillé" },
  x_kv: { it: "KV cache q8_0", en: "KV cache q8_0", pl: "KV cache q8_0", uk: "KV cache q8_0", ru: "KV cache q8_0", es: "KV cache q8_0", pt: "KV cache q8_0", de: "KV-Zwischenspeicher q8_0",
          fr: "Cache KV q8_0" },
  x_gttbtn: { it: "Sblocca GTT (riavvio)", en: "Unlock GTT (reboot)", pl: "Odblokuj GTT (restart)", uk: "Розблокувати GTT (перезавантаження)",
              ru: "Разблокировать GTT (перезагрузка)", es: "Desbloquear GTT (reinicio)", pt: "Liberar o GTT (reinício)", de: "GTT freigeben (Neustart)",
              fr: "Déverrouiller le GTT (redémarrage)" },
  x_optdone: { it: "Già ottimizzato ✓", en: "Already optimized ✓", pl: "Już zoptymalizowane ✓", uk: "Уже оптимізовано ✓",
               ru: "Уже настроено ✓", es: "Ya optimizado ✓", pt: "Já otimizado ✓", de: "Bereits abgestimmt ✓",
               fr: "Déjà optimisé ✓" },
  x_applying: { it: "Applico…", en: "Applying…", pl: "Stosowanie…", uk: "Застосування…", ru: "Применяю…", es: "Aplicando…", pt: "Aplicando…", de: "Wird angewendet…", fr: "Application…" },
  // the theme menu in the top bar
  th_t: { it: "Tema", en: "Theme", pl: "Motyw", uk: "Тема", ru: "Тема", es: "Tema", pt: "Tema", de: "Design", fr: "Thème" },
  th_desktop: { it: "Come il desktop", en: "As the desktop", pl: "Jak pulpit", uk: "Як на робочому столі", ru: "Как на рабочем столе", es: "Como el escritorio", pt: "Como a área de trabalho", de: "Wie der Desktop", fr: "Comme le bureau" },
  th_steampunk: { it: "Ottone", en: "Brass", pl: "Mosiądz", uk: "Латунь", ru: "Латунь", es: "Latón", pt: "Latão", de: "Messing", fr: "Laiton" },
  th_abyss: { it: "Abyss (scuro)", en: "Abyss (dark)", pl: "Abyss (ciemny)", uk: "Abyss (темна)", ru: "Abyss (тёмная)", es: "Abyss (oscuro)", pt: "Abyss (escuro)", de: "Abyss (dunkel)", fr: "Abyss (sombre)" },
  th_light: { it: "Chiaro", en: "Light", pl: "Jasny", uk: "Світла", ru: "Светлая", es: "Claro", pt: "Claro", de: "Hell", fr: "Clair" },
  x_mods: { it: "Moduli esposti", en: "Exposed modules", pl: "Udostępnione moduły", uk: "Відкриті модулі",
            ru: "Открытые модули", es: "Módulos expuestos", pt: "Módulos expostos", de: "Offene Module",
            fr: "Modules exposés" },
  x_updated: { it: "Aggiornato", en: "Updated", pl: "Zaktualizowano", uk: "Оновлено", ru: "Обновлено", es: "Actualizado", pt: "Atualizado", de: "Aktualisiert", fr: "Mis à jour" },
  x_localai: { it: "AI locale", en: "On-device AI", pl: "SI lokalna", uk: "Локальний ШІ", ru: "Локальный ИИ", es: "IA local", pt: "IA local", de: "Örtliche KI", fr: "IA locale" },
  x_nomodels: { it: "nessun modello installato", en: "no models installed", pl: "brak zainstalowanych modeli", uk: "моделі не встановлені",
                ru: "модели не установлены", es: "no hay modelos instalados", pt: "nenhum modelo instalado", de: "keine Modelle eingerichtet",
                fr: "aucun modèle installé" },
  x_engine: { it: "Motore", en: "Engine", pl: "Silnik", uk: "Рушій", ru: "Движок", es: "Motor", pt: "Motor", de: "Motor", fr: "Moteur" },
  x_accel: { it: "Accelerazione", en: "Acceleration", pl: "Akceleracja", uk: "Прискорення", ru: "Ускорение", es: "Aceleración", pt: "Aceleração", de: "Beschleunigung", fr: "Accélération" },
  x_apikey: { it: "Chiave API di Unsloth", en: "Unsloth API key", pl: "Klucz API Unsloth", uk: "Ключ API Unsloth",
              ru: "Ключ API Unsloth", es: "Clave de API de Unsloth", pt: "Chave de API do Unsloth", de: "API-Schlüssel von Unsloth",
              fr: "Clé d'API Unsloth" },
  x_save: { it: "Salva", en: "Save", pl: "Zapisz", uk: "Зберегти", ru: "Сохранить", es: "Guardar", pt: "Salvar", de: "Sichern", fr: "Enregistrer" },
  x_first: { it: "Primo accesso a Unsloth Studio", en: "First sign-in to Unsloth Studio", pl: "Pierwsze logowanie do Unsloth Studio", uk: "Перший вхід до Unsloth Studio",
             ru: "Первый вход в Unsloth Studio", es: "Primer acceso a Unsloth Studio", pt: "Primeiro acesso ao Unsloth Studio", de: "Erste Anmeldung bei Unsloth Studio",
             fr: "Première connexion à Unsloth Studio" },
  x_user: { it: "Utente", en: "User", pl: "Użytkownik", uk: "Користувач", ru: "Пользователь", es: "Usuario", pt: "Usuário", de: "Benutzer", fr: "Utilisateur" },
  x_initpw: { it: "Password iniziale", en: "Initial password", pl: "Hasło początkowe", uk: "Початковий пароль",
              ru: "Начальный пароль", es: "Contraseña inicial", pt: "Senha inicial", de: "Anfangskennwort",
              fr: "Mot de passe initial" },
  x_chat: { it: "Chat", en: "Chat", pl: "Czat", uk: "Чат", ru: "Чат", es: "Chat", pt: "Chat", de: "Chat", fr: "Discussion" },
  x_models: { it: "Modelli installati", en: "Installed models", pl: "Zainstalowane modele", uk: "Встановлені моделі",
              ru: "Установленные модели", es: "Modelos instalados", pt: "Modelos instalados", de: "Eingerichtete Modelle",
              fr: "Modèles installés" },
  x_pullph: { it: "scarica modello (es. qwen3:14b)", en: "pull model (e.g. qwen3:14b)", pl: "pobierz model (np. qwen3:14b)", uk: "завантажити модель (напр. qwen3:14b)",
              ru: "скачать модель (напр. qwen3:14b)", es: "descargar modelo (p. ej. qwen3:14b)", pt: "baixar modelo (ex.: qwen3:14b)", de: "Modell holen (z. B. qwen3:14b)",
              fr: "télécharger un modèle (p. ex. qwen3:14b)" },
  x_pull: { it: "Scarica", en: "Pull", pl: "Pobierz", uk: "Завантажити", ru: "Скачать", es: "Descargar", pt: "Baixar", de: "Holen", fr: "Télécharger" },
  x_ailevel: { it: "Livello", en: "Level", pl: "Poziom", uk: "Рівень", ru: "Уровень", es: "Nivel", pt: "Nível", de: "Stufe", fr: "Niveau" },
  x_ailv_studio: { it: "Studio acceso (tutto)", en: "Studio on (everything)", pl: "Studio włączone (wszystko)", uk: "Studio увімкнено (усе)", ru: "Studio включён (всё)", es: "Studio encendido (todo)", pt: "Studio ligado (tudo)", de: "Studio an (alles)", fr: "Studio allumé (tout)" },
  x_ailv_motore: { it: "Solo il motore, con pagina web", en: "Engine only, with web page", pl: "Tylko silnik, ze stroną", uk: "Лише рушій, зі сторінкою", ru: "Только движок, со страницей", es: "Solo el motor, con página web", pt: "Só o motor, com página web", de: "Nur die Maschine, mit Webseite", fr: "Le moteur seul, avec page web" },
  x_ailv_api: { it: "Solo il motore, solo API", en: "Engine only, API only", pl: "Tylko silnik, tylko API", uk: "Лише рушій, лише API", ru: "Только движок, только API", es: "Solo el motor, solo API", pt: "Só o motor, só API", de: "Nur die Maschine, nur API", fr: "Le moteur seul, API seule" },
  x_aimode_on: { it: "AI-Mode On", en: "AI-Mode On", pl: "AI-Mode On", uk: "AI-Mode On", ru: "AI-Mode On", es: "AI-Mode On", pt: "AI-Mode On", de: "AI-Mode On", fr: "AI-Mode On" },
  x_aimode_off: { it: "AI-Mode Off", en: "AI-Mode Off", pl: "AI-Mode Off", uk: "AI-Mode Off", ru: "AI-Mode Off", es: "AI-Mode Off", pt: "AI-Mode Off", de: "AI-Mode Off", fr: "AI-Mode Off" },
  x_aimode_ask: { it: "Spengo il desktop della scheda? Si chiude tutto quello che c'e' aperto, senza salvare, e la memoria va al modello.",
                  en: "Shut the board's desktop down? Everything open closes without saving, and the memory goes to the model.",
                  pl: "Wyłączyć pulpit płyty? Wszystko otwarte zamknie się bez zapisywania, a pamięć trafi do modelu.",
                  uk: "Вимкнути стільницю плати? Усе відкрите закриється без збереження, а пам'ять піде моделі.",
                  ru: "Выключить рабочий стол платы? Всё открытое закроется без сохранения, а память уйдёт модели.",
                  es: "¿Apagar el escritorio de la placa? Todo lo abierto se cierra sin guardar y la memoria pasa al modelo.",
                  pt: "Desligar a área de trabalho da placa? Tudo o que está aberto fecha sem salvar e a memória vai para o modelo.",
                  de: "Den Desktop der Karte herunterfahren? Alles Offene schließt ohne Speichern, und der Speicher geht an das Modell.",
                  fr: "Éteindre le bureau de la carte ? Tout ce qui est ouvert se ferme sans enregistrer, et la mémoire va au modèle." },
  x_optai: { it: "Ottimizza per AI", en: "Optimize for AI", pl: "Zoptymalizuj pod SI", uk: "Оптимізувати для ШІ",
             ru: "Настроить под ИИ", es: "Optimizar para IA", pt: "Otimizar para IA", de: "Auf KI abstimmen",
             fr: "Optimiser pour l'IA" },
  x_keysaved: { it: "Chiave salvata", en: "Key saved", pl: "Zapisano klucz", uk: "Ключ збережено", ru: "Ключ сохранён", es: "Clave guardada", pt: "Chave salva", de: "Schlüssel gesichert",
                fr: "Clé enregistrée" },
  x_dlstart: { it: "Download avviato…", en: "Download started…", pl: "Rozpoczęto pobieranie…", uk: "Завантаження розпочато…",
               ru: "Загрузка начата…", es: "Descarga iniciada…", pt: "Download iniciado…", de: "Herunterladen begonnen…",
               fr: "Téléchargement lancé…" },
  x_nonet: { it: "Nessuna rete.", en: "No networks.", pl: "Brak sieci.", uk: "Немає мереж.", ru: "Сетей нет.", es: "No hay redes.", pt: "Nenhuma rede.", de: "Keine Netze.",
             fr: "Aucun réseau." },
  x_node: { it: "Nodo", en: "Node", pl: "Węzeł", uk: "Вузол", ru: "Узел", es: "Nodo", pt: "Nó", de: "Knoten", fr: "Nœud" },
  x_state: { it: "Stato", en: "Status", pl: "Stan", uk: "Стан", ru: "Состояние", es: "Estado", pt: "Estado", de: "Zustand", fr: "État" },
  x_nets: { it: "Reti", en: "Networks", pl: "Sieci", uk: "Мережі", ru: "Сети", es: "Redes", pt: "Redes", de: "Netze", fr: "Réseaux" },
  x_join: { it: "Entra", en: "Join", pl: "Dołącz", uk: "Приєднатися", ru: "Присоединиться", es: "Unirse", pt: "Entrar", de: "Beitreten", fr: "Rejoindre" },
  x_left: { it: "Uscito dalla rete", en: "Left network", pl: "Opuszczono sieć", uk: "Мережу покинуто",
            ru: "Сеть покинута", es: "Has salido de la red", pt: "Você saiu da rede", de: "Netz verlassen",
            fr: "Réseau quitté" },
  x_closed: { it: "Schede chiuse", en: "Closed cards", pl: "Zamknięte karty", uk: "Закриті картки",
              ru: "Закрытые карточки", es: "Fichas cerradas", pt: "Cartões fechados", de: "Geschlossene Karten",
              fr: "Cartes fermées" },
  // Keys that came from the LANG === "it" ? ... : ... ternaries, which were
  // text outside the dictionary and therefore NOT translatable into other
  // languages.
  ly_saved: { it: "Disposizione salvata", en: "Layout saved", pl: "Zapisano układ", uk: "Розташування збережено",
              ru: "Расположение сохранено", es: "Disposición guardada", pt: "Disposição salva", de: "Anordnung gesichert",
              fr: "Disposition enregistrée" },
  m_telem: { it: "Telemetria", en: "Telemetry", pl: "Telemetria", uk: "Телеметрія", ru: "Телеметрия", es: "Telemetría", pt: "Telemetria", de: "Messwerte", fr: "Télémétrie" },
  m_sys: { it: "Stato sistema", en: "System status", pl: "Stan systemu", uk: "Стан системи",
           ru: "Состояние системы", es: "Estado del sistema", pt: "Estado do sistema", de: "Zustand des Systems",
           fr: "État du système" },
  m_ctrl: { it: "Controlli", en: "Controls", pl: "Sterowanie", uk: "Керування", ru: "Управление", es: "Controles", pt: "Controles", de: "Steuerung", fr: "Commandes" },
  m_apps: { it: "App e pacchetti", en: "Apps & packages", pl: "Aplikacje i pakiety", uk: "Програми та пакунки",
            ru: "Программы и пакеты", es: "Aplicaciones y paquetes", pt: "Aplicativos e pacotes", de: "Anwendungen und Pakete",
            fr: "Applications et paquets" },
  m_launch: { it: "Avvio app", en: "Launcher", pl: "Uruchamianie aplikacji", uk: "Запуск програм", ru: "Запуск программ", es: "Lanzador", pt: "Lançador", de: "Starter", fr: "Lanceur" },
  m_term: { it: "Terminale", en: "Terminal", pl: "Terminal", uk: "Термінал", ru: "Терминал", es: "Terminal", pt: "Terminal", de: "Terminal", fr: "Terminal" },
  m_rules: { it: "Regole auto", en: "Auto rules", pl: "Reguły automatyczne", uk: "Автоматичні правила",
             ru: "Автоматические правила", es: "Reglas automáticas", pt: "Regras automáticas", de: "Automatische Regeln",
             fr: "Règles automatiques" },
  m_soon: { it: "Modulo attivo — interfaccia in arrivo.", en: "Module on — UI coming soon.", pl: "Moduł włączony — interfejs wkrótce.", uk: "Модуль увімкнено — інтерфейс незабаром.",
            ru: "Модуль включён — окно скоро появится.", es: "Módulo encendido — la interfaz llega pronto.", pt: "Módulo ligado — a interface chega em breve.", de: "Modul an — die Oberfläche kommt bald.",
            fr: "Module allumé — l'interface arrive bientôt." },
  w_move: { it: "Sposta", en: "Move", pl: "Przenieś", uk: "Перемістити", ru: "Переместить", es: "Mover", pt: "Mover", de: "Verschieben", fr: "Déplacer" },
  w_coll: { it: "Comprimi", en: "Collapse", pl: "Zwiń", uk: "Згорнути", ru: "Свернуть", es: "Plegar", pt: "Recolher", de: "Einklappen", fr: "Replier" },
  w_close: { it: "Chiudi", en: "Close", pl: "Zamknij", uk: "Закрити", ru: "Закрыть", es: "Cerrar", pt: "Fechar", de: "Schließen", fr: "Fermer" },
  ly_save: { it: "Salva disposizione", en: "Save layout", pl: "Zapisz układ", uk: "Зберегти розташування",
             ru: "Сохранить расположение", es: "Guardar la disposición", pt: "Salvar a disposição", de: "Anordnung sichern",
             fr: "Enregistrer la disposition" },
  ly_resetb: { it: "Ripristina disposizione", en: "Reset layout", pl: "Przywróć układ", uk: "Відновити розташування",
             ru: "Вернуть расположение", es: "Restablecer la disposición", pt: "Restaurar a disposição", de: "Anordnung zurücksetzen",
               fr: "Rétablir la disposition" },
  ly_reset: { it: "Ripristinare la disposizione predefinita?", en: "Reset to the default layout?", pl: "Przywrócić domyślny układ?", uk: "Відновити типове розташування?",
              ru: "Вернуть расположение по умолчанию?", es: "¿Volver a la disposición por defecto?", pt: "Voltar à disposição padrão?", de: "Auf die vorgegebene Anordnung zurücksetzen?",
              fr: "Rétablir la disposition par défaut ?" },
  login_sub: { it: "SkillFishOS · accedi con le credenziali di sistema", en: "SkillFishOS · sign in with your system credentials", pl: "SkillFishOS · zaloguj się danymi systemowymi", uk: "SkillFishOS · увійдіть за системними обліковими даними",
               ru: "SkillFishOS · войдите с системными учётными данными", es: "SkillFishOS · entra con tus credenciales del sistema", pt: "SkillFishOS · entre com as suas credenciais do sistema", de: "SkillFishOS · mit deinen Systemzugangsdaten anmelden",
               fr: "SkillFishOS · connectez-vous avec vos identifiants système" },
  user: { it: "Utente", en: "User", pl: "Użytkownik", uk: "Користувач", ru: "Пользователь", es: "Usuario", pt: "Usuário", de: "Benutzer", fr: "Utilisateur" }, pass: { it: "Password", en: "Password", pl: "Hasło", uk: "Пароль",
                                                                                  ru: "Пароль", es: "Contraseña", pt: "Senha", de: "Kennwort",
                                                                                                                                                    fr: "Mot de passe" },
  enter: { it: "Entra", en: "Sign in", pl: "Zaloguj się", uk: "Увійти", ru: "Войти", es: "Entrar", pt: "Entrar", de: "Anmelden", fr: "Se connecter" }, denied: { it: "accesso negato", en: "access denied", pl: "odmowa dostępu", uk: "доступ заборонено",
                                                                                    ru: "доступ запрещён", es: "acceso denegado", pt: "acesso negado", de: "Zugang verweigert",
                                                                                                                                             fr: "accès refusé" },
  logout: { it: "Esci", en: "Log out", pl: "Wyloguj", uk: "Вийти", ru: "Выйти", es: "Salir", pt: "Sair", de: "Abmelden", fr: "Se déconnecter" }, neterr: { it: "errore di rete", en: "network error", pl: "błąd sieci", uk: "помилка мережі",
                                                                               ru: "ошибка сети", es: "error de red", pt: "erro de rede", de: "Netzfehler",
                                                                                                                                     fr: "erreur réseau" },
  copied: { it: "Copiato", en: "Copied", pl: "Skopiowano", uk: "Скопійовано", ru: "Скопировано", es: "Copiado", pt: "Copiado", de: "Kopiert", fr: "Copié" }, done: { it: "fatto", en: "done", pl: "gotowe", uk: "готово",
                                                                                        ru: "готово", es: "hecho", pt: "pronto", de: "fertig",
                                                                                                                                                        fr: "terminé" },
  g_monitor: { it: "Monitoraggio", en: "Monitoring", pl: "Monitorowanie", uk: "Моніторинг", ru: "Наблюдение", es: "Vigilancia", pt: "Monitoramento", de: "Überwachung", fr: "Surveillance" }, g_control: { it: "Controllo", en: "Control", pl: "Sterowanie", uk: "Керування",
                                                                                                           ru: "Управление", es: "Control", pt: "Controle", de: "Steuerung",
                                                                                                                                                                                       fr: "Commande" },
  g_remote: { it: "Accesso remoto", en: "Remote access", pl: "Dostęp zdalny", uk: "Віддалений доступ", ru: "Доступ издалека", es: "Acceso remoto", pt: "Acesso remoto", de: "Fernzugriff",
              fr: "Accès à distance" }, g_ai: { it: "Intelligenza artificiale", en: "AI", pl: "SI", uk: "ШІ",
                                                                                                                 ru: "ИИ", es: "IA", pt: "IA", de: "KI",
                                                                                                                                                                                                     fr: "IA" },
  g_other: { it: "Altro", en: "Other", pl: "Inne", uk: "Інше", ru: "Прочее", es: "Otros", pt: "Outros", de: "Sonstiges", fr: "Autres" },
  // telemetry
  t_temp: { it: "Temperatura", en: "Temperature", pl: "Temperatura", uk: "Температура", ru: "Температура", es: "Temperatura", pt: "Temperatura", de: "Temperatur", fr: "Température" }, t_load: { it: "Carico", en: "Load", pl: "Obciążenie", uk: "Навантаження",
                                                                                                    ru: "Нагрузка", es: "Carga", pt: "Carga", de: "Last",
                                                                                                                                                                               fr: "Charge" },
  t_freq: { it: "Frequenza", en: "Frequency", pl: "Częstotliwość", uk: "Частота", ru: "Частота", es: "Frecuencia", pt: "Frequência", de: "Takt", fr: "Fréquence" }, t_pow: { it: "Potenza", en: "Power", pl: "Moc", uk: "Потужність",
                                                                                             ru: "Мощность", es: "Potencia", pt: "Potência", de: "Leistungsaufnahme",
                                                                                                                                                            fr: "Puissance" },
  t_amp: { it: "Corrente", en: "Current draw", pl: "Pobór prądu", uk: "Струм", ru: "Ток", es: "Corriente", pt: "Corrente", de: "Strom", fr: "Courant" },
  t_vin: { it: "Ingresso 12 V", en: "12 V input", pl: "Wejście 12 V", uk: "Вхід 12 В", ru: "Вход 12 В", es: "Entrada de 12 V", pt: "Entrada de 12 V", de: "12-V-Eingang", fr: "Entrée 12 V" },
  t_volt: { it: "Voltaggio", en: "Voltage", pl: "Napięcie", uk: "Напруга", ru: "Напряжение", es: "Voltaje", pt: "Tensão", de: "Spannung", fr: "Tension" }, t_fan: { it: "Ventola", en: "Fan", pl: "Wentylator", uk: "Вентилятор",
                                                                                      ru: "Вентилятор", es: "Ventilador", pt: "Ventoinha", de: "Lüfter",
                                                                                                                                                     fr: "Ventilateur" }, live: { it: "live", en: "live", pl: "na żywo", uk: "наживо",
                                                                                                                                                              ru: "вживую", es: "en vivo", pt: "ao vivo", de: "live",
                                                                                                                                                                   fr: "en direct" },
  t_percore: { it: "Frequenza per core/thread", en: "Per core/thread frequency", pl: "Częstotliwość na rdzeń/wątek", uk: "Частота на ядро/потік",
               ru: "Частота на ядро/поток", es: "Frecuencia por núcleo/hilo", pt: "Frequência por núcleo/thread", de: "Takt je Kern/Thread",
               fr: "Fréquence par cœur/fil" },
  c_off: { it: "off", en: "off", pl: "wył.", uk: "вимк.", ru: "выкл.", es: "apag.", pt: "deslig.", de: "aus", fr: "éteint" }, c_avg: { it: "med", en: "avg", pl: "śr.", uk: "сер.", ru: "сред.", es: "med.", pt: "méd.", de: "Mittel",
                                                                                                                         fr: "moy" }, c_online: { it: "attivi", en: "online", pl: "aktywne", uk: "активні",
                                                                                                                                ru: "активны", es: "activos", pt: "ativos", de: "aktiv",
                                                                                                                                                                                                                                       fr: "actifs" },
  // status
  s_you: { it: "Sei connesso a", en: "Connected to", pl: "Połączono z", uk: "З'єднано з",
           ru: "Вы подключены к", es: "Estás conectado a", pt: "Você está conectado a", de: "Du bist verbunden mit",
           fr: "Vous êtes connecté à" }, s_host: { it: "Host", en: "Host", pl: "Host", uk: "Вузол",
                                                                                                      ru: "Узел", es: "Equipo", pt: "Máquina", de: "Rechner",
                                                                                                                                 fr: "Machine" },
  s_ip: { it: "IP (rotta)", en: "IP (route)", pl: "IP (trasa)", uk: "IP (маршрут)", ru: "IP (маршрут)", es: "IP (ruta)", pt: "IP (rota)", de: "IP (Route)", fr: "IP (route)" }, s_kernel: { it: "Kernel", en: "Kernel", pl: "Jądro", uk: "Ядро",
                                                                                                  ru: "Ядро", es: "Núcleo", pt: "Kernel", de: "Kernel",
                                                                                                                                                                          fr: "Noyau" },
  s_up: { it: "Uptime", en: "Uptime", pl: "Czas działania", uk: "Час роботи", ru: "Время работы", es: "Tiempo encendido", pt: "Tempo ligado", de: "Laufzeit", fr: "Temps de fonctionnement" }, s_cu: { it: "CU attive", en: "Active CUs", pl: "Aktywne CU", uk: "Активні CU",
                                                                                        ru: "Активные CU", es: "CU activas", pt: "CU ativas", de: "Aktive CU",
                                                                                                                                                                        fr: "CU actives" }, s_ram: { it: "RAM", en: "RAM", pl: "RAM", uk: "RAM",
                                                                                                                                                                          ru: "ОЗУ", es: "RAM", pt: "RAM", de: "RAM",
                                                                                                                                                                          fr: "Mémoire" },
  s_frz_none: { it: "nessuno", en: "none", pl: "brak", uk: "немає", ru: "нет", es: "ninguno", pt: "nenhum", de: "keine", fr: "aucun" },
  s_frz_last: { it: "ultimo il", en: "last on", pl: "ostatnie", uk: "останнє", ru: "последнее", es: "el último", pt: "o último", de: "zuletzt am", fr: "le dernier" },
  s_disk: { it: "Disco /", en: "Disk /", pl: "Dysk /", uk: "Диск /", ru: "Диск /", es: "Disco /", pt: "Disco /", de: "Platte /", fr: "Disque /" }, s_frz: { it: "Freeze rilevati", en: "Freezes detected", pl: "Wykryte zawieszenia", uk: "Виявлені зависання",
                                                                                ru: "Замечено зависаний", es: "Cuelgues detectados", pt: "Travamentos detectados", de: "Erkannte Einfrierer",
                                                                                                                                            fr: "Blocages détectés" },
  // tuner
  c_preset: { it: "Preset", en: "Presets", pl: "Profile", uk: "Профілі", ru: "Наборы", es: "Perfiles", pt: "Perfis", de: "Vorgaben", fr: "Profils" }, c_gov: { it: "Governor GPU", en: "GPU governor", pl: "Regulator GPU", uk: "Регулятор ГП",
                                                                                    ru: "Регулятор видеоядра", es: "Gobernador de la GPU", pt: "Governador da GPU", de: "Governor der GPU",
                                                                                                                                                fr: "Gouverneur du GPU" },
  c_bal: { it: "Bilanciato", en: "Balanced", pl: "Zrównoważony", uk: "Збалансований", ru: "Уравновешенный", es: "Equilibrado", pt: "Equilibrado", de: "Ausgewogen", fr: "Équilibré" }, c_perf: { it: "Performance", en: "Performance", pl: "Wydajność", uk: "Продуктивність",
                                                                                                  ru: "Производительность", es: "Rendimiento", pt: "Desempenho", de: "Leistung",
                                                                                                                                                                                fr: "Performance" },
  c_fan: { it: "Ventola", en: "Fan", pl: "Wentylator", uk: "Вентилятор", ru: "Вентилятор", es: "Ventilador", pt: "Ventoinha", de: "Lüfter", fr: "Ventilateur" }, c_auto: { it: "Auto", en: "Auto", pl: "Auto", uk: "Авто", ru: "Авто", es: "Auto", pt: "Auto", de: "Auto",
                                                                                                                                                        fr: "Auto" }, c_man: { it: "Manuale", en: "Manual", pl: "Ręcznie", uk: "Вручну",
                                                                                                                                                ru: "Вручную", es: "Manual", pt: "Manual", de: "Von Hand",
                                                                                                                                                                                                                                                                   fr: "À la main" },
  c_applied: { it: "Preset {x} applicato", en: "Preset {x} applied", pl: "Zastosowano profil {x}", uk: "Застосовано профіль {x}",
               ru: "Набор {x} применён", es: "Perfil {x} aplicado", pt: "Perfil {x} aplicado", de: "Vorgabe {x} angewendet",
               fr: "Profil {x} appliqué" },
  c_full: { it: "Apri Tuner completo", en: "Open full Tuner", pl: "Otwórz pełny Tuner", uk: "Відкрити повний Tuner",
            ru: "Открыть полный Tuner", es: "Abrir el Tuner completo", pt: "Abrir o Tuner completo", de: "Den vollen Tuner öffnen",
            fr: "Ouvrir le Tuner complet" },
  // hub
  h_open: { it: "Apri Hub", en: "Open Hub", pl: "Otwórz Hub", uk: "Відкрити Hub", ru: "Открыть Hub", es: "Abrir el Hub", pt: "Abrir o Hub", de: "Hub öffnen", fr: "Ouvrir le Hub" }, h_updates: { it: "aggiornamenti", en: "updates", pl: "aktualizacji", uk: "оновлень",
                                                                                                 ru: "обновлений", es: "actualizaciones", pt: "atualizações", de: "Aktualisierungen",
                                                                                                                                                                             fr: "mises à jour" },
  // power
  p_reboot: { it: "Riavvia", en: "Reboot", pl: "Uruchom ponownie", uk: "Перезавантажити", ru: "Перезагрузить", es: "Reiniciar", pt: "Reiniciar", de: "Neu starten", fr: "Redémarrer" }, p_off: { it: "Spegni", en: "Shut down", pl: "Wyłącz", uk: "Вимкнути",
                                                                                                     ru: "Выключить", es: "Apagar", pt: "Desligar", de: "Herunterfahren",
                                                                                                                                                                               fr: "Éteindre" },
  p_conf: { it: "Richiede conferma.", en: "Asks for confirmation.", pl: "Poprosi o potwierdzenie.", uk: "Запитає підтвердження.",
            ru: "Спросит подтверждение.", es: "Pide confirmación.", pt: "Pede confirmação.", de: "Fragt nach einer Bestätigung.",
            fr: "Demande une confirmation." },
  p_qreb: { it: "Riavviare la BC-250?", en: "Reboot the BC-250?", pl: "Uruchomić ponownie BC-250?", uk: "Перезавантажити BC-250?",
            ru: "Перезагрузить BC-250?", es: "¿Reiniciar la BC-250?", pt: "Reiniciar a BC-250?", de: "Die BC-250 neu starten?",
            fr: "Redémarrer la BC-250 ?" }, p_qoff: { it: "Spegnere la BC-250?", en: "Shut down the BC-250?", pl: "Wyłączyć BC-250?", uk: "Вимкнути BC-250?",
                                                                                                                                               ru: "Выключить BC-250?", es: "¿Apagar la BC-250?", pt: "Desligar a BC-250?", de: "Die BC-250 herunterfahren?",
                                                                                                                                            fr: "Éteindre la BC-250 ?" },
  p_rebing: { it: "Riavvio…", en: "Rebooting…", pl: "Ponowne uruchamianie…", uk: "Перезавантаження…", ru: "Перезагрузка…", es: "Reiniciando…", pt: "Reiniciando…", de: "Wird neu gestartet…",
              fr: "Redémarrage…" }, p_offing: { it: "Spegnimento…", en: "Shutting down…", pl: "Wyłączanie…", uk: "Вимкнення…",
                                                                                                                    ru: "Выключение…", es: "Apagando…", pt: "Desligando…", de: "Wird heruntergefahren…",
                                                                                                                                                                                                            fr: "Extinction…" },
  // logs / launcher / rec
  l_refresh: { it: "aggiorna", en: "refresh", pl: "odśwież", uk: "оновити", ru: "обновить", es: "actualizar", pt: "atualizar", de: "auffrischen", fr: "actualiser" }, empty: { it: "(vuoto)", en: "(empty)", pl: "(pusto)", uk: "(порожньо)",
                                                                                       ru: "(пусто)", es: "(vacío)", pt: "(vazio)", de: "(leer)",
                                                                                                                                                             fr: "(vide)" },
  la_hint: { it: "Si apre sullo schermo della scheda.", en: "Opens on the board's screen.", pl: "Otwiera się na ekranie płyty.", uk: "Відкриється на екрані плати.",
             ru: "Откроется на экране самой платы.", es: "Se abre en la pantalla de la placa.", pt: "Abre na tela da placa.", de: "Öffnet sich auf dem Bildschirm der Platine.",
             fr: "S'ouvre sur l'écran de la carte." },
  la_started: { it: "Avviato: {x}", en: "Launched: {x}", pl: "Uruchomiono: {x}", uk: "Запущено: {x}", ru: "Запущено: {x}", es: "Lanzado: {x}", pt: "Iniciado: {x}", de: "Gestartet: {x}",
                fr: "Lancé : {x}" },
  r_none: { it: "Nessuna registrazione.", en: "No recordings.", pl: "Brak nagrań.", uk: "Немає записів.",
            ru: "Записей нет.", es: "No hay grabaciones.", pt: "Nenhuma gravação.", de: "Keine Aufzeichnungen.",
            fr: "Aucun enregistrement." }, r_saved: { it: "Registrazione salvata", en: "Recording saved", pl: "Nagranie zapisane", uk: "Запис збережено",
                                                                                                                       ru: "Запись сохранена", es: "Grabación guardada", pt: "Gravação salva", de: "Aufzeichnung gesichert",
                                                                                                                              fr: "Enregistrement conservé" },
  r_started: { it: "Registrazione avviata", en: "Recording started", pl: "Rozpoczęto nagrywanie", uk: "Запис розпочато",
               ru: "Запись начата", es: "Grabación iniciada", pt: "Gravação iniciada", de: "Aufzeichnung begonnen",
               fr: "Enregistrement lancé" },
  // kvm / terminal
  k_open: { it: "▶ Apri desktop remoto", en: "▶ Open remote desktop", pl: "▶ Otwórz zdalny pulpit", uk: "▶ Відкрити віддалений робочий стіл",
            ru: "▶ Открыть удалённый рабочий стол", es: "▶ Abrir el escritorio remoto", pt: "▶ Abrir a área de trabalho remota", de: "▶ Entfernte Arbeitsfläche öffnen",
            fr: "▶ Ouvrir le bureau à distance" },
  k_hint: { it: "Schermo, tastiera e mouse della scheda — stessa sessione, nessuna password in più.", en: "Screen, keyboard and mouse of the board — same session, no extra password.", pl: "Ekran, klawiatura i mysz płyty — ta sama sesja, bez dodatkowego hasła.", uk: "Екран, клавіатура і миша плати — та сама сесія, без додаткового пароля.",
            ru: "Экран, клавиатура и мышь платы — тот же сеанс, без лишнего пароля.", es: "Pantalla, teclado y ratón de la placa — la misma sesión, sin otra contraseña.", pt: "Tela, teclado e mouse da placa — a mesma sessão, sem outra senha.", de: "Bildschirm, Tastatur und Maus der Platine — dieselbe Sitzung, ohne weiteres Kennwort.",
            fr: "Écran, clavier et souris de la carte — la même session, sans mot de passe en plus." },
  k_ready: { it: "Desktop pronto", en: "Desktop ready", pl: "Pulpit gotowy", uk: "Робочий стіл готовий",
             ru: "Рабочий стол готов", es: "Escritorio listo", pt: "Área de trabalho pronta", de: "Arbeitsfläche bereit",
             fr: "Bureau prêt" }, k_vncpw: { it: "Aperto. Password VNC (se richiesta): ", en: "Opened. VNC password (if asked): ", pl: "Otwarto. Hasło VNC (jeśli zapyta): ", uk: "Відкрито. Пароль VNC (якщо запитає): ",
                                                                                                                      ru: "Открыто. Пароль VNC (если спросит): ", es: "Abierto. Contraseña VNC (si la pide): ", pt: "Aberto. Senha do VNC (se pedir): ", de: "Geöffnet. VNC-Kennwort (falls gefragt): ",
                                                                                                                                       fr: "Ouvert. Mot de passe VNC (s'il est demandé) : " },
  term_open: { it: "▶ Apri terminale", en: "▶ Open terminal", pl: "▶ Otwórz terminal", uk: "▶ Відкрити термінал",
               ru: "▶ Открыть терминал", es: "▶ Abrir la terminal", pt: "▶ Abrir o terminal", de: "▶ Terminal öffnen",
               fr: "▶ Ouvrir le terminal" },
  term_hint: { it: "Shell della scheda — stessa sessione, nessuna password in più.", en: "Board shell — same session, no extra password.", pl: "Powłoka płyty — ta sama sesja, bez dodatkowego hasła.", uk: "Оболонка плати — та сама сесія, без додаткового пароля.",
               ru: "Оболочка платы — тот же сеанс, без лишнего пароля.", es: "Consola de la placa — la misma sesión, sin otra contraseña.", pt: "Console da placa — a mesma sessão, sem outra senha.", de: "Eingabeaufforderung der Platine — dieselbe Sitzung, ohne weiteres Kennwort.",
               fr: "Ligne de commande de la carte — la même session, sans mot de passe en plus." },
  // ai
  ai_engine: { it: "Motore", en: "Engine", pl: "Silnik", uk: "Рушій", ru: "Движок", es: "Motor", pt: "Motor", de: "Motor", fr: "Moteur" }, ai_on: { it: "● acceso", en: "● on", pl: "● wł.", uk: "● увімк.",
                                                                                 ru: "● включён", es: "● encendido", pt: "● ligado", de: "● an",
                                                                                                                                      fr: "● allumé" }, ai_off: { it: "○ spento", en: "○ off", pl: "○ wył.", uk: "○ вимк.",
                                                                                                                                                      ru: "○ выключен", es: "○ apagado", pt: "○ desligado", de: "○ aus",
                                                                                                                                                             fr: "○ éteint" },
  ai_start: { it: "▶ Accendi AI", en: "▶ Turn on AI", pl: "▶ Włącz SI", uk: "▶ Увімкнути ШІ", ru: "▶ Включить ИИ", es: "▶ Encender la IA", pt: "▶ Ligar a IA", de: "▶ KI einschalten",
              fr: "▶ Allumer l'IA" }, ai_stop: { it: "■ Spegni AI", en: "■ Turn off AI", pl: "■ Wyłącz SI", uk: "■ Вимкнути ШІ",
                                                                                                           ru: "■ Выключить ИИ", es: "■ Apagar la IA", pt: "■ Desligar a IA", de: "■ KI ausschalten",
                                                                                                                                                                                                    fr: "■ Éteindre l'IA" },
  ai_open: { it: "Apri l’interfaccia ↗", en: "Open the UI ↗", pl: "Otwórz interfejs ↗", uk: "Відкрити інтерфейс ↗",
             ru: "Открыть окно ↗", es: "Abrir la interfaz ↗", pt: "Abrir a interface ↗", de: "Die Oberfläche öffnen ↗",
             fr: "Ouvrir l'interface ↗" }, ai_ready: { it: "● pronto", en: "● ready", pl: "● gotowy", uk: "● готово",
                                                                                                                                  ru: "● готово", es: "● listo", pt: "● pronto", de: "● bereit",
                                                                                                                                      fr: "● prêt" },
  ai_hint: { it: "Lo stack gira sulla GPU: spegnilo quando giochi.", en: "The stack runs on the GPU: turn it off when gaming.", pl: "Silnik działa na GPU: wyłącz go przed graniem.", uk: "Рушій працює на ГП: вимкніть його перед грою.",
             ru: "Движок работает на видеоядре: выключайте его перед игрой.", es: "El motor corre en la GPU: apágalo cuando vayas a jugar.", pt: "O motor roda na GPU: desligue-o quando for jogar.", de: "Der Motor läuft auf der GPU: schalte ihn zum Spielen aus.",
             fr: "Le moteur tourne sur le GPU : éteignez-le avant de jouer." },
  ai_starting: { it: "Avvio AI… (può richiedere un minuto)", en: "Starting AI… (may take a minute)", pl: "Uruchamianie SI… (może potrwać minutę)", uk: "Запуск ШІ… (може зайняти хвилину)",
                 ru: "Запуск ИИ… (может занять минуту)", es: "Arrancando la IA… (puede tardar un minuto)", pt: "Iniciando a IA… (pode levar um minuto)", de: "KI wird gestartet… (kann eine Minute dauern)",
                 fr: "Démarrage de l'IA… (cela peut prendre une minute)" }, ai_stopping: { it: "Spengo AI", en: "Stopping AI", pl: "Zatrzymywanie SI", uk: "Зупинка ШІ",
                                                                                                                                                                                                             ru: "Выключаю ИИ", es: "Apagando la IA", pt: "Desligando a IA", de: "KI wird ausgeschaltet",
                                                                                                                                                                                                                              fr: "Extinction de l'IA" },
  // wol
  w_wol: { it: "Wake-on-LAN", en: "Wake-on-LAN", pl: "Wake-on-LAN", uk: "Wake-on-LAN", ru: "Wake-on-LAN", es: "Wake-on-LAN", pt: "Wake-on-LAN", de: "Wake-on-LAN", fr: "Wake-on-LAN" }, w_en: { it: "● abilitato", en: "● enabled", pl: "● włączone", uk: "● увімкнено",
                                                                                                 ru: "● включено", es: "● activado", pt: "● ativado", de: "● eingeschaltet",
                                                                                                                                                                             fr: "● activé" }, w_dis: { it: "○ disabilitato", en: "○ disabled", pl: "○ wyłączone", uk: "○ вимкнено",
                                                                                                                                                                                     ru: "○ выключено", es: "○ desactivado", pt: "○ desativado", de: "○ ausgeschaltet",
                                                                                                                                                                                        fr: "○ désactivé" },
  w_enbtn: { it: "Abilita WoL", en: "Enable WoL", pl: "Włącz WoL", uk: "Увімкнути WoL", ru: "Включить WoL", es: "Activar WoL", pt: "Ativar o WoL", de: "WoL einschalten",
             fr: "Activer le WoL" }, w_disbtn: { it: "Disabilita WoL", en: "Disable WoL", pl: "Wyłącz WoL", uk: "Вимкнути WoL",
                                                                                                      ru: "Выключить WoL", es: "Desactivar WoL", pt: "Desativar o WoL", de: "WoL ausschalten",
                                                                                                                                                                                        fr: "Désactiver le WoL" },
  w_wake: { it: "Sveglia un altro dispositivo", en: "Wake another device", pl: "Obudź inne urządzenie", uk: "Розбудити інший пристрій",
            ru: "Разбудить другое устройство", es: "Despertar otro dispositivo", pt: "Acordar outro dispositivo", de: "Ein anderes Gerät aufwecken",
            fr: "Réveiller un autre appareil" }, w_send: { it: "Invia", en: "Send", pl: "Wyślij", uk: "Надіслати",
                                                                                                                                                    ru: "Отправить", es: "Enviar", pt: "Enviar", de: "Senden",
                                                                                                                                                                 fr: "Envoyer" }, w_sent: { it: "Magic packet inviato", en: "Magic packet sent", pl: "Wysłano magic packet", uk: "Magic packet надіслано",
                                                                                                                                                                                                                        ru: "Magic packet отправлен", es: "Magic packet enviado", pt: "Magic packet enviado", de: "Magic Packet gesendet",
                                                                                                                                                                                                                           fr: "Magic packet envoyé" },
  w_sched: { it: "Programma spegnimento/riavvio", en: "Schedule power off/reboot", pl: "Zaplanuj wyłączenie/restart", uk: "Запланувати вимкнення/перезавантаження",
             ru: "Запланировать выключение или перезагрузку", es: "Programar apagado o reinicio", pt: "Agendar desligamento ou reinício", de: "Herunterfahren oder Neustart planen",
             fr: "Programmer l'extinction ou le redémarrage" }, w_cancel: { it: "Annulla", en: "Cancel", pl: "Anuluj", uk: "Скасувати",
                                                                                                                                                                                  ru: "Отменить", es: "Cancelar", pt: "Cancelar", de: "Abbrechen",
                                                                                                                                                                                                   fr: "Annuler" },
  w_qreb: { it: "Riavviare tra {x} min?", en: "Reboot in {x} min?", pl: "Uruchomić ponownie za {x} min?", uk: "Перезавантажити через {x} хв?",
            ru: "Перезагрузить через {x} мин?", es: "¿Reiniciar dentro de {x} min?", pt: "Reiniciar daqui a {x} min?", de: "In {x} Min. neu starten?",
            fr: "Redémarrer dans {x} min ?" }, w_qoff: { it: "Spegnere tra {x} min?", en: "Shut down in {x} min?", pl: "Wyłączyć za {x} min?", uk: "Вимкнути через {x} хв?",
                                                                                                                                                           ru: "Выключить через {x} мин?", es: "¿Apagar dentro de {x} min?", pt: "Desligar daqui a {x} min?", de: "In {x} Min. herunterfahren?",
                                                                                                                                                                   fr: "Éteindre dans {x} min ?" },
  w_updated: { it: "WoL aggiornato", en: "WoL updated", pl: "Zaktualizowano WoL", uk: "WoL оновлено", ru: "WoL обновлён", es: "WoL actualizado", pt: "WoL atualizado", de: "WoL aktualisiert",
               fr: "WoL mis à jour" }, w_rsched: { it: "Riavvio programmato", en: "Reboot scheduled", pl: "Zaplanowano ponowne uruchomienie", uk: "Перезавантаження заплановано",
                                                                                                                    ru: "Перезагрузка запланирована", es: "Reinicio programado", pt: "Reinício agendado", de: "Neustart geplant",
                                                                                                                                                                                                             fr: "Redémarrage programmé" }, w_osched: { it: "Spegnimento programmato", en: "Shutdown scheduled", pl: "Zaplanowano wyłączenie", uk: "Вимкнення заплановано",
                                                                                                                                                                                                                                                                 ru: "Выключение запланировано", es: "Apagado programado", pt: "Desligamento agendado", de: "Herunterfahren geplant",
                                                                                                                                                                                                                                                fr: "Extinction programmée" }, w_canc: { it: "Programmazione annullata", en: "Schedule cancelled", pl: "Anulowano plan", uk: "Планування скасовано",
                                                                                                                                                                                                                                                                                                                                                                                                 ru: "Расписание отменено", es: "Programación cancelada", pt: "Agendamento cancelado", de: "Planung abgebrochen",
                                                                                                                                                                                                                                                                                                                                                                                                  fr: "Programmation annulée" },
  // rules
  ru_throttle: { it: "Auto-throttle a Stock se troppo caldo", en: "Auto-throttle to Stock when too hot", pl: "Automatycznie na Stock przy przegrzaniu", uk: "Автоматично на Stock при перегріві",
                 ru: "Само возвращаться на Stock при перегреве", es: "Bajar solo a Stock si se calienta demasiado", pt: "Voltar sozinho para Stock se esquentar demais", de: "Bei zu viel Wärme von selbst auf Stock zurückgehen",
                 fr: "Revenir tout seul sur Stock s'il fait trop chaud" },
  ru_thresh: { it: "Soglia", en: "Threshold", pl: "Próg", uk: "Поріг", ru: "Порог", es: "Umbral", pt: "Limite", de: "Schwelle", fr: "Seuil" }, ru_last: { it: "Ultima azione", en: "Last action", pl: "Ostatnia akcja", uk: "Остання дія",
                                                                                    ru: "Последнее действие", es: "Última acción", pt: "Última ação", de: "Letzte Aktion",
                                                                                                                                             fr: "Dernière action" },
  ru_on: { it: "● attivo", en: "● on", pl: "● wł.", uk: "● увімк.", ru: "● включено", es: "● activa", pt: "● ativa", de: "● an", fr: "● active" }, ru_off: { it: "○ spento", en: "○ off", pl: "○ wył.", uk: "○ вимк.",
                                                                                ru: "○ выключено", es: "○ apagada", pt: "○ desligada", de: "○ aus",
                                                                                                                                             fr: "○ éteinte" }, ru_enable: { it: "Attiva", en: "Enable", pl: "Włącz", uk: "Увімкнути",
                                                                                                                                                         ru: "Включить", es: "Activar", pt: "Ativar", de: "Einschalten",
                                                                                                                                                                   fr: "Activer" }, ru_disable: { it: "Disattiva", en: "Disable", pl: "Wyłącz", uk: "Вимкнути",
                                                                                                                                                                                                                                   ru: "Выключить", es: "Desactivar", pt: "Desativar", de: "Ausschalten",
                                                                                                                                                                                                                                         fr: "Désactiver" },
  ru_set: { it: "Imposta", en: "Set", pl: "Ustaw", uk: "Встановити", ru: "Задать", es: "Fijar", pt: "Definir", de: "Setzen", fr: "Régler" }, ru_updated: { it: "Regola aggiornata", en: "Rule updated", pl: "Zaktualizowano regułę", uk: "Правило оновлено",
                                                                                     ru: "Правило обновлено", es: "Regla actualizada", pt: "Regra atualizada", de: "Regel aktualisiert",
                                                                                                                                             fr: "Règle mise à jour" }, ru_setdone: { it: "Soglia impostata", en: "Threshold set", pl: "Ustawiono próg", uk: "Поріг встановлено",
                                                                                                                                                                                                       ru: "Порог задан", es: "Umbral fijado", pt: "Limite definido", de: "Schwelle gesetzt",
                                                                                                                                                                                                         fr: "Seuil réglé" },
  ru_frame: { it: "Ultimo fotogramma dello schermo", en: "Last screen frame", pl: "Ostatnia klatka ekranu", uk: "Останній кадр екрана",
              ru: "Последний кадр экрана", es: "Último fotograma de la pantalla", pt: "Último quadro da tela", de: "Letztes Bild des Bildschirms",
              fr: "Dernière image de l'écran" }, ru_noframe: { it: "Nessun fotogramma ancora (attiva il modulo e attendi ~20s).", en: "No frame yet (enable the module and wait ~20s).", pl: "Brak klatki (włącz moduł i poczekaj ~20 s).", uk: "Кадру ще немає (увімкніть модуль і зачекайте ~20 с).",
                                                                                                                                                        ru: "Кадра ещё нет (включите модуль и подождите ~20 с).", es: "Aún no hay fotograma (activa el módulo y espera ~20 s).", pt: "Ainda não há quadro (ative o módulo e espere ~20 s).", de: "Noch kein Bild (schalte das Modul ein und warte ~20 s).",
                                                                                                                                                                   fr: "Pas encore d'image (activez le module et attendez ~20 s)." },
  // aiops
  ao_q: { it: "Domanda (opzionale): perché si è bloccata?", en: "Question (optional): why did it freeze?", pl: "Pytanie (opcjonalnie): dlaczego się zawiesiło?", uk: "Питання (необов'язково): чому воно зависло?",
          ru: "Вопрос (необязательно): почему оно зависло?", es: "Pregunta (opcional): ¿por qué se colgó?", pt: "Pergunta (opcional): por que travou?", de: "Frage (wahlweise): warum ist es eingefroren?",
          fr: "Question (facultatif) : pourquoi s'est-il bloqué ?" },
  ao_btn: { it: "Diagnostica", en: "Diagnose", pl: "Diagnozuj", uk: "Діагностувати", ru: "Разобраться", es: "Diagnosticar", pt: "Diagnosticar", de: "Untersuchen", fr: "Diagnostiquer" }, ao_running: { it: "Analisi in corso col modello locale… (può richiedere un minuto)", en: "Analyzing with the local model… (may take a minute)", pl: "Analiza modelem lokalnym… (może potrwać minutę)", uk: "Аналіз локальною моделлю… (може зайняти хвилину)",
                                                                                                     ru: "Разбор локальной моделью… (может занять минуту)", es: "Analizando con el modelo local… (puede tardar un minuto)", pt: "Analisando com o modelo local… (pode levar um minuto)", de: "Wird mit dem örtlichen Modell untersucht… (kann eine Minute dauern)",
                                                                                                                                                                                   fr: "Analyse avec le modèle local… (cela peut prendre une minute)" },
  ao_hint: { it: "Il modello locale legge log e telemetria e spiega cosa succede. Richiede il motore AI acceso.", en: "The local model reads logs and telemetry and explains what's going on. Needs the AI engine on.", pl: "Model lokalny czyta logi i telemetrię i wyjaśnia, co się dzieje. Wymaga włączonego silnika SI.", uk: "Локальна модель читає журнали й телеметрію і пояснює, що відбувається. Потрібен увімкнений рушій ШІ.",
             ru: "Локальная модель читает журналы и телеметрию и объясняет, что происходит. Нужен включённый движок ИИ.", es: "El modelo local lee los registros y la telemetría y explica qué pasa. Hace falta el motor de IA encendido.", pt: "O modelo local lê os registros e a telemetria e explica o que está acontecendo. Precisa do motor de IA ligado.", de: "Das örtliche Modell liest Protokolle und Messwerte und erklärt, was los ist. Der KI-Motor muss an sein.",
             fr: "Le modèle local lit les journaux et la télémétrie et explique ce qui se passe. Le moteur d'IA doit être allumé." },
  ao_none: { it: "(nessuna risposta)", en: "(no answer)", pl: "(brak odpowiedzi)", uk: "(немає відповіді)",
             ru: "(нет ответа)", es: "(sin respuesta)", pt: "(sem resposta)", de: "(keine Antwort)",
             fr: "(aucune réponse)" }, err: { it: "Errore: ", en: "Error: ", pl: "Błąd: ", uk: "Помилка: ",
                                                                                                                     ru: "Ошибка: ", es: "Error: ", pt: "Erro: ", de: "Fehler: ",
                                                                                                              fr: "Erreur : " },
};
function T(k, vars) {
  let s = STR[k] ? STR[k][LANG] || STR[k].en : sfT(k);     // the other pages have words of their own
  if (vars) for (const v in vars) s = s.replace("{" + v + "}", vars[v]);
  return s;
}

// ⚠️ The number alone cannot be interpreted. With the date next to it the line
// files itself: whoever reads «4 · ultimo il 30/07/2026» understands at once it
// is old history, and whoever reads «2 · ultimo oggi» knows to take a look.
function frzTesto(s){
  const n = s.freezes || 0;
  if (!n) return T("s_frz_none");
  const q = s.freeze_last ? new Date(s.freeze_last) : null;
  if (!q || isNaN(q)) return String(n);
  return n + " · " + T("s_frz_last") + " " + q.toLocaleDateString();
}

function toast(msg, ok = true) {
  let t = $("#toast");
  if (!t) { t = document.createElement("div"); t.id = "toast"; document.body.appendChild(t); }
  t.textContent = msg; t.style.cssText =
    "position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:99;padding:10px 18px;border-radius:10px;" +
    "max-width:min(92vw,46rem);font-weight:600;font-size:.9rem;color:var(--on-gold);background:" + (ok ? "var(--gold)" : "var(--warn)") +
    ";box-shadow:0 8px 24px rgba(0,0,0,.5);opacity:1;transition:opacity .4s";
  clearTimeout(toast._t); toast._t = setTimeout(() => { t.style.opacity = "0"; }, ok ? 2200 : 6000);
}
async function action(p, body, okmsg) {
  const j = await SF.ask(p, body || {});
  const ok = j.ok !== false && !j.error;
  // okmsg may look at the answer before choosing its words
  toast(ok ? ((typeof okmsg === "function" ? okmsg(j) : okmsg) || T("done")) : (j.error || j.errore || T("err").trim()), ok);
  return j;
}
const esc = SF.esc;
// centered modal with an embedded web app (same-origin via the dashboard proxy)
// `mid` is the card the page was opened from: what was changed in there shows in the card
// as soon as the page is closed.
function openFrame(title, url, mid) {
  let m = $("#frame");
  if (!m) {
    m = document.createElement("div"); m.id = "frame";
    m.innerHTML = '<div class="fr-box"><div class="fr-bar"><span class="fr-title"></span><span class="fr-sp"></span><button class="fr-btn" id="fr-pop" title="' + esc(sfC("New tab")) + '">⤢</button><button class="fr-btn" id="fr-x">✕</button></div><iframe class="fr-if" allow="clipboard-read; clipboard-write"></iframe></div>';
    document.body.appendChild(m);
    const close = () => { m.style.display = "none"; $(".fr-if", m).src = "about:blank"; redraw(m.dataset.mid); };
    $("#fr-x", m).onclick = close;
    $("#fr-pop", m).onclick = () => window.open($(".fr-if", m).dataset.url, "_blank");
    m.addEventListener("click", e => { if (e.target === m) close(); });
    document.addEventListener("keydown", e => { if (e.key === "Escape" && m.style.display === "flex") close(); });
  }
  $(".fr-title", m).textContent = title;
  const f = $(".fr-if", m);
  // the scroll bars of a page that is not ours follow the theme too
  f.onload = () => { try { f.contentDocument.documentElement.style.colorScheme = getComputedStyle(document.documentElement).colorScheme; } catch (e) { /* not reachable: as it is */ } };
  f.dataset.url = url; f.src = url; m.dataset.mid = mid || ""; m.style.display = "flex";
}
// The terminal is a program of its own, gray whatever the theme: it takes its colors
// from the address. On a light background its bright ones could not be read.
function terminalLook() {
  const cs = getComputedStyle(document.documentElement), v = n => cs.getPropertyValue(n).trim();
  const look = { background: v("--inset"), foreground: v("--cream"), cursor: v("--gold"), cursorAccent: v("--inset"),
                 selectionBackground: "rgba(" + v("--gold-rgb") + ",.35)" };
  if (cs.colorScheme === "light") {
    const ink = { black: "#22303a", red: "#b3261e", green: "#1f7a3d", yellow: "#8a6100", blue: "#1f5fbf", magenta: "#8a3ba0", cyan: "#0b7285", white: "#5b6670" };
    for (const [k, c] of Object.entries(ink)) { look[k] = c; look["bright" + k[0].toUpperCase() + k.slice(1)] = c; }
  }
  return "?theme=" + encodeURIComponent(JSON.stringify(look));
}
function redraw(id) {
  const card = id && $('#grid .mod[data-mid="' + id + '"]');
  if (!card) return;
  clearInterval(card._iv);
  RENDER[id](card);
  addCardTools(card, id);
}
// "Optimize for AI" (#5): show current tuning + apply recommended tweaks
async function aiTune(card, it) {
  const box = card.querySelector("#aitune"); if (!box) return;
  box.innerHTML = '<div class="stub">…</div>';
  let s; try { s = await (await api("/api/ai/tune")).json(); } catch (e) { box.innerHTML = '<div class="stub">' + T("neterr") + '</div>'; return; }
  const row = (a, b) => `<div class="r"><span>${a}</span><span>${b}</span></div>`;
  // KV cache, context and flash-attention are parameters of the Ollama compose
  // file: with Unsloth they live inside Studio, so only the system knobs remain.
  const uns = s.engine === "unsloth";
  let h = '<div class="rows" style="margin-top:8px">' +
    (uns ? "" : row("KV cache", s.kv_cache || "-") + row(T("x_ctx"), s.context || "-")) +
    row(T("x_gttcap"), s.gtt_cap_mb ? (s.gtt_cap_mb + " MB") : (T("x_unlocked"))) +
    row("Swap", (s.swap_mb || 0) + " MB") +
    row(uns ? "Vulkan" : "Vulkan / Flash-Attn",
        uns ? "✓" : ((s.vulkan ? "✓" : "✗") + " / " + (s.flash_attention ? "✓" : "✗"))) +
    '</div><div class="brow" style="margin-top:8px">';
  const recs = s.recommend || [];
  if (recs.includes("kv_q8")) h += '<button class="dbtn" data-tune="kv_q8">' + (T("x_kv")) + "</button>";
  if (recs.includes("gtt_unlock")) h += '<button class="dbtn" data-tune="gtt_unlock">' + (T("x_gttbtn")) + "</button>";
  if (!recs.length) h += '<span class="stub">' + (T("x_optdone")) + "</span>";
  h += '</div><div class="stub" style="margin-top:6px">' + (T("x_kvhint2")) + "</div>";
  box.innerHTML = h;
  box.querySelectorAll("[data-tune]").forEach(b => b.onclick = async () => {
    const act = b.dataset.tune;
    const msg = act === "gtt_unlock" ? (T("x_qgtt"))
      : (T("x_qkv"));
    if (!confirm(msg)) return;
    await action("/api/ai/tune", { action: act }, T("x_applying"));
    setTimeout(() => aiTune(card, it), 1500);
  });
}
// settings modal: pick which modules the web dashboard exposes
async function openSettings() {
  let d; try { d = await (await api("/api/config")).json(); } catch (e) { return; }
  let m = $("#settings");
  if (!m) { m = document.createElement("div"); m.id = "settings"; m.className = "overlay"; document.body.appendChild(m); m.addEventListener("click", e => { if (e.target === m) m.style.display = "none"; }); }
  const rows = (d.catalogue || []).map(c => `<label class="setrow"><input type="checkbox" data-m="${c.id}" ${d.modules[c.id] ? "checked" : ""}> ${c.icon} ${sfC(c.name_en || c.name)}</label>`).join("");
  m.innerHTML = '<div class="setbox"><div class="fr-bar"><span class="fr-title">' + (T("x_mods")) + '</span><span class="fr-sp"></span><button class="fr-btn" id="set-x">✕</button></div><div class="setgrid">' + rows + "</div></div>";
  m.style.display = "flex";
  $("#set-x", m).onclick = () => m.style.display = "none";
  m.querySelectorAll("[data-m]").forEach(cb => cb.onchange = async () => {
    await action("/api/config", { module: cb.dataset.m, on: cb.checked }, T("x_updated"));
    // ⚠️ TWO MECHANISMS, NOT ONE. Besides `modules` on the server there is
    // `layout.hidden` in localStorage, where every card closed with the ✕ ends
    // up. buildDashboard() checks that too and it wins. Without this line,
    // whoever had closed a card found it already ticked here, unticked it,
    // ticked it again, and nothing happened: a switch that lies. Whoever turns
    // a module on wants to see it.
    if (cb.checked && layout.hidden.includes(cb.dataset.m)) {
      _toggleArr(layout.hidden, cb.dataset.m, false);
      localStorage.setItem("sflayout", JSON.stringify(layout));
    }
    buildDashboard();
  });
}
function copyable(value) {
  return '<span class="cpw"><b style="user-select:all">' + esc(value) + '</b> <button class="cpy" type="button" data-cp="' +
    esc(value) + '" title="' + T("copied") + '">📋</button></span>';
}
function copyText(v) {
  (navigator.clipboard ? navigator.clipboard.writeText(v) : Promise.reject()).then(() => toast(T("copied")))
    .catch(() => { const t = document.createElement("textarea"); t.value = v; document.body.appendChild(t); t.select(); try { document.execCommand("copy"); toast(T("copied")); } catch (_) {} t.remove(); });
}
document.addEventListener("click", (e) => {
  const b = e.target.closest(".cpy"); if (b) copyText(b.dataset.cp);
});



// ---------------- layout (order, hidden, collapsed) ----------------
const DEFAULT_ORDER = ["telemetry", "status", "zerotier", "rules", "logs", "tuner", "hub",
                       "launcher", "kvm", "terminal", "ai", "aiops", "wol", "gamestream"];
let layout = (() => { try { return JSON.parse(localStorage.getItem("sflayout")) || {}; } catch (e) { return {}; } })();
layout.order = layout.order || []; layout.hidden = layout.hidden || []; layout.collapsed = layout.collapsed || [];
function _toggleArr(a, id, on) { const i = a.indexOf(id); if (on && i < 0) a.push(id); if (!on && i >= 0) a.splice(i, 1); }
function captureOrder() { const g = $("#grid"); if (g && g.children.length) layout.order = [...g.querySelectorAll(".mod")].map(c => c.dataset.mid); }
function saveLayout() { captureOrder(); localStorage.setItem("sflayout", JSON.stringify(layout)); toast(T("ly_saved")); }
function resetLayout() { localStorage.removeItem("sflayout"); layout = { order: [], hidden: [], collapsed: [] }; buildDashboard(); }

// The theme of the desktop, in the system card: its name and, on request, the pictures of
// the others. With a single theme there is nothing to choose, and nothing is shown.
async function desktopThemes(box) {
  const d = await SF.ask("/api/theme/desktop");
  if (!d.ok || (d.themes || []).length < 2) return;
  const name = n => n.charAt(0).toUpperCase() + n.slice(1);
  const used = d.themes.includes(d.used) ? name(d.used) : sfC("a theme that is not ours");
  box.innerHTML = '<div class="rows"><div class="r"><span>' + sfC("Desktop theme") + "</span><span>" + used +
    ' <button class="dbtn" aria-expanded="false">' + sfC("Change") + '</button></span></div></div><div class="looks" hidden></div>';
  const more = $(".dbtn", box), all = $(".looks", box);
  more.onclick = () => {
    all.hidden = !all.hidden;
    more.setAttribute("aria-expanded", String(!all.hidden));
    if (all.children.length) return;
    all.innerHTML = d.themes.map(n => '<button data-look="' + n + '" aria-pressed="' + (n === d.used) + '"><img alt="" src="/api/theme/picture?name=' + n + '">' + name(n) + "</button>").join("");
    all.querySelectorAll("button").forEach(b => b.onclick = async () => {
      all.querySelectorAll("button").forEach(x => x.disabled = true);
      toast(sfC("Changing the theme…"), true);
      const j = await action("/api/theme/desktop", { name: b.dataset.look },
        sfC("Theme changed to {}. The programs already open take it when they start again.").replace("{}", () => name(b.dataset.look)));
      if (j.ok) SF.refresh();
      desktopThemes(box);
    });
  };
}

const RENDER = {
  telemetry(card) {
    card.classList.add("span2");
    // ⤢ opens the telemetry full screen, in its own tab, as HUD, Hub, Tuner and
    // AI already do. The page uses the same /api/telemetry stream and the same
    // telem.js: it is not a second telemetry, it is the same view, wide.
    card.innerHTML = '<h3>📊 ' + (T("m_telem")) + ' <span class="pill" id="tlive">' + T("live") + '</span>'
      + '<button class="fr-btn" id="tfull" title="' + T("m_telem") + '" style="float:right;background:none;border:0;color:inherit;cursor:pointer">⤢</button>'
      + '</h3><div class="charts"></div>' +
      '<div class="cores"><div class="lab"><span>' + T("t_percore") + ' (MHz)</span><span class="cstat"></span></div>' +
      '<div class="cwrap"><div class="cax"><i></i><div class="cat"></div><i></i></div><div class="cgrid"></div><div class="cbars"></div></div></div>';
    const charts = telemCharts($(".charts", card));
    const bfull = $("#tfull", card);
    if (bfull) bfull.onclick = () => openFrame("SkillFishOS " + T("m_telem"), "/static/telemetry.html");
    const cores = $(".cores", card);
    card._es = telemStream(v => {
      try { renderCores(cores, v.cpu_threads); } catch (e) {}
      charts(v);
    }, on => {
      const p = $("#tlive", card);
      p.classList.toggle("off", !on);
      p.textContent = on ? T("live") : sfC("stopped");
    });
  },
  status(card) {
    card.innerHTML = "<h3>🧊 " + (T("m_sys")) + '</h3><div class="rows" id="srows">…</div><div id="looks"></div>';
    desktopThemes($("#looks", card));
    const fill = async () => { try { const s = await (await api("/api/status")).json();
      const row = (a, b) => `<div class="r"><span>${esc(a)}</span><span>${esc(b || "–")}</span></div>`;
      // One row per network card: cable, Wi-Fi or ZeroTier, with the address or
      // «non connessa». A single address, as before, does not say which of the
      // two it goes through nor whether the other is plugged in.
      const reti = (s.reti || []).map(r => {
        const segno = r.tipo === "wifi" ? "📶" : (r.tipo === "zerotier" ? "🌐" : "🔌");
        const che = r.tipo === "wifi" ? "Wi-Fi" : (r.tipo === "zerotier" ? "ZeroTier" : (sfC("wired")));
        const dove = (r.indirizzi && r.indirizzi.length) ? r.indirizzi.join(" ")
                     : (sfC("not connected"));
        return row(segno + " " + r.nome + " (" + che + ")", dove);
      }).join("");
      // what is out of place goes first, in words
      const wrong = (s.health || []).map(f => {
        let n = 0;
        return '<div class="stub warn">⚠ ' + esc(sfC(f.en).replace(/%s/g, () => f.values[n++])) + '</div>';
      }).join("");
      // a release on another Debian: the move has a window of its own, on the board
      const news = s.next ? '<div class="stub">⬆ ' + esc(sfC("SkillFishOS %s is ready: open the Control Center on the board, page Status.").replace("%s", () => s.next)) + '</div>' : "";
      $("#srows", card).innerHTML = news + wrong + row(T("s_host"), s.host) + reti +
        (s.gateway ? row("↗ gateway", s.gateway) : "") +
        row(T("s_kernel"), s.kernel) +
        row(T("s_up"), s.uptime) + row(T("s_cu"), s.cu) + row(T("s_ram"), s.ram_used_mb ? `${s.ram_used_mb} / ${s.ram_total_mb} MB` : "") +
        row(T("s_disk"), s.disk_used ? `${s.disk_used} / ${s.disk_total} (${s.disk_pct})` : "") + row(T("s_frz"), frzTesto(s));
    } catch (e) {} };
    fill(); card._iv = setInterval(fill, 5000);
  },
  async tuner(card) {
    card.innerHTML = "<h3>🎛️ " + (T("m_ctrl")) + '</h3><div id="tk">…</div>';
    let d; try { d = await (await api("/api/tuner")).json(); } catch (e) { return; }
    const presets = (d.presets || []).map(p => `<button class="dbtn" data-preset="${esc(p.name)}" title="${esc(p.desc)}">${esc(p.label || p.name)}</button>`).join("");
    // The presets are clocks of the BC-250: on another machine there is nothing to press.
    // The fan is not driven from here: it has its own module, with the real curve.
    $("#tk", card).innerHTML =
      `<div class="brow" style="margin-bottom:10px"><button class="dbtn" id="opentuner" style="border-color:var(--gold)">🎛️ ${T("c_full")}</button></div>` +
      (d.bc250 === false ? "" : `<div class="grp"><div class="gl">${T("c_preset")}</div><div class="brow">${presets}</div></div>`);
    $("#opentuner", card).onclick = () => openFrame("SkillFishOS Tuner", "/static/tuner.html");
    card.querySelectorAll("[data-preset]").forEach(b => b.onclick = () => {
      const p = d.presets.find(x => x.name === b.dataset.preset);
      if (p.cpu > 3800 && !confirm(sfC("This preset raises the CPU a lot and not every board holds it. If the board freezes, switch it off and on again: the saved settings come back. Go ahead?"))) return;
      action("/api/tuner/preset", { name: p.name }, T("c_applied", { x: p.label || p.name }));
    });
  },
  async giochi(card) {
    // Games: driver, scheduler, Proton. The card shows the state and opens the
    // real page, as Fan and Snapshot do.
    card.innerHTML = "<h3>🎮 " + sfC("Games") + '</h3><div id="gk">…</div>';
    let d = {};
    try { d = await (await api("/api/giochi")).json(); } catch (e) {}
    const m = d.mesa || {}, ms = d.mesa_sistema || {}, x = d.scx || {};
    const dove = [m.steam && "Steam", m.heroic && "Heroic", ms.attivo && sfC("system")].filter(Boolean);
    const row = (a, b) => `<div class="r"><span>${esc(a)}</span><span>${esc(b || "–")}</span></div>`;
    $("#gk", card).innerHTML = '<div class="rows">' +
      row(sfC("Our driver"), dove.length ? dove.join(", ") : sfC("stock")) +
      row(sfC("Scheduler"), sfC(x.caricato ? "loaded" : x.abilitato ? "armed" : "stopped")) +
      row("Proton", ((d.proton || {}).default_heroic || "–")) + "</div>" +
      '<div class="brow"><button class="dbtn" id="opengiochi" style="border-color:var(--gold)">🎮 ' + T("x_open") + "</button></div>";
    $("#opengiochi", card).onclick = () => openFrame("SkillFishOS " + sfC("Games"), "/static/games.html", "giochi");
  },
  async profili(card) {
    // Profiles: one button per profile, as in the window.
    const it = LANG === "it";
    card.innerHTML = "<h3>🎚️ " + sfC("Profiles") + '</h3><div id="pk">…</div>';
    let d = {};
    try { d = await (await api("/api/profili")).json(); } catch (e) {}
    const btns = Object.entries(d.profili || {}).map(([k, p]) => `<button class="dbtn" data-prof="${esc(k)}" ${d.attivo === k ? 'style="border-color:var(--gold)"' : ""}>${esc((it ? p.nome_it : sfC(p.nome_en || "")) || p.nome || k)}</button>`).join("");
    $("#pk", card).innerHTML = '<div class="brow">' + btns + '</div>' +
      '<div class="brow" style="margin-top:8px"><button class="dbtn" id="openprofili">' + T("x_open") + "</button></div>";
    card.querySelectorAll("[data-prof]").forEach(b => b.onclick = async () => { await action("/api/profili", { chiave: b.dataset.prof }, j => sfC("Profile «%s» applied").replace("%s", b.textContent) + (j.until_restart ? ". " + sfC("It lasts until the next restart: to keep it, switch the governor on in the Tuner and press “Save at boot”.") : "")); redraw("profili"); });
    $("#openprofili", card).onclick = () => openFrame("SkillFishOS " + sfC("Profiles"), "/static/profiles.html", "profili");
  },
  async ventola(card) {
    // ⚠️ The card shows the two numbers people look at and opens the real module.
    // It does not redo the control: that belongs to skillfish-fand, and we have
    // already had two controllers on the same PWM once.
    const nome = (typeof sfT === "function" ? sfT("v_fanmod") : "Ventola");
    card.innerHTML = "<h3>🌀 " + nome + '</h3><div id="vk">…</div>';
    $("#vk", card).innerHTML = '<div class="stub" id="vnum" style="margin-bottom:8px">—</div>' +
      '<div class="brow"><button class="dbtn" id="openventola" style="border-color:var(--gold)">🌀 ' +
      nome + "</button></div>";
    $("#openventola", card).onclick =
      () => openFrame("SkillFishOS " + nome, "/static/fan.html", "ventola");
    // The numbers move: read once, a temperature of an hour ago looked like the one of now.
    const fill = async () => {
      let d = {};
      try { d = await (await api("/api/ventola")).json(); } catch (e) {}
      if (d.demone === false) { $("#vnum", card).textContent = sfC("stopped"); return; }
      const s = d.stato || {};
      const t = s.temperatura != null ? s.temperatura.toFixed(1) + " °C" : "—";
      const p = s.duty != null ? Math.round(s.duty) + "%" : "—";
      const g = (s.sensori || []).find(x => x.type === "fan" && x.value);
      $("#vnum", card).textContent = t + "  ·  " + p + (g ? "  ·  " + Math.round(g.value) + " rpm" : "");
    };
    card._iv = setInterval(fill, 5000);
    await fill();
  },
  async snapshots(card) {
    // ⚠️ The card does NOT manage snapshots: it shows how many there are, when
    // the last one was made, and opens the page. Two places deleting the same
    // snapshots are two places to get it wrong.
    const nome = (typeof sfT === "function" ? sfT("s_mod") : "Snapshot");
    card.innerHTML = "<h3>🕒 " + nome + '</h3><div id="snk">…</div>';
    let d = {};
    try { d = await (await api("/api/snapshots")).json(); } catch (e) {}
    const s = d.snapshot || [];
    const daparte = d.daparte || [];
    const ultimo = s.length ? s[0] : null;
    // The date arrives in UTC with no zone written: the Z tells Date() how to
    // read it.
    let quando = "—";
    if (ultimo && ultimo.data) {
      const t = new Date(ultimo.data.replace(" ", "T") + "Z");
      if (!isNaN(t)) quando = t.toLocaleString();
    }
    $("#snk", card).innerHTML =
      '<div class="stub" style="margin-bottom:8px">' +
      (typeof sfT === "function" ? sfT("s_count").replace("%s", s.length)
                                 : s.length + " snapshot") +
      (ultimo ? "  ·  " + quando : "") + "</div>" +
      (daparte.length
        ? '<div class="stub" style="margin-bottom:8px;color:var(--copper)">' +
          (typeof sfT === "function" ? sfT("s_aside") : "") + "</div>"
        : "") +
      '<div class="brow"><button class="dbtn" id="opensnap" style="border-color:var(--gold)">🕒 ' +
      nome + "</button></div>";
    $("#opensnap", card).onclick =
      () => openFrame("SkillFishOS " + nome, "/static/snapshots.html", "snapshots");
  },
  async hud(card) {
    // ⚠️ The card configures nothing: it says whether the panel is on, whose it
    // is and how many items it shows, and opens the module. The HUD belongs to
    // the desktop user — not to whoever is connected from here — and it is
    // right to see that.
    card.innerHTML = '<h3>🪟 HUD</h3><div id="hdk">…</div>';
    let d = {};
    try { d = await (await api("/api/hud")).json(); } catch (e) {}
    const scelte = (d.pref && d.pref.voci) ? d.pref.voci.length : 0;
    const tutte = (d.voci || []).length;
    $("#hdk", card).innerHTML =
      '<div class="stub" style="margin-bottom:8px">' +
      (d.acceso ? "● " : "○ ") + esc(d.utente || d.error || "—") +
      "  ·  " + scelte + "/" + tutte + "</div>" +
      '<div class="brow"><button class="dbtn" id="openhud" style="border-color:var(--gold)">🪟 HUD</button></div>';
    $("#openhud", card).onclick =
      () => openFrame("SkillFishOS HUD", "/static/hud.html", "hud");
  },
  async hub(card) {
    card.innerHTML = "<h3>📦 " + (T("m_apps")) + '</h3><div id="hk">…</div>';
    let upd = ""; try { const u = await (await api("/api/hub/updates")).json(); upd = (u.count || 0) + " " + T("h_updates"); } catch (e) {}
    $("#hk", card).innerHTML =
      `<div class="stub" style="margin-bottom:8px">${upd}</div>` +
      `<div class="brow"><button class="dbtn" id="openhub" style="border-color:var(--gold)">📦 ${T("h_open")}</button></div>`;
    $("#openhub", card).onclick = () => openFrame("SkillFishOS Hub", "/static/hub.html", "hub");
  },
  logs(card) {
    card.classList.add("span2");
    card.innerHTML = '<h3>📜 Log <select id="lw" class="dsel"><option value="journal">journal</option><option value="kernel">kernel</option><option value="freeze">freeze</option><option value="report">' + esc(sfC("Problem report")) + '</option></select> <button class="dbtn" id="lref">⟳</button> <button class="dbtn" id="lcp">' + esc(sfC("Copy")) + '</button></h3><div class="stub" id="lh" style="display:none">' + esc(sfC("The text to attach to a bug report, without names, network addresses and serial numbers. Nothing is sent.")) + '</div><pre class="logbox" id="lb">…</pre>';
    const load = async () => {
      const which = $("#lw", card).value, lb = $("#lb", card), report = which === "report";
      $("#lh", card).style.display = report ? "" : "none"; lb.textContent = "…";
      try {
        const j = await (await api("/api/logs?n=200&which=" + which)).json();
        if ($("#lw", card).value !== which) return;       // another one was chosen meanwhile
        lb.textContent = (j.lines || []).join("\n") || T("empty"); lb.scrollTop = report ? 0 : lb.scrollHeight;
      } catch (e) { lb.textContent = String(e.message || e); }
    };
    $("#lcp", card).onclick = () => copyText($("#lb", card).textContent);
    $("#lw", card).onchange = load; $("#lref", card).onclick = load; load();
  },
  launcher(card) {
    card.innerHTML = "<h3>🚀 " + (T("m_launch")) + '</h3><div class="brow">' +
      [["console", "🎮 Console"], ["monitor", "📊 " + T("m_telem")], ["tuner", "🎛️ Tuner"], ["hub", "📦 Hub"], ["ai", "🧠 AI"]].map(([k, l]) => `<button class="dbtn" data-app="${k}">${l}</button>`).join("") + "</div>" +
      '<div class="stub" style="margin-top:8px">' + T("la_hint") + "</div>";
    card.querySelectorAll("[data-app]").forEach(b => b.onclick = () => action("/api/launch", { what: b.dataset.app }, T("la_started", { x: b.dataset.app })));
  },
  kvm(card) {
    card.innerHTML = '<h3>🖥️ Desktop (KVM)</h3><div class="brow"><button class="dbtn" id="kvmgo">' + T("k_open") + '</button></div><div class="stub" id="kvmi" style="margin-top:8px">' + T("k_hint") + "</div>";
    $("#kvmgo", card).onclick = async () => { const j = await action("/api/kvm/start", {}, T("k_ready"));
      if (j && j.password != null) { openFrame("Desktop (KVM)", "/kvm/vnc.html?autoconnect=1&resize=scale&reconnect=1&path=" + encodeURIComponent("kvm/websockify") + "#password=" + encodeURIComponent(j.password)); $("#kvmi", card).innerHTML = T("k_vncpw") + copyable(j.password); } };
  },
  terminal(card) {
    card.innerHTML = "<h3>⌨️ " + (T("m_term")) + '</h3><div class="brow"><button class="dbtn" id="tgo">' + T("term_open") + '</button></div><div class="stub" style="margin-top:8px">' + T("term_hint") + "</div>";
    $("#tgo", card).onclick = () => openFrame(T("m_term"), "/terminal/" + terminalLook());
  },
  ai(card) {
    const it = LANG === "it";
    card.innerHTML = "<h3>🧠 " + (T("x_localai")) + "</h3><div id=\"ai\">…</div>";
    let dlTimer = null;
    const pollDl = async () => {
      const box = $("#aidl", card); if (!box || !card.isConnected) { clearInterval(dlTimer); dlTimer = null; return; }
      let d; try { d = await (await api("/api/ai/downloads")).json(); } catch (e) { return; }
      const ds = d.downloads || [];
      if (d.answered === false) { box.textContent = sfC("Studio does not answer: the download cannot be followed."); return; }
      if (!ds.length) { clearInterval(dlTimer); dlTimer = null; box.textContent = T("ai_dl_done"); setTimeout(refresh, 1500); return; }
      box.textContent = ds.map(x => x.repo_id + (x.variant ? " · " + x.variant : "") + (x.percent != null ? "  " + x.percent + "%" : "")).join("\n");
    };
    // The log of an installation or update, also for whoever comes back to the page halfway.
    let updTimer = null, updFailed = "";
    const followUpdate = () => {
      updFailed = "";
      const box = $("#aiupdlog", card); box.style.display = "block"; box.textContent = T("ai_updating");
      clearInterval(updTimer);
      updTimer = setInterval(async () => {
        if (!card.isConnected) return clearInterval(updTimer);
        let u; try { u = await (await api("/api/ai/update")).json(); } catch (e) { return; }
        box.textContent = u.log || T("ai_updating"); box.scrollTop = box.scrollHeight;
        if (!u.running) {
          clearInterval(updTimer);
          updFailed = u.rc ? sfC("It did not finish. The last lines say why:") + "\n\n" + (u.log || "") : "";
          if (updFailed) toast(sfC("It did not finish. The last lines say why:").replace(/[:：]$/, "."), false);
          setTimeout(refresh, 1500);
        }
      }, 2000);
    };
    let asked = false;                       // the downloads already going, asked once
    const refresh = async (now) => { let s; try { s = await (await api("/api/ai")).json(); } catch (e) { return; }
      // Drawing the card again would empty a field somebody is filling in, and close a
      // list they opened: the reading of every 8 seconds waits.
      if (now === "tick" && busy(card)) return;
      const fl = s.first_login || {};
      const conf = s.conf || {};
      const cat = s.catalog || [];
      const studio = s.webui && (conf.lan || ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname));
      const models = cat.length
        ? cat.map(m => `<span class="pill" style="display:inline-block;margin:2px">${esc(m.id)}${m.quant ? " · " + esc(m.quant) : ""}${m.loaded ? " · " + T("ai_loaded") : ""}</span>`).join(" ")
        : `<span class="stub">${T("ai_none")}</span>`;
      const ver = s.version ? (s.version + (s.update_available && s.latest ? " → " + s.latest + " " + T("ai_avail") : "")) : (s.has_key ? "—" : T("ai_needkey"));
      $("#ai", card).innerHTML =
        '<div class="rows">' +
        '<div class="r"><span>' + T("x_engine") + ' (Unsloth Studio)</span><span>' + (s.running ? T("ai_on") : (s.installed ? T("ai_off") : T("ai_notinst"))) + '</span></div>' +
        '<div class="r"><span>' + T("ai_version") + '</span><span>' + esc(ver) + '</span></div>' +
        '<div class="r"><span>' + T("ai_backend") + '</span><span>' + esc(s.backend || "llama.cpp · Vulkan") + '</span></div>' +
        '<div class="r"><span>' + T("x_accel") + '</span><span>Vulkan · GPU</span></div></div>' +
        // Unsloth generates a random password at install, announces it once in
        // a log and shuts itself down after an hour if it is not changed. The
        // form does the first sign-in for the user and mints the API key.
        (s.running && fl.must_change && fl.password
          ? '<div class="gl" style="margin-top:12px">' + T("ai_first") + '</div>' +
            '<div style="font-size:12px;opacity:.75;margin:4px 0 6px">' + T("ai_first_hint") + '</div>' +
            '<div class="brow"><input id="aipw1" type="password" class="dsel" placeholder="' + T("ai_newpw") + '" style="flex:1"/>' +
            '<input id="aipw2" type="password" class="dsel" placeholder="' + T("ai_repeat") + '" style="flex:1"/>' +
            '<button class="dbtn" id="aisetup">' + T("ai_setup") + '</button></div>'
          : "") +
        (s.running && !s.has_key && !fl.must_change
          ? '<div class="gl" style="margin-top:12px">' + T("x_apikey") + '</div>' +
            '<div class="brow"><input id="aispw" type="password" class="dsel" placeholder="' + T("ai_pwph") + '" style="flex:1"/>' +
            '<button class="dbtn" id="aikeymk">' + T("ai_createkey") + '</button></div>' +
            '<div class="brow" style="margin-top:6px"><input id="aikey" class="dsel" placeholder="sk-unsloth-…" style="flex:1"/>' +
            '<button class="dbtn" id="aikeysave">' + T("x_save") + '</button></div>'
          : "") +
        '<div class="brow" style="margin-top:10px">' +
        (s.running ? '<button class="dbtn danger" id="aistop">' + T("ai_stop") + '</button>' : '<button class="dbtn" id="aistart"' + (s.installed ? "" : " disabled") + '>' + T("ai_start") + '</button>') +
        '<button class="dbtn" id="aichat"' + (s.running && s.has_key ? "" : " disabled") + '>💬 ' + T("x_chat") + '</button>' +
        '<button class="dbtn" id="aiweb"' + (studio ? "" : ' disabled title="' + esc(sfC("Unsloth Studio is closed to the network: tick “Reachable from the local network” first.")) + '"') + '>' + T("x_open") + 'Unsloth Studio ↗</button>' +
        '<button class="dbtn" id="aiupd"' + (s.update_running ? " disabled" : "") + '>' + (s.installed ? T("ai_update") : T("ai_install")) + '</button></div>' +
        '<pre id="aiupdlog" class="stub" style="display:none;white-space:pre-wrap;max-height:160px;overflow:auto;margin-top:6px"></pre>' +
        '<div class="brow" style="margin-top:10px;flex-wrap:wrap;gap:10px">' +
        '<label><input type="checkbox" id="aiauto"' + (conf.autostart ? " checked" : "") + '/> ' + T("ai_autostart") + '</label>' +
        '<label><input type="checkbox" id="ailan"' + (conf.lan ? " checked" : "") + '/> ' + T("ai_lan") + '</label>' +
        '<label>' + T("ai_slots") + ' <input type="number" id="aislots" min="1" max="16" value="' + (conf.parallel || 4) + '" style="width:60px"/></label>' +
        '<button class="dbtn" id="aiconf">' + T("ai_apply") + '</button></div>' +
        (conf.lan ? '<div class="stub" style="margin-top:4px">http://' + location.hostname + ':' + (s.port || 8888) + ' — ' + T("ai_lan_hint") + '</div>' : "") +
        '<div class="gl" style="margin-top:12px">' + T("ai_models") + '</div><div style="margin-top:4px">' + models + '</div>' +
        '<div class="brow" style="margin-top:8px"><input id="airepo" class="dsel" list="airepos" placeholder="' + T("ai_repo") + '" style="flex:1"/>' +
        '<datalist id="airepos"><option value="unsloth/Qwen3-1.7B-GGUF"/><option value="unsloth/Qwen3-4B-GGUF"/><option value="unsloth/Qwen3-8B-GGUF"/><option value="unsloth/gemma-3-4b-it-GGUF"/><option value="unsloth/Qwen2.5-Coder-7B-Instruct-GGUF"/></datalist>' +
        '<button class="dbtn" id="ailook"' + (s.running && s.has_key ? "" : " disabled") + '>' + T("ai_lookup") + '</button></div>' +
        '<div class="brow" style="margin-top:6px"><select id="aivar" class="dsel" style="flex:1" disabled></select>' +
        '<button class="dbtn" id="aidlgo" disabled>' + T("ai_download") + '</button>' +
        '<button class="dbtn" id="aihub"' + (studio ? "" : " disabled") + '>' + T("ai_openhub") + ' ↗</button></div>' +
        '<pre id="aidl" class="stub" style="white-space:pre-wrap;margin-top:4px"></pre>' +
        '<div class="brow" style="margin-top:10px"><button class="dbtn" id="aitunebtn" style="border-color:var(--gold)">⚡ ' + T("x_optai") + '</button>' +
        // A single button that changes its label: when on it says how to turn
        // it off, when off how to turn it on. With two buttons one would always
        // be useless.
        '<button class="dbtn" id="aimode" style="border-color:var(--gold)">🖥️ ' + T(s.ai_mode ? "x_aimode_off" : "x_aimode_on") + '</button></div>' +
        // ⚠️ The level says HOW MUCH gets switched off. Measured on a BC-250
        // with the model loaded: with Studio on the system holds 567 MB, without
        // it 115. Those 450 MB on the BC-250 are extra context.
        '<div class="brow" style="margin-top:6px;align-items:center;gap:8px"><span class="stub">' + T("x_ailevel") + '</span>' +
        '<select id="ailiv" class="dsel" style="flex:1">' +
        ["studio", "motore", "motore-api"].map(v =>
          '<option value="' + v + '"' + ((s.livello || "studio") === v ? " selected" : "") + '>' +
          T(v === "studio" ? "x_ailv_studio" : v === "motore" ? "x_ailv_motore" : "x_ailv_api") +
          "</option>").join("") + "</select>" +
        ((s.livello && s.livello !== "studio" && (s.modelli || []).length)
          // none chosen yet, or the chosen one is gone: without a line of its own the
          // list showed the first model, and changing anything else saved that one
          ? '<select id="ailmod" class="dsel" style="flex:1">' +
            (s.modelli.some(m => m.file === s.modello) ? "" : '<option value="" selected>' + esc(sfC("Choose the model")) + "</option>") + s.modelli.map(m =>
              '<option value="' + esc(m.file) + '"' + (m.file === s.modello ? " selected" : m.fits === false ? " disabled" : "") + '>' +
              esc(m.nome) + (m.fits === false ? " · " + sfC("too large") : "") + "</option>").join("") + "</select>"
          : "") +
        '</div>' + (s.livello && s.livello !== "studio"
          ? '<div class="brow" style="margin-top:6px;align-items:center;gap:8px"><span class="stub">' + sfC("Context") + '</span>' +
            '<select id="ailctx" class="dsel" style="flex:1" title="' + esc(sfC("How much text the model can keep in mind. Coding tools want 32k or more; a longer context takes memory.")) + '">' +
            // a length written by hand has its line too, or it was lost at the first change
            [...new Set([0, 8192, 16384, 32768, 65536, 131072, s.contesto || 0])].sort((a, b) => a - b).map(n => '<option value="' + n + '"' + (s.contesto === n ? " selected" : "") + '>' +
              (n ? (n % 1024 ? n : (n / 1024) + "k") : sfC("As much as fits")) + "</option>").join("") + "</select></div>" +
            ((s.modelli || []).some(m => m.file === s.modello && m.mtp)
              ? '<label class="chk" style="margin-top:6px" title="' + esc(sfC("It guesses the next words and keeps the right ones. Much faster when it changes code you gave it, slower with anything new. Only for models that carry this function.")) + '"><input type="checkbox" id="ailcode"' + (s.code ? " checked" : "") + '/> ' + sfC("Faster when it edits code") + "</label>" : "") +
            (s.can_remember || s.remember
              ? '<label class="chk" style="margin-top:6px" title="' + esc(sfC("A long text or a project it has already read comes back at once, even after a restart. The conversations stay on this SSD, readable by whoever can open your files, up to 16 GB. Turning it off deletes them.")) + '"><input type="checkbox" id="ailrem"' + (s.remember ? " checked" : "") + '/> ' + sfC("Remember on the SSD what it has already read") + "</label>" : "")
          : "") + (s.livello && s.livello !== "studio" && !s.has_key ? '<div class="stub" style="margin-top:4px">' +
          sfC("Without an API key the engine answers only from this machine. Create one to use it from other computers.") + '</div>' : "") +
        '<div id="aitune"></div>' +
        '<div class="stub" style="margin-top:8px">' + sfC("It runs on the GPU: turn it off when gaming. The full chat, with files and search, is inside Studio.") + "</div>";
      const studioUrl = "http://" + location.hostname + ":" + (s.port || 8888);
      if ($("#aistart", card)) $("#aistart", card).onclick = async () => { await action("/api/ai/start", {}, T("ai_starting")); setTimeout(refresh, 4000); };
      if ($("#aistop", card)) $("#aistop", card).onclick = async () => { await action("/api/ai/stop", {}, T("ai_stopping")); setTimeout(refresh, 2000); };
      if ($("#aisetup", card)) $("#aisetup", card).onclick = async () => {
        const a = $("#aipw1", card).value, b = $("#aipw2", card).value;
        if (a.length < 8) return toast(T("ai_short"), false);
        if (a !== b) return toast(T("ai_mismatch"), false);
        await action("/api/ai/setup", { password: a }, T("x_keysaved")); setTimeout(refresh, 800);
      };
      if ($("#aikeymk", card)) $("#aikeymk", card).onclick = async () => {
        const p = $("#aispw", card).value; if (!p) return;
        await action("/api/ai/keycreate", { password: p }, T("x_keysaved")); setTimeout(refresh, 800);
      };
      if ($("#aikeysave", card)) $("#aikeysave", card).onclick = async () => {
        const v = $("#aikey", card).value.trim(); if (!v) return;
        await action("/api/ai/key", { key: v }, T("x_keysaved")); setTimeout(refresh, 800);
      };
      const livelloCambia = async () => {
        await action("/api/ai/livello", {
          livello: $("#ailiv", card).value,
          modello: $("#ailmod", card) ? $("#ailmod", card).value : "",
          ...($("#ailctx", card) ? { contesto: +$("#ailctx", card).value } : {}),
          ...($("#ailcode", card) ? { code: $("#ailcode", card).checked } : {}),
          ...($("#ailrem", card) ? { remember: $("#ailrem", card).checked } : {})
        }, T("x_ailevel"));
        setTimeout(refresh, 600);
      };
      if ($("#ailiv", card)) $("#ailiv", card).onchange = livelloCambia;
      if ($("#ailmod", card)) $("#ailmod", card).onchange = livelloCambia;
      if ($("#ailctx", card)) $("#ailctx", card).onchange = livelloCambia;
      if ($("#ailcode", card)) $("#ailcode", card).onchange = livelloCambia;
      if ($("#ailrem", card)) $("#ailrem", card).onchange = livelloCambia;
      if ($("#aimode", card)) $("#aimode", card).onclick = async () => {
        // ⚠️ Turning it on shuts down the desktop of whoever is in front of the
        // board and closes what they have open, without saving. Remotely you
        // cannot see whether someone is there: the question is the only defence
        // we have.
        if (!s.ai_mode && !confirm(T("x_aimode_ask") + ((s.livello || "studio") === "studio" && !s.running
          ? "\n\n" + sfC("Careful: the level chosen is “Studio on”, but Unsloth Studio is off. With the desktop off no model will answer: turn it on first, or choose a level with the engine alone.") : ""))) return;
        await action("/api/ai/mode", { azione: s.ai_mode ? "off" : "on" },
                     T(s.ai_mode ? "x_aimode_off" : "x_aimode_on"));
        setTimeout(refresh, 3000);
      };
      if ($("#aichat", card)) $("#aichat", card).onclick = () => openFrame("SkillFishOS AI", "/static/aichat.html");
      // Studio is opened DIRECTLY, not through the dashboard proxy: its pages ask
      // for their assets with absolute paths (/assets/...). It has its own login.
      if ($("#aiweb", card)) $("#aiweb", card).onclick = () => window.open(studioUrl, "_blank");
      if ($("#aihub", card)) $("#aihub", card).onclick = () => window.open(studioUrl + "/hub", "_blank");
      if ($("#aiupd", card)) $("#aiupd", card).onclick = async () => {
        if (s.installed && !confirm(T("ai_update_q"))) return;
        const j = await SF.ask("/api/ai/update", {});
        if (!j.ok) return toast(T("err") + (j.error || ""), false);
        followUpdate();
      };
      if (s.update_running) followUpdate();
      else if (updFailed) { const box = $("#aiupdlog", card); box.style.display = "block"; box.textContent = updFailed; box.scrollTop = box.scrollHeight; }
      if ($("#aiconf", card)) $("#aiconf", card).onclick = async () => {
        await action("/api/ai/conf", { autostart: $("#aiauto", card).checked, lan: $("#ailan", card).checked, parallel: +$("#aislots", card).value || 4 }, T("x_updated"));
        setTimeout(refresh, 1500);
      };
      if ($("#ailook", card)) $("#ailook", card).onclick = async () => {
        const repo = $("#airepo", card).value.trim(); if (!repo.includes("/")) return toast(T("ai_repo"), false);
        const sel = $("#aivar", card); sel.innerHTML = "<option>…</option>"; sel.disabled = true; $("#aidlgo", card).disabled = true;
        const j = await SF.ask("/api/ai/variants?repo_id=" + encodeURIComponent(repo));
        sel.innerHTML = "";
        if (!j.ok || !(j.variants || []).length) { sel.innerHTML = "<option>" + esc(j.error || T("ai_none")) + "</option>"; return; }
        j.variants.forEach(v => { const o = document.createElement("option"); o.value = v.quant || ""; o.textContent = (v.quant || v.filename) + "  ·  " + (v.size_bytes ? (v.size_bytes / 1e9).toFixed(1) + " GB" : "?") + (v.downloaded ? "  ·  ✓" : ""); sel.appendChild(o); });
        const pref = j.variants.findIndex(v => /^(UD-Q4|Q4_K_M)/i.test(v.quant || "")); if (pref >= 0) sel.selectedIndex = pref;
        sel.disabled = false; $("#aidlgo", card).disabled = false;
      };
      if ($("#aidlgo", card)) $("#aidlgo", card).onclick = async () => {
        const repo = $("#airepo", card).value.trim(), variant = $("#aivar", card).value;
        const j = await SF.ask("/api/ai/download", { repo_id: repo, variant });
        if (!j.ok) return toast(T("err") + (j.error || ""), false);
        $("#aidl", card).textContent = T("ai_dl_running"); $("#aidlgo", card).disabled = true;
        if (!dlTimer) dlTimer = setInterval(pollDl, 2000);
      };
      if ($("#aitunebtn", card)) $("#aitunebtn", card).onclick = () => aiTune(card, it);
      if (dlTimer) pollDl();
      else if (!asked && s.running && s.has_key) {
        asked = true;
        const d = await SF.ask("/api/ai/downloads");
        if (!dlTimer && (d.downloads || []).length) { dlTimer = setInterval(pollDl, 2000); pollDl(); }
      }
    };
    refresh(); card._iv = setInterval(() => refresh("tick"), 8000);
  },
  wol(card) {
    card.innerHTML = "<h3>🔋 " + esc(sfC("Power schedule")) + " / WoL</h3><div id=\"wol\">…</div>";
    const refresh = async () => { let s; try { s = await (await api("/api/wol")).json(); } catch (e) { return; }
      $("#wol", card).innerHTML = '<div class="rows"><div class="r"><span>NIC</span><span>' + s.nic + '</span></div><div class="r"><span>MAC</span><span>' + copyable(s.mac) + '</span></div><div class="r"><span>' + T("w_wol") + "</span><span>" + (s.wol_enabled ? T("w_en") : T("w_dis")) + "</span></div></div>" +
        '<div class="brow" style="margin-top:10px"><button class="dbtn" id="wolt">' + (s.wol_enabled ? T("w_disbtn") : T("w_enbtn")) + "</button></div>" +
        '<div class="gl" style="margin-top:12px">' + T("w_wake") + '</div><div class="brow"><input id="wmac" class="dsel" placeholder="AA:BB:CC:DD:EE:FF" style="flex:1"><button class="dbtn" id="wsend">' + T("w_send") + "</button></div>" +
        '<div class="gl" style="margin-top:12px">' + T("w_sched") + '</div><div class="brow"><input id="wmin" class="dsel" type="number" value="10" min="1" style="width:64px"> min <button class="dbtn" id="wreb">↻ ' + T("p_reboot") + '</button><button class="dbtn danger" id="woff">⏻ ' + T("p_off") + '</button><button class="dbtn" id="wcan">' + T("w_cancel") + "</button></div>" +
        (s.planned ? '<div class="stub" style="margin-top:8px">⏱ ' + esc(sfC(s.planned.what === "reboot" ? "The board restarts at %s" : "The board powers off at %s")
          .replace("%s", new Date(s.planned.at * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }))) + "</div>" : "");
      const plan = async (body, done) => { await action("/api/wol/schedule", body, done); refresh(); };
      $("#wolt", card).onclick = async () => { await action("/api/wol/enable", { on: !s.wol_enabled }, T("w_updated")); setTimeout(refresh, 800); };
      $("#wsend", card).onclick = () => action("/api/wol/send", { mac: $("#wmac", card).value }, T("w_sent"));
      $("#wreb", card).onclick = () => { if (confirm(T("w_qreb", { x: $("#wmin", card).value }))) plan({ action: "reboot", minutes: +$("#wmin", card).value }, T("w_rsched")); };
      $("#woff", card).onclick = () => { if (confirm(T("w_qoff", { x: $("#wmin", card).value }))) plan({ action: "poweroff", minutes: +$("#wmin", card).value }, T("w_osched")); };
      $("#wcan", card).onclick = () => plan({ action: "cancel" }, T("w_canc"));
    };
    refresh();
  },
  rules(card) {
    card.innerHTML = "<h3>⚙️ " + (T("m_rules")) + '</h3><div id="ru">…</div>';
    const refresh = async (now) => { let s; try { s = await (await api("/api/rules")).json(); } catch (e) { return; }
      if (now === "tick" && busy(card)) return;
      $("#ru", card).innerHTML = '<div class="rows"><div class="r"><span>' + T("ru_throttle") + "</span><span>" + (s.enabled ? T("ru_on") : T("ru_off")) + '</span></div><div class="r"><span>' + T("ru_thresh") + "</span><span>" + s.temp_limit + " °C</span></div>" + (s.last_action ? '<div class="r"><span>' + T("ru_last") + "</span><span>" + esc(s.last_action) + "</span></div>" : "") + "</div>" +
        '<div class="brow" style="margin-top:10px"><button class="dbtn" id="rtog">' + (s.enabled ? T("ru_disable") : T("ru_enable")) + '</button><input id="rlim" class="dsel" type="number" min="70" max="100" value="' + s.temp_limit + '" style="width:64px"> °C <button class="dbtn" id="rset">' + T("ru_set") + "</button></div>";
      $("#rtog", card).onclick = async () => { await action("/api/rules", { enabled: !s.enabled }, T("ru_updated")); setTimeout(refresh, 500); };
      $("#rset", card).onclick = async () => { await action("/api/rules", { temp_limit: +$("#rlim", card).value }, T("ru_setdone")); setTimeout(refresh, 500); };
    };
    refresh(); card._iv = setInterval(() => refresh("tick"), 15000);
  },
  aiops(card) {
    card.classList.add("span2");
    card.innerHTML = '<h3>🩺 AI-Ops</h3><div class="brow"><input id="aq" class="dsel" placeholder="' + T("ao_q") + '" style="flex:1"><button class="dbtn" id="adg">' + T("ao_btn") + '</button></div><div class="logbox" id="aout" style="margin-top:8px;display:none"></div><div class="stub" style="margin-top:8px">' + T("ao_hint") + "</div>";
    $("#adg", card).onclick = async () => { const out = $("#aout", card); out.style.display = "block"; out.textContent = T("ao_running");
      const j = await SF.ask("/api/aiops/diagnose", { question: $("#aq", card).value }); out.textContent = j.ok ? (j.answer || T("ao_none")) : (T("err") + (j.error || "")); };
  },
  zerotier(card) {
    card.innerHTML = "<h3>🌐 ZeroTier</h3><div id=\"zt\">…</div>";
    const refresh = async (now) => {
      let s; try { s = await (await api("/api/zerotier")).json(); } catch (e) { return; }
      if (now === "tick" && busy(card)) return;
      if (!s.installed) {
        $("#zt", card).innerHTML = '<div class="stub">' + (s.installing ? T("ai_dl_running") : (s.error ? T("err") + esc(s.error) + "<br>" : "") + T("x_ztno")) +
          '</div><div class="brow" style="margin-top:8px"><button class="dbtn" id="zti"' + (s.installing ? " disabled" : "") + '>' + T("ai_install") + '</button></div>';
        $("#zti", card).onclick = async () => { await action("/api/zerotier/install", {}, T("ai_dl_running")); setTimeout(refresh, 800); };
        return;
      }
      const nets = (s.networks || []).map(n => {
        const ip = (n.ip && n.ip !== "-") ? copyable(n.ip.split(",")[0]) : "—";
        const ok = n.status === "OK";
        return `<div class="r"><span>${esc(n.name && n.name !== "-" ? n.name : n.nwid)} ${ok ? "●" : "○"} ${esc(n.status)}</span><span>${ip} <button class="dbtn" data-leave="${esc(n.nwid)}" style="padding:1px 8px">×</button></span></div>`;
      }).join("") || `<div class="stub">${T("x_nonet")}</div>`;
      $("#zt", card).innerHTML =
        '<div class="rows"><div class="r"><span>' + (T("x_node")) + "</span><span>" + copyable(s.address) + '</span></div><div class="r"><span>' + (T("x_state")) + "</span><span>" + (s.online ? "● ONLINE" : "○ offline") + "</span></div></div>" +
        '<div class="gl" style="margin-top:10px">' + (T("x_nets")) + '</div><div class="rows">' + nets + "</div>" +
        '<div class="brow" style="margin-top:8px"><input id="ztnw" class="dsel" placeholder="Network ID (16 hex)" style="flex:1"><button class="dbtn" id="ztj">' + (T("x_join")) + "</button></div>" +
        '<div class="stub" style="margin-top:8px">' + T("x_zthint") + "</div>";
      card.querySelectorAll("[data-leave]").forEach(b => b.onclick = async () => { await action("/api/zerotier/leave", { nwid: b.dataset.leave }, T("x_left")); setTimeout(refresh, 800); });
      $("#ztj", card).onclick = async () => { await action("/api/zerotier/join", { nwid: $("#ztnw", card).value.trim() }, T("x_ztsent")); setTimeout(refresh, 1500); };
    };
    refresh(); card._iv = setInterval(() => refresh("tick"), 8000);
  },
  _stub(card, mod) { card.innerHTML = `<h3>${mod.icon} ${sfC(mod.name_en || mod.name)}</h3><div class="stub">${T("m_soon")}</div>`; },
};

// Somebody is typing in this card, or has typed something that is not sent yet.
function busy(card) {
  if (card.contains(document.activeElement) && /^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement.tagName)) return true;
  return [...card.querySelectorAll("input")].some(i => i.type === "checkbox" ? i.checked !== i.defaultChecked : i.value !== i.defaultValue)
    || !!card.querySelector("#aiupdlog[style*=block], #aivar:not([disabled]), #aitune:not(:empty)");
}

// The cards sit one under the other without holes, each with its own height: a tall one
// (the AI) used to stretch the whole row and leave the others half empty.
const fitCard = new ResizeObserver(list => list.forEach(e => {
  const h = e.target.offsetHeight;
  if (h) e.target.style.gridRowEnd = "span " + Math.ceil((h + 16) / 4);
}));

let MODS = {};
function addCardTools(card, id) {
  const t = document.createElement("div"); t.className = "mod-tools";
  const collapsed = card.classList.contains("collapsed");
  t.innerHTML = '<button class="mt drag-h" draggable="true" title="' + (T("w_move")) + '">⠿</button>' +
    '<button class="mt" data-a="c" title="' + (T("w_coll")) + '">' + (collapsed ? "▸" : "▾") + '</button>' +
    '<button class="mt" data-a="x" title="' + (T("w_close")) + '">✕</button>';
  card.appendChild(t);
  t.querySelector('[data-a="c"]').onclick = e => { e.stopPropagation(); const on = !card.classList.contains("collapsed"); card.classList.toggle("collapsed", on); _toggleArr(layout.collapsed, id, on); e.target.textContent = on ? "▸" : "▾"; };
  t.querySelector('[data-a="x"]').onclick = e => { e.stopPropagation(); captureOrder(); _toggleArr(layout.hidden, id, true); buildDashboard(); };
}
function setupDrag(grid) {
  // once: the grid stays the same when the cards are made again
  if (grid._drag) return;
  grid._drag = true;
  let drag = null;
  grid.addEventListener("dragstart", e => { const c = e.target.closest(".mod"); if (!c) return; drag = c; c.classList.add("dragging"); e.dataTransfer.effectAllowed = "move"; });
  grid.addEventListener("dragend", () => { if (drag) { drag.classList.remove("dragging"); drag = null; } });
  const over = (c, e) => {
    if (!drag || !c || c === drag) return;
    const b = c.getBoundingClientRect();
    const before = (e.clientY < b.top + b.height / 2) || (e.clientX < b.left + b.width / 2 && e.clientY < b.bottom);
    grid.insertBefore(drag, before ? c : c.nextSibling);
  };
  grid.addEventListener("dragover", e => { e.preventDefault(); over(e.target.closest(".mod"), e); });
  // A finger does not start the drag of the browser: the same is done by hand, on the
  // window because the handle under the finger moves away with its card.
  grid.addEventListener("pointerdown", e => {
    const h = e.pointerType !== "mouse" && e.target.closest(".drag-h");
    if (!h) return;
    h.draggable = false;                     // no second drag of the browser after a long press
    drag = h.closest(".mod"); drag.classList.add("dragging");
    const move = ev => {
      if (ev.pointerId !== e.pointerId) return;
      if (ev.clientY < 70) scrollBy(0, -14); else if (ev.clientY > innerHeight - 70) scrollBy(0, 14);
      const el = document.elementFromPoint(ev.clientX, ev.clientY);
      over(el && el.closest("#grid > .mod"), ev);
    };
    const end = ev => {
      if (ev.pointerId !== e.pointerId) return;
      ["pointermove", "pointerup", "pointercancel"].forEach((n, i) => removeEventListener(n, i ? end : move));
      h.draggable = true;
      if (drag) { drag.classList.remove("dragging"); drag = null; }
    };
    addEventListener("pointermove", move); addEventListener("pointerup", end); addEventListener("pointercancel", end);
  });
}
function renderHidden() {
  const wrap = $("#hidden-wrap"); if (!wrap) return;
  const hid = layout.hidden.filter(id => MODS[id]);
  if (!hid.length) { wrap.innerHTML = ""; return; }
  wrap.innerHTML = '<button class="ghost" id="hbtn">➕ ' + hid.length + "</button>";
  $("#hbtn").onclick = () => {
    let m = $("#hidden-menu"); if (!m) { m = document.createElement("div"); m.id = "hidden-menu"; m.className = "overlay"; document.body.appendChild(m); m.addEventListener("click", e => { if (e.target === m) m.style.display = "none"; }); }
    m.innerHTML = '<div class="setbox"><div class="fr-bar"><span class="fr-title">' + (T("x_closed")) + '</span><span class="fr-sp"></span><button class="fr-btn" id="hm-x">✕</button></div><div class="setgrid">' +
      hid.map(id => `<button class="dbtn" data-r="${id}" style="text-align:left">${MODS[id].icon} ${sfC(MODS[id].name_en || MODS[id].name)}</button>`).join("") + "</div></div>";
    m.style.display = "flex"; $("#hm-x").onclick = () => m.style.display = "none";
    m.querySelectorAll("[data-r]").forEach(b => b.onclick = () => { captureOrder(); _toggleArr(layout.hidden, b.dataset.r, false); m.style.display = "none"; buildDashboard(); });
  };
}

async function buildDashboard() {
  $("#login").style.display = "none"; $("#app").style.display = "block";
  $("#logout").textContent = T("logout"); $("#guide-btn").title = sfC("Guide"); applicaTitoli();
  let data; try { data = await (await api("/api/modules")).json(); } catch (e) { return showLogin(); }
  $("#host").textContent = data.host || "";
  MODS = {}; (data.modules || []).forEach(m => MODS[m.id] = m);
  let order = (layout.order.length ? layout.order : DEFAULT_ORDER).filter(id => MODS[id]);
  DEFAULT_ORDER.forEach(id => { if (MODS[id] && !order.includes(id)) order.push(id); });
  (data.modules || []).forEach(m => { if (!order.includes(m.id)) order.push(m.id); });
  const grid = $("#grid");
  // The cards that go away take their timers and the telemetry stream with them: each
  // time this ran, one more stream stayed open, and a browser allows six in all.
  grid.querySelectorAll(".mod").forEach(c => { clearInterval(c._iv); if (c._es) c._es.close(); fitCard.unobserve(c); });
  grid.innerHTML = "";
  order.forEach(id => {
    if (layout.hidden.includes(id)) return;
    const mod = MODS[id]; if (!mod) return;
    const card = document.createElement("div"); card.className = "mod"; card.dataset.mid = id;
    if (layout.collapsed.includes(id)) card.classList.add("collapsed");
    (RENDER[id] || ((c) => RENDER._stub(c, mod)))(card, mod);
    addCardTools(card, id);
    grid.appendChild(card);
    fitCard.observe(card);
  });
  setupDrag(grid); renderHidden();
  clearInterval(window._sw);
  window._sw = setInterval(async () => { try { const r = await api("/api/me"); if (!r.ok) location.reload(); } catch (e) {} }, 60000);
}
function showLogin() {
  $("#app").style.display = "none"; $("#login").style.display = "grid";
  $("#lsub").textContent = T("login_sub"); $("#u").placeholder = T("user"); $("#p").placeholder = T("pass"); $("#lbtn").textContent = T("enter");
  $("#u").focus();
}
// The button tooltips: they were written in Italian inside the HTML and everyone
// saw them that way. Now the HTML carries English and they are translated here.
function applicaTitoli() {
  document.querySelectorAll("[data-i18n-title]").forEach(function (el) {
    var t = T(el.getAttribute("data-i18n-title"));
    if (t) el.title = t;
  });
  const m = $("#theme");
  if (m) SF.menu(m, { desktop: T("th_desktop"), steampunk: T("th_steampunk"), abyss: T("th_abyss"), coral: "Coral", medusa: "Medusa", pearl: "Pearl", light: T("th_light") });
}

// The closed box of the drop-down shows the language in use. Without this,
// "IT · Italiano" written in the HTML would stay for everyone, the kind of flaw
// you do not see until someone changes language.
const LANGNAMES = { it: "Italiano", en: "English", de: "Deutsch", es: "Español",
                    fr: "Français", pl: "Polski", pt: "Português (BR)",
                    ru: "Русский", uk: "Українська" };
function mostraLingua() {
  document.querySelectorAll("#lang-code").forEach(e => e.textContent = LANG.toUpperCase());
  document.querySelectorAll("#lang-name").forEach(e => e.textContent = LANGNAMES[LANG] || LANG);
}

function setLang(l) { LANG = l; localStorage.setItem("sflang", l); location.reload(); }

$("#lform").addEventListener("submit", async ev => {
  ev.preventDefault(); $("#lerr").textContent = "";
  let r;
  try { r = await post("/api/login", { user: $("#u").value, pass: $("#p").value }); }
  catch (e) { $("#lerr").textContent = T("neterr"); return; }
  if (r.ok) { $("#p").value = ""; buildDashboard(); } else { const j = await r.json().catch(() => ({})); $("#lerr").textContent = j.error || T("denied"); }
});
$("#logout").addEventListener("click", async () => { await api("/api/logout", { method: "POST" }); location.reload(); });
$("#settings-btn").addEventListener("click", openSettings);
$("#guide-btn").addEventListener("click", () => openFrame("SkillFishOS " + sfC("Guide"), "/static/guide.html"));
$("#save-btn").addEventListener("click", saveLayout);
$("#reset-btn").addEventListener("click", () => { if (confirm(T("ly_reset"))) resetLayout(); });
$("#reboot-top").addEventListener("click", () => { if (confirm(T("p_qreb"))) action("/api/power", { action: "reboot" }, T("p_rebing")); });
$("#off-top").addEventListener("click", () => { if (confirm(T("p_qoff"))) action("/api/power", { action: "poweroff" }, T("p_offing")); });
document.querySelectorAll(".lang-btn").forEach(b => b.addEventListener("click", () => setLang(b.dataset.l)));

(async () => {
  document.querySelectorAll(".lang-btn").forEach(b => b.classList.toggle("active", b.dataset.l === LANG));
  mostraLingua();
  await sfCarica();
  try { const r = await api("/api/me"); if (r.ok) buildDashboard(); else showLogin(); } catch (e) { showLogin(); }
})();
