# -*- mode: sh -*-
# The Hub's engine: what does the work, without deciding who may ask for it.
#
# WHY THIS FILE EXISTS
# The Hub's privileged operations go through two different programs, not one:
# skillfish-hub-helper for what comes from our repositories,
# skillfish-hub-local for files taken from outside and for adding sources.
# polkit ties the authorization to the PATH of the program, so two programs mean
# two rules: the first asks for the password once per session, the second always
# asks. The difference is the signature: what comes from our repositories is
# signed with our key, a downloaded .deb is not.
#
# ⚠️ The code, though, is only one, in here. If it were copied into the two
# programs, in six months a fix would end up in one and not the other.
#
# ⚠️ Neither program delegates to the other. If the "convenient" helper could also
# do the other's actions, calling it with the right action would be enough to
# install any .deb paying the password only once: the opposite of what we are
# doing.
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

# ⚠️ The apt options below are not decoration:
#   noninteractive + force-conf*  an apt that stops to ask about a configuration
#                                 file, with nobody to answer, stays there
#                                 forever and holds the dpkg lock.
#   Dpkg::Use-Pty=0               without a terminal the output comes in blocks
#                                 and the log is seen in jerks.
#   DPkg::Lock::Timeout           apt-daily.timer is on by default in Debian and
#                                 runs its apt-get update whenever it likes. If
#                                 it happens while the Hub is working, the lock
#                                 is its own and our transaction dies with rc 100
#                                 and an error the user can neither understand
#                                 nor avoid. Seen: 22/08/2026. With this apt
#                                 waits two minutes for the other to finish.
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
# The arguments of an action, split where "--agreed" is: before it PACCHETTI, what the
# action is about; after it CONCORDATI, what the person has accepted to lose with it.
separa_concordati() {
  PACCHETTI=(); CONCORDATI=()
  local dopo=0 a
  for a in "$@"; do
    if [ "$a" = --agreed ]; then dopo=1; continue; fi
    if [ $dopo = 1 ]; then CONCORDATI+=("$a"); else PACCHETTI+=("$a"); fi
  done
}
# apt, unless it would remove something nobody was told about (then 75, and nothing
# is touched): see apt_updates.py.
apt_concordato() {
  python3 /usr/share/skillfish/apt_updates.py --agreed "${CONCORDATI[*]-}" -- apt-get "${APTOPT[@]}" "$@"
}
# fwupd: the id of a device is a SHA-1, or a GUID.
id_dispositivi() {
  local d
  for d in "$@"; do
    [[ $d =~ ^[0-9a-fA-F][0-9a-fA-F-]{7,63}$ ]] || { echo "not a valid device: $d" >&2; return 1; }
  done
}

