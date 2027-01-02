# Sourced by startplasma. The home of every user names the brass widgets and a dark
# GTK in two variables (environment.d/20-theme.conf), for the programs opened outside
# Plasma. In Plasma those variables beat the chosen theme: every program stayed brown,
# or dark, until the next login. Empty, each one asks the theme, and the Qt ones
# change while they are open. A value the user wrote is left alone.
_sf_set=$(env; timeout 5 systemctl --user show-environment 2>/dev/null)
case $_sf_set in *QT_STYLE_OVERRIDE=kvantum*) export QT_STYLE_OVERRIDE= ;; esac
case $_sf_set in *GTK_THEME=Adwaita-dark*) export GTK_THEME= ;; esac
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
