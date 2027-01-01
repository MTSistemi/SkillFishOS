# shellcheck shell=sh
# The words of our shell scripts in the language of the person who reads them.
#
#   L() { printf '%s' "$2"; }
#   [ -r /usr/local/lib/skillfish/lang.sh ] && . /usr/local/lib/skillfish/lang.sh
#   echo "$(L 'fatto' 'done')"
#   Lf 'montata in %s\n' 'mounted in %s\n' "$MNT"
#
# The line that defines L comes first on purpose: a script must work in English
# when this file is not there yet, as happens half way through an update.
#
# Italian is in the script, next to the English. The other languages come from the
# shared dictionary, whose keys are the English sentences: that is why a value goes
# in with %s and Lf, and never inside the sentence. No translation means English.
#
# The language is read once, here, so that a script may set LC_ALL=C afterwards.
case "${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" in
    it*) SF_LANG=it ;;
    de*) SF_LANG=de ;;
    es*) SF_LANG=es ;;
    fr*) SF_LANG=fr ;;
    pl*) SF_LANG=pl ;;
    pt*) SF_LANG=pt ;;
    ru*) SF_LANG=ru ;;
    uk*) SF_LANG=uk ;;
    *)   SF_LANG=en ;;
esac

L() {
    case "$SF_LANG" in
        it) printf '%s' "$1" ;;
        en) printf '%s' "$2" ;;
        *)  python3 /usr/share/skillfish/i18n.py "$SF_LANG" "$2" 2>/dev/null || printf '%s' "$2" ;;
    esac
}

# Lf 'italian format' 'English format' values...: like printf, new line included
# only if the format has it.
Lf() {
    _sf_fmt=$(L "$1" "$2"; printf x)
    shift 2
    # shellcheck disable=SC2059  # the format is ours, never something from outside
    printf "${_sf_fmt%x}" "$@"
}
