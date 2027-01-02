# Sourced by startplasma. The home of every user names the brass widgets in a variable
# (environment.d/20-theme.conf), for the programs opened outside Plasma. In Plasma it
# beats the chosen theme: every program stayed brown until the next login. Empty, each
# one asks the theme and changes while it is open. A value the user wrote is left alone.
_sf_set=$(env; timeout 5 systemctl --user show-environment 2>/dev/null)
case $_sf_set in *QT_STYLE_OVERRIDE=kvantum*) export QT_STYLE_OVERRIDE= ;; esac
# Until 26.12.7 a dark GTK was named there too. With that variable, empty or not, the
# GNOME programs leave their own style sheet out and look broken: the line goes, and
# the services of the session forget it now instead of at the next login.
case $_sf_set in *GTK_THEME=Adwaita-dark*)
    _sf_file="${XDG_CONFIG_HOME:-$HOME/.config}/environment.d/20-theme.conf"
    if grep -qx 'GTK_THEME=Adwaita-dark' "$_sf_file" 2>/dev/null; then
        sed -i --follow-symlinks '/^GTK_THEME=Adwaita-dark$/d' "$_sf_file" && timeout 5 systemctl --user daemon-reload 2>/dev/null
    fi
    unset GTK_THEME _sf_file ;;
esac
unset _sf_set

# The pointer is read from a variable too, and that one has to have a name in it.
_sf_cursor() {
    for _sf_dir in "${XDG_CONFIG_HOME:-$HOME/.config}" "${XDG_CONFIG_HOME:-$HOME/.config}/kdedefaults"; do
        [ -r "$_sf_dir/kcminputrc" ] || continue
        _sf_value=$(sed -n '/^\[Mouse\]$/,/^\[/s/^cursorTheme=//p' "$_sf_dir/kcminputrc" | head -n 1)
        [ -z "$_sf_value" ] || { printf %s "$_sf_value"; return; }
    done
}
_sf_value=$(_sf_cursor)
[ -z "$_sf_value" ] || export XCURSOR_THEME="$_sf_value"
unset _sf_value _sf_dir
unset -f _sf_cursor
