# -*- mode: sh -*-
# Il motore dell'Hub: quello che fa il lavoro, senza decidere chi può chiederlo.
#
# PERCHÉ ESISTE QUESTO FILE
# Le operazioni privilegiate dell'Hub passano da due programmi diversi, non da
# uno: skillfish-hub-helper per quello che viene dai nostri repository,
# skillfish-hub-local per i file presi da fuori e per l'aggiunta di sorgenti.
# polkit lega l'autorizzazione al PERCORSO del programma, quindi due programmi
# vogliono dire due regole: il primo chiede la password una volta per sessione,
# il secondo la chiede sempre. La differenza è la firma: quello che arriva dai
# nostri repository è firmato dalla nostra chiave, un .deb scaricato non lo è.
#
# ⚠️ Il codice però è uno solo, qui dentro. Se fosse copiato nei due programmi,
# fra sei mesi una correzione finirebbe in uno e non nell'altro.
#
# ⚠️ Nessuno dei due programmi delega all'altro. Se l'helper "comodo" sapesse
# fare anche le azioni dell'altro, basterebbe chiamarlo con l'azione giusta per
# installare un .deb qualsiasi pagando la password una volta sola: cioè il
# contrario di quello che stiamo facendo.
set -uo pipefail
export DEBIAN_FRONTEND=noninteractive

SRCDIR=/etc/apt/sources.list.d
KEYDIR=/usr/share/keyrings
STATO=/var/lib/skillfish/hub
REGISTRO="$STATO/tx.log"
TXJSON="$STATO/tx.json"
CONTEGGIO="$STATO/updates.json"
UNITA=skillfish-hub-tx
ESECUTORE=/usr/local/lib/skillfish/hub-run

mkdir -p "$STATO"; chmod 0755 /var/lib/skillfish "$STATO" 2>/dev/null || true

# ⚠️ Le opzioni di apt qui sotto non sono decorazione:
#   noninteractive + force-conf*  un apt che si ferma a chiedere di un file di
#                                 configurazione, senza nessuno che risponda,
#                                 resta lì per sempre e blocca il lock di dpkg.
#   Dpkg::Use-Pty=0               senza terminale l'uscita esce a blocchi e il
#                                 registro si vede a scatti.
#   DPkg::Lock::Timeout           apt-daily.timer e' acceso di serie in Debian e
#                                 fa il suo apt-get update quando gli pare. Se
#                                 capita mentre il Hub sta lavorando, il lock e'
#                                 suo e la nostra transazione muore con rc 100 e
#                                 un errore che l'utente non puo' capire ne'
#                                 evitare. Visto: 22/08/2026. Con questo apt
#                                 aspetta due minuti che l'altro finisca.
ATTESA=(-o DPkg::Lock::Timeout=120)
APTOPT=(-y -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold
        -o Dpkg::Use-Pty=0 "${ATTESA[@]}")

# Names that go on the command line of apt. Everything that is not a plain name is
# refused: an option (-o...), a local file (./x.deb, which would get in through the
# door meant for our signed repositories) and "name-", which for apt means REMOVE.
nomi_pacchetto() {
  local n
  for n in "$@"; do
    [[ $n =~ ^[a-z0-9][a-z0-9+.-]*[a-z0-9+.](:[a-z0-9]+)?$ ]] \
      || { echo "not a valid package name: $n" >&2; return 1; }
  done
}
# fwupd: the id of a device is a SHA-1, or a GUID.
id_dispositivi() {
  local d
  for d in "$@"; do
    [[ $d =~ ^[0-9a-fA-F][0-9a-fA-F-]{7,63}$ ]] || { echo "not a valid device: $d" >&2; return 1; }
  done
}

