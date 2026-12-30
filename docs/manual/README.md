# The manuals

`guide.json` holds the user manual and the technical manual, in Italian and in English.
Three things read it: the PDFs (`build.py`), the *Guide* section of the Control Center and
the guide page of the Remote Manager.

    python3 docs/manual/build.py OUT          # the four PDFs, from what is in the repository

A step can name a picture (`shot`) and the control to press (`mark`), by its text. The
scripts that take the pictures look for that control in the real program and fail when it is
not there, so a button that changes its name does not leave the manual behind.

## Taking the pictures again

On a BC-250 with SkillFishOS, `RUN` being a folder of your choice:

    sudo python3 docs/manual/replies.py > docs/manual/replies.json     # what the helper would answer
    for l in it en; do for p in cc monitor first hud hub remote; do
      python3 docs/manual/shots.py $p $l RUN/$l; done; done
    docs/manual/desktop.sh it_IT RUN/it; docs/manual/desktop.sh en_US RUN/en
    sudo LANG=en_US.UTF-8 python3 docs/manual/web_demo.py 8499          # one per language, then from any computer:
    node docs/manual/web_shots.mjs en RUN/en BROWSER http://127.0.0.1:8499
    python3 docs/manual/keep.py RUN                                     # into docs/manual/pictures

`demo.py` holds the invented data: no picture shows a real user, address or serial number.
