# Sourced by startplasma. The home of every user sets QT_STYLE_OVERRIDE=kvantum
# and XCURSOR_THEME (environment.d), and those variables beat the chosen theme:
# without this, SkillFish Abyss would keep the brass widgets and pointer.
_sf_key() { # FILE GROUP KEY: the user's value, or else the one of the theme
    for _sf_dir in "${XDG_CONFIG_HOME:-$HOME/.config}" "${XDG_CONFIG_HOME:-$HOME/.config}/kdedefaults"; do
        [ -r "$_sf_dir/$1" ] || continue
        _sf_value=$(sed -n "/^\[$2\]\$/,/^\[/s/^$3=//p" "$_sf_dir/$1" | head -n 1)
        [ -z "$_sf_value" ] || { printf %s "$_sf_value"; return; }
    done
}
_sf_style=$(_sf_key kdeglobals KDE widgetStyle)
case $_sf_style in
    ''|kvantum*) ;;
    *) export QT_STYLE_OVERRIDE="$_sf_style" ;;
esac
_sf_style=$(_sf_key kcminputrc Mouse cursorTheme)
[ -z "$_sf_style" ] || export XCURSOR_THEME="$_sf_style"
unset _sf_style _sf_value _sf_dir
unset -f _sf_key