safe_name() { case "$1" in (''|*/*|*..*) echo "not a valid name" >&2; exit 2;; esac; }

# ⚠️ Un percorso che arriva da fuori, e qui siamo root: deve essere assoluto e
# deve essere un FILE. Una cartella, un dispositivo o un percorso che non esiste
# non devono nemmeno arrivare ad apt.
percorso_sicuro() {
  case "$1" in (/*) ;; (*) echo "not an absolute path: $1" >&2; return 1;; esac
  [ -f "$1" ] || { echo "not a file: $1" >&2; return 1; }
  return 0
}

tx_attiva() { systemctl is-active --quiet "${UNITA}.service"; }

scrivi_stato() {   # scrivi_stato <stato> <rc> <azione...>
  local st="$1" rc="$2" az; shift 2
  # a quote in the name of a file must not break the JSON: the window would not
  # read the end of the transaction, and would wait for it for ever
  az=${*//\\/\\\\}; az=${az//\"/\\\"}; az=${az//[[:cntrl:]]/ }
  printf '{"stato":"%s","rc":%s,"azione":"%s","quando":%s}\n' \
         "$st" "$rc" "$az" "$(date +%s)" > "$TXJSON.nuovo"
  chmod 0644 "$TXJSON.nuovo"
  mv -f "$TXJSON.nuovo" "$TXJSON"
}

# ⚠️ L'AGGIORNAMENTO NON DEVE MORIRE CON LA FINESTRA.
# Prima l'apt era un processo figlio della finestra, con la sua uscita in una
# pipe: bastava che la finestra morisse — e muore facile, visto che
# l'aggiornamento sostituisce sotto di lei le librerie Qt — perché la pipe si
# chiudesse e l'apt se ne andasse a metà strada, lasciando dpkg in mezzo al
# guado. Qui il lavoro parte in un'unità systemd transitoria, che non è figlia
# di nessuno: la finestra lo GUARDA leggendo il registro.
tx_start() {   # tx_start <azione> [argomenti...]
  [ $# -ge 1 ] || { echo "no action given"; exit 2; }
  if tx_attiva; then echo "a transaction is already running"; exit 3; fi
  : > "$REGISTRO"; chmod 0644 "$REGISTRO"
  scrivi_stato in-corso null "$@"
  if command -v systemd-run >/dev/null 2>&1; then
    # --collect: se l'unità di ieri è rimasta lì fallita, systemd la raccoglie
    # invece di rifiutarsi di riusare il nome.
    systemd-run --quiet --collect --unit="$UNITA" --service-type=exec \
      --property=StandardOutput=append:"$REGISTRO" \
      --property=StandardError=append:"$REGISTRO" \
      "$ESECUTORE" "$@" \
      || { scrivi_stato finita 1 "$@"; echo "systemd-run refused"; exit 1; }
  else
    # Ripiego per un sistema senza systemd: setsid stacca comunque il processo
    # dalla sessione, che è l'unica cosa che conta qui.
    setsid nohup "$ESECUTORE" "$@" >> "$REGISTRO" 2>&1 < /dev/null &
  fi
  echo "started: $*"
}

# ⚠️ LE INSTALLAZIONI FLATPAK SONO DUE, e questa transazione gira da root.
# Quella di sistema sta in /var/lib/flatpak; ogni utente puo' averne una sua in
# ~/.local/share/flatpak, ed e' li' che finiscono gli emulatori installati dai
# nostri script. Da root quella non si vede: `flatpak update` dice «Nothing to
# update» e le stesse righe restano nell'elenco per sempre. Quindi si fa il giro
# degli utenti che ne hanno una e si aggiorna la loro, come loro.
per_ogni_flatpak_utente() {   # per_ogni_flatpak_utente <comando flatpak...>
  local d u h rc=0
  for d in /home/*/.local/share/flatpak; do
    [ -d "$d/app" ] || continue
    h=${d%/.local/share/flatpak}
    u=$(stat -c %U "$d" 2>/dev/null) || continue
    id "$u" >/dev/null 2>&1 || continue
    # ⚠️ XDG_RUNTIME_DIR via: da root punta a /run/user/0, che l'utente non
    # puo' scrivere, e dconf riempie il registro di CRITICAL a ogni giro.
    runuser -u "$u" -- env -u XDG_RUNTIME_DIR HOME="$h" "$@" || rc=$?
  done
  return $rc
}

# Il lavoro vero. Lo chiama systemd (o il ripiego qui sopra), mai l'utente.
esegui_azione() {
  local AZIONE="${1:-}"; shift || true
  local RC=0
  case "$AZIONE" in
    elenchi)
      apt-get "${ATTESA[@]}" update || RC=$?
      if command -v flatpak >/dev/null 2>&1; then
        flatpak update --appstream -y || true
        per_ogni_flatpak_utente flatpak --user update --appstream -y
      fi
      ;;
    aggiorna)
      # An update cut short (power, a crash) leaves dpkg halfway, and then apt
      # refuses everything until this is done. With nothing to finish it is a no-op.
      dpkg --force-confdef --force-confold --configure -a || true
      apt-get "${ATTESA[@]}" update || RC=$?
      apt-get "${APTOPT[@]}" full-upgrade || RC=$?
      if command -v flatpak >/dev/null 2>&1; then
        flatpak update -y --noninteractive || RC=$?
        # ⚠️ E POI SI TOGLIE QUELLO CHE NON SERVE PIU' A NESSUNO. Un runtime
        # abbandonato da chi lo usava non si aggiorna e non se ne va: resta
        # nell'elenco degli aggiornamenti a ogni giro, e da fuori sembra un
        # pacchetto che non riesce ad aggiornarsi. flatpak toglie solo cio' da
        # cui non dipende piu' niente, quindi qui non si perde nulla di vivo.
        flatpak uninstall --unused -y --noninteractive || true
        per_ogni_flatpak_utente flatpak --user update -y --noninteractive || RC=$?
        per_ogni_flatpak_utente flatpak --user uninstall --unused -y --noninteractive
      fi
      if command -v snap >/dev/null 2>&1; then
        snap refresh || true   # snap dice "no updates" con uscita diversa da 0
      fi
      ;;
    installa)
      [ $# -ge 1 ] || { echo "no package given"; exit 2; }
      nomi_pacchetto "$@" || exit 2
      apt-get "${ATTESA[@]}" update || true
      apt-get "${APTOPT[@]}" install "$@" || RC=$?
      ;;
    rimuovi)
      [ $# -ge 1 ] || { echo "no package given"; exit 2; }
      nomi_pacchetto "$@" || exit 2
      apt-get "${APTOPT[@]}" purge "$@" || RC=$?
      apt-get "${APTOPT[@]}" autoremove || true
      ;;
    firmware)
      # ⚠️ Il firmware si aggiorna UNO alla volta e solo se richiesto per id.
      # Non è un pacchetto: se va storto non si reinstalla, si cambia scheda.
      [ $# -ge 1 ] || { echo "no device given"; exit 2; }
      id_dispositivi "$@" || exit 2
      for d in "$@"; do
        fwupdmgr update "$d" -y --no-reboot-check || RC=$?
      done
      ;;
    deb)
      # Un pacchetto scaricato a mano. ⚠️ Non viene dai nostri repository e
      # nessuna delle nostre chiavi lo ha firmato: per questo ci si arriva da
      # skillfish-hub-local, che la password la chiede sempre.
      [ $# -ge 1 ] || { echo "no file given"; exit 2; }
      percorso_sicuro "$1" || exit 2
      apt-get "${APTOPT[@]}" install "$1" || RC=$?
      ;;
    flatpakref)
      [ $# -ge 1 ] || { echo "no file given"; exit 2; }
      percorso_sicuro "$1" || exit 2
      flatpak install -y --noninteractive --system --from "$1" || RC=$?
      ;;
    flatpakrepo)
      [ $# -ge 1 ] || { echo "no file given"; exit 2; }
      percorso_sicuro "$1" || exit 2
      NOME=$(basename "$1"); NOME="${NOME%.flatpakrepo}"
      # ⚠️ Il nome del remote viene dal nome del file: si tiene solo ciò che è
      # innocuo, perché finisce in un percorso sotto /var/lib.
      NOME=$(printf '%s' "$NOME" | tr -cd 'A-Za-z0-9_-')
      [ -n "$NOME" ] || NOME=repo
      flatpak remote-add --if-not-exists --system --from "$NOME" "$1" || RC=$?
      ;;
    flatpakbundle)
      [ $# -ge 1 ] || { echo "no file given"; exit 2; }
      percorso_sicuro "$1" || exit 2
      flatpak install -y --noninteractive --system --bundle "$1" || RC=$?
      ;;
    *) echo "azione sconosciuta: $AZIONE"; exit 2 ;;
  esac
  # Il conteggio si rifà SEMPRE a fine transazione, così il numero accanto ad
  # «Aggiornamenti» è vero appena finito invece che vecchio di un giorno.
  #
  # ⚠️ Si chiama la funzione, e con «dentro». Prima qui si lanciava
  # skillfish-hub-helper conta, che si tira dietro il controllo «c'è una
  # transazione in corso? allora non conto» — e la transazione in corso è
  # QUESTA. Il conteggio si tirava indietro ogni volta e il numero restava
  # quello del giorno prima, senza che niente segnalasse l'errore.
  conta_aggiornamenti dentro >/dev/null 2>&1 || true
  scrivi_stato finita "$RC" "$AZIONE" "$@"
  exit "$RC"
}

conta_aggiornamenti() {   # conta_aggiornamenti [dentro]
  # ⚠️ Se una transazione sta girando NON si tocca apt: il lock è suo, e
  # aspettarlo qui vorrebbe dire un timer appeso per mezz'ora. L'eccezione è la
  # chiamata che arriva dalla fine della transazione stessa, quando apt ha già
  # finito e il lock è libero: lì il conteggio è proprio quello che serve.
  if [ "${1:-}" != dentro ] && tx_attiva; then
    echo "a transaction is running: not counting"; exit 0
  fi
  apt-get "${ATTESA[@]}" update >/dev/null 2>&1 || true
  APT=$(apt-get -s full-upgrade 2>/dev/null | grep -c '^Inst ')
  FLAT=0; SNAP=0; FW=0
  if command -v flatpak >/dev/null 2>&1; then
    # ⚠️ PRIMA SI RINFRESCA LA COPIA LOCALE. `remote-ls --updates` risponde
    # dalla cache appstream: se e' vecchia elenca aggiornamenti che non
    # esistono piu', `flatpak update` giustamente non li tocca, e l'utente vede
    # righe che non se ne vanno mai.
    flatpak update --appstream -y >/dev/null 2>&1 || true
    FLAT=$(flatpak --system remote-ls --updates --columns=application 2>/dev/null | grep -cv '^Application ID$')
    # ⚠️ e quelle dell'utente, che da root non si contano da sole
    for _d in /home/*/.local/share/flatpak; do
      [ -d "$_d/app" ] || continue
      _h=${_d%/.local/share/flatpak}
      _u=$(stat -c %U "$_d" 2>/dev/null) || continue
      id "$_u" >/dev/null 2>&1 || continue
      _n=$(runuser -u "$_u" -- env -u XDG_RUNTIME_DIR HOME="$_h" flatpak --user remote-ls --updates --columns=application 2>/dev/null | grep -cv '^Application ID$')
      FLAT=$((FLAT + _n))
    done
  fi
  if command -v snap >/dev/null 2>&1; then
    SNAP=$(snap refresh --list 2>/dev/null | tail -n +2 | grep -c .)
  fi
  if command -v fwupdmgr >/dev/null 2>&1; then
    fwupdmgr refresh --force >/dev/null 2>&1 || true
    FW=$(fwupdmgr get-updates --json 2>/dev/null | grep -c '"DeviceId"')
  fi
  printf '{"quando":%s,"apt":%s,"flatpak":%s,"snap":%s,"firmware":%s}\n' \
         "$(date +%s)" "$APT" "$FLAT" "$SNAP" "$FW" > "$CONTEGGIO"
  chmod 0644 "$CONTEGGIO"
  cat "$CONTEGGIO"
}

repo_aggiungi() {   # repo_aggiungi <nome> <base64 del file .sources>
  local NAME="${1:-}" B64="${2:-}"
  safe_name "$NAME"
  local F="${SRCDIR}/${NAME}.sources" RC=0
  # never over one that is there: "debian" would take the place of Debian's
  [ ! -e "$F" ] || { echo "repo-add ${NAME}: already there" >&2; exit 1; }
  # apt does not read a file with this ending: a source written halfway never counts
  printf '%s' "$B64" | base64 -d > "$F.nuovo" && [ -s "$F.nuovo" ] \
    || { rm -f "$F.nuovo"; echo "not a valid source: ${NAME}" >&2; exit 1; }
  chmod 0644 "$F.nuovo"; mv -f "$F.nuovo" "$F"
  # The result is that of apt: with a wrong address or a missing key it used to
  # say OK, and the repository gave nothing.
  # Asked for this source alone, and taken away if it does not answer: a dead
  # address left there would give an error at every update from then on.
  apt-get "${ATTESA[@]}" update -o Dir::Etc::sourcelist="$F" -o Dir::Etc::sourceparts=/dev/null \
    -o APT::Get::List-Cleanup=0 -o APT::Update::Error-Mode=any || RC=$?
  [ "$RC" -eq 0 ] || { rm -f "$F"; echo "repo-add ${NAME}: apt rc=$RC" >&2; exit "$RC"; }
  echo "OK repo-add ${NAME}"
}

repo_togli() {   # repo_togli <nome>
  local NAME="${1:-}"
  safe_name "$NAME"
  rm -f "${SRCDIR}/${NAME}.sources" "${SRCDIR}/${NAME}.list"
  apt-get "${ATTESA[@]}" update || true
  echo "OK repo-remove ${NAME}"
}

repo_accendi() {   # repo_accendi <nome> <0|1>
  local NAME="${1:-}" EN="${2:-1}" F
  safe_name "$NAME"
  F="${SRCDIR}/${NAME}.sources"
  [ -f "$F" ] || { echo "no such repository: ${NAME}"; exit 2; }
  # every source in the file: Debian keeps the security updates in the same one, and
  # with only the last switched off those were the ones that stopped
  awk -v v="$([ "$EN" = 1 ] && echo yes || echo no)" '
    function close_source() { if (source) print "Enabled: " v; source = 0 }
    /^[ \t]*$/ { close_source() }
    tolower($0) ~ /^enabled[ \t]*:/ { next }
    tolower($0) ~ /^types[ \t]*:/ { source = 1 }
    { print }
    END { close_source() }' "$F" > "$F.nuovo" && [ -s "$F.nuovo" ] \
    || { rm -f "$F.nuovo"; echo "repo-enable ${NAME}: the file could not be written" >&2; exit 1; }
  chmod --reference="$F" "$F.nuovo"; mv -f "$F.nuovo" "$F"
  apt-get "${ATTESA[@]}" update || true
  echo "OK repo-enable ${NAME}=${EN}"
}

chiave_aggiungi() {   # chiave_aggiungi <nome> <base64 della chiave armored>
  local NAME="${1:-}" B64="${2:-}"
  safe_name "$NAME"
  local F="${KEYDIR}/${NAME}.gpg"
  # the keys that came with a package, Debian's and ours among them, stay as they are
  if dpkg -S "$F" >/dev/null 2>&1; then echo "key-add ${NAME}: this key belongs to a package" >&2; exit 1; fi
  # a page that is not a key (a 404, say) must not replace a good one
  printf '%s' "$B64" | base64 -d | gpg --dearmor > "$F.nuovo" && [ -s "$F.nuovo" ] \
    || { rm -f "$F.nuovo"; echo "not a valid key: ${NAME}" >&2; exit 1; }
  # nor is one another repository is checked with: that one would stop working
  if [ -e "$F" ] && ! cmp -s "$F.nuovo" "$F" \
     && grep -rqsF -- "$F" "$SRCDIR" "${SRCDIR%.d}"; then
    rm -f "$F.nuovo"; echo "key-add ${NAME}: another repository uses a key with this name" >&2; exit 1
  fi
  chmod 0644 "$F.nuovo"; mv -f "$F.nuovo" "$F"
  echo "OK key-add ${NAME}"
}
