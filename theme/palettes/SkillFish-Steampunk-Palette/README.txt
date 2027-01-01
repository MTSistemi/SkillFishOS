SkillFish Steampunk - one palette and the terminal colours
==========================================================
PALETTE.md  -> all the colour codes (brass, copper, darks, accents, text)
              to reuse in GTK, Kvantum, panel, menu and so on.

TERMINALS:
  foot     ->  merge the section of  foot.ini  into your ~/.config/foot/foot.ini
  kitty    ->  copy  skillfish-steampunk.conf  to ~/.config/kitty/ and in kitty.conf:
                 include skillfish-steampunk.conf
  alacritty->  copy  skillfish-steampunk.toml  to ~/.config/alacritty/ and in alacritty.toml:
                 [general]
                 import = ["~/.config/alacritty/skillfish-steampunk.toml"]
