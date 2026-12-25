# Sourced by startplasma. The home of every user sets QT_STYLE_OVERRIDE=kvantum
# (environment.d/20-theme.conf), and that variable beats the style of the chosen
# theme: without this, SkillFish Abyss would keep the brass widgets of Kvantum.
_sf_style=
for _sf_file in "${XDG_CONFIG_HOME:-$HOME/.config}/kdeglobals" \
                "${XDG_CONFIG_HOME:-$HOME/.config}/kdedefaults/kdeglobals"; do
    [ -n "$_sf_style" ] || [ ! -r "$_sf_file" ] || _sf_style=$(sed -n \
        '/^\[KDE\]$/,/^\[/s/^widgetStyle=//p' "$_sf_file" | head -n 1)
done
case $_sf_style in
    ''|kvantum*) ;;
    *) export QT_STYLE_OVERRIDE="$_sf_style" ;;
esac
unset _sf_style _sf_file