safe_name() { case "$1" in (''|*/*|*..*) echo "not a valid name" >&2; exit 2;; esac; }

# ⚠️ A path coming from outside, and here we are root: it must be absolute and it
# must be a FILE. A folder, a device or a path that does not exist must not even
# reach apt.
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

# ⚠️ THE UPGRADE MUST NOT DIE WITH THE WINDOW.
# apt used to be a child process of the window, with its output in a pipe: it was
# enough for the window to die — and it dies easily, since the upgrade replaces
# the Qt libraries under it — for the pipe to close and apt to quit halfway,
# leaving dpkg in the middle of the ford. Here the work starts in a transient
# systemd unit, which is nobody's child: the window WATCHES it by reading the log.
tx_start() {   # tx_start <azione> [argomenti...]
  [ $# -ge 1 ] || { echo "no action given"; exit 2; }
  if tx_attiva; then echo "a transaction is already running"; exit 3; fi
  : > "$REGISTRO"; chmod 0644 "$REGISTRO"
  scrivi_stato in-corso null "$@"
  if command -v systemd-run >/dev/null 2>&1; then
    # --collect: if yesterday's unit was left there failed, systemd collects it
    # instead of refusing to reuse the name.
    systemd-run --quiet --collect --unit="$UNITA" --service-type=exec \
      --property=StandardOutput=append:"$REGISTRO" \
      --property=StandardError=append:"$REGISTRO" \
      "$ESECUTORE" "$@" \
      || { scrivi_stato finita 1 "$@"; echo "systemd-run refused"; exit 1; }
  else
    # Fallback for a system without systemd: setsid still detaches the process
    # from the session, which is the only thing that matters here.
    setsid nohup "$ESECUTORE" "$@" >> "$REGISTRO" 2>&1 < /dev/null &
  fi
  echo "started: $*"
}

# ⚠️ THERE ARE TWO FLATPAK INSTALLATIONS, and this transaction runs as root.
# The system one is in /var/lib/flatpak; each user may have their own in
# ~/.local/share/flatpak, and that is where the emulators installed by our scripts
# end up. Root does not see it: `flatpak update` says «Nothing to update» and the
# same lines stay in the list forever. So we go through the users who have one
# and update theirs, as them.
per_ogni_flatpak_utente() {   # per_ogni_flatpak_utente <comando flatpak...>
  local d u h rc=0
  for d in /home/*/.local/share/flatpak; do
    [ -d "$d/app" ] || continue
    h=${d%/.local/share/flatpak}
    u=$(stat -c %U "$d" 2>/dev/null) || continue
    id "$u" >/dev/null 2>&1 || continue
    # ⚠️ XDG_RUNTIME_DIR removed: from root it points to /run/user/0, which the
    # user cannot write, and dconf fills the log with CRITICAL every time.
    runuser -u "$u" -- env -u XDG_RUNTIME_DIR HOME="$h" "$@" || rc=$?
  done
  return $rc
}

# The real work. Called by systemd (or the fallback above), never by the user.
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
      separa_concordati "$@"
      nomi_pacchetto ${CONCORDATI[@]+"${CONCORDATI[@]}"} || exit 2
      apt-get "${ATTESA[@]}" update || RC=$?
      # ... and packages unpacked without what they need. Never by removing: that
      # is for the person to decide.
      apt-get "${APTOPT[@]}" --no-remove --fix-broken install || true
      apt_concordato full-upgrade || RC=$?
      if command -v flatpak >/dev/null 2>&1; then
        flatpak update -y --noninteractive || RC=$?
        # ⚠️ AND THEN REMOVE WHAT NOBODY NEEDS ANY MORE. A runtime abandoned by
        # whoever used it does not update and does not go away: it stays in the
        # update list every time, and from outside it looks like a package that
        # fails to update. flatpak removes only what nothing depends on any more,
        # so nothing alive is lost here.
        flatpak uninstall --unused -y --noninteractive || true
        per_ogni_flatpak_utente flatpak --user update -y --noninteractive || RC=$?
        per_ogni_flatpak_utente flatpak --user uninstall --unused -y --noninteractive
      fi
      if command -v snap >/dev/null 2>&1; then
        snap refresh || true   # snap says "no updates" with an exit code other than 0
      fi
      ;;
    installa)
      separa_concordati "$@"
      [ ${#PACCHETTI[@]} -ge 1 ] || { echo "no package given"; exit 2; }
      nomi_pacchetto "${PACCHETTI[@]}" ${CONCORDATI[@]+"${CONCORDATI[@]}"} || exit 2
      apt-get "${ATTESA[@]}" update || true
      apt_concordato install "${PACCHETTI[@]}" || RC=$?
      ;;
    rimuovi)
      [ $# -ge 1 ] || { echo "no package given"; exit 2; }
      nomi_pacchetto "$@" || exit 2
      apt-get "${APTOPT[@]}" purge "$@" || RC=$?
      apt-get "${APTOPT[@]}" autoremove || true
      ;;
    firmware)
      # ⚠️ Firmware is updated ONE at a time and only if requested by id.
      # It is not a package: if it goes wrong you do not reinstall, you replace
      # the board.
      [ $# -ge 1 ] || { echo "no device given"; exit 2; }
      id_dispositivi "$@" || exit 2
      for d in "$@"; do
        fwupdmgr update "$d" -y --no-reboot-check || RC=$?
      done
      ;;
    deb)
      # A package downloaded by hand. ⚠️ It does not come from our repositories
      # and none of our keys signed it: that is why you get here from
      # skillfish-hub-local, which always asks for the password.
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
      # ⚠️ The remote name comes from the file name: only what is harmless is
      # kept, because it ends up in a path under /var/lib.
      NOME=$(printf '%s' "$NOME" | tr -cd 'A-Za-z0-9_-')
      [ -n "$NOME" ] || NOME=repo
      flatpak remote-add --if-not-exists --system --from "$NOME" "$1" || RC=$?
      ;;
    flatpakbundle)
      [ $# -ge 1 ] || { echo "no file given"; exit 2; }
      percorso_sicuro "$1" || exit 2
      flatpak install -y --noninteractive --system --bundle "$1" || RC=$?
      ;;
    *) echo "unknown action: $AZIONE"; exit 2 ;;
  esac
  # The count is ALWAYS redone at the end of a transaction, so the number next to
  # «Aggiornamenti» is true right after instead of a day old.
  #
  # ⚠️ The function is called, and with «dentro». It used to run
  # skillfish-hub-helper conta here, which brings along the check «is a
  # transaction running? then I do not count» — and the running transaction is
  # THIS one. The count backed out every time and the number stayed that of the
  # day before, with nothing reporting the error.
  conta_aggiornamenti dentro >/dev/null 2>&1 || true
  scrivi_stato finita "$RC" "$AZIONE" "$@"
  exit "$RC"
}

conta_aggiornamenti() {   # conta_aggiornamenti [dentro]
  # ⚠️ If a transaction is running apt is NOT touched: the lock is its own, and
  # waiting for it here would mean a timer hanging for half an hour. The exception
  # is the call coming from the end of the transaction itself, when apt has
  # already finished and the lock is free: there the count is exactly what is
  # needed.
  if [ "${1:-}" != dentro ] && tx_attiva; then
    echo "a transaction is running: not counting"; exit 0
  fi
  apt-get "${ATTESA[@]}" update >/dev/null 2>&1 || true
  APT=$(python3 /usr/share/skillfish/apt_updates.py 2>/dev/null | grep -c .)
  FLAT=0; SNAP=0; FW=0
  if command -v flatpak >/dev/null 2>&1; then
    # ⚠️ THE LOCAL COPY IS REFRESHED FIRST. `remote-ls --updates` answers from the
    # appstream cache: if it is old it lists updates that no longer exist,
    # `flatpak update` rightly does not touch them, and the user sees lines that
    # never go away.
    flatpak update --appstream -y >/dev/null 2>&1 || true
    FLAT=$(flatpak --system remote-ls --updates --columns=application 2>/dev/null | grep -cv '^Application ID$')
    # ⚠️ and the user's ones, which root does not count by itself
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

repo_aggiungi() {   # repo_aggiungi <name> <base64 of the .sources file>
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

repo_togli() {   # repo_togli <name>
  local NAME="${1:-}"
  safe_name "$NAME"
  rm -f "${SRCDIR}/${NAME}.sources" "${SRCDIR}/${NAME}.list"
  apt-get "${ATTESA[@]}" update || true
  echo "OK repo-remove ${NAME}"
}

repo_accendi() {   # repo_accendi <name> <0|1>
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

chiave_aggiungi() {   # chiave_aggiungi <name> <base64 of the armored key>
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
