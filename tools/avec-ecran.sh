#!/bin/bash
# Lance la commande donnée sur un écran de 1280 × 800 qui n'existe pas (Xvfb), tenu par un gestionnaire de fenêtres
# (openbox) : sans lui, une fenêtre ne s'agrandit pas et ne passe pas en plein écran. Pour regarder un programme à IHM ou
# l'éditeur « pour de bon » sur une machine sans écran ; « import -window root image.png » (ImageMagick) y prend une capture.
#   tools/avec-ecran.sh <commande> [arguments…]
exec xvfb-run -a -s "-screen 0 1280x800x24" bash -c 'openbox >/dev/null 2>&1 & sleep 0.7; "$@"' _ "$@"
