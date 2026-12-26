#!/bin/bash
# Script de préparation d'un environnement cloud de Claude Code pour Filaire.
# À coller (ou à charger par « Choose file ») dans la ligne « Setup script » de l'environnement, sur claude.ai/code.
# Il s'exécute en administrateur, avant le lancement de Claude Code, et son résultat est gardé d'une session à l'autre
# s'il finit en moins de cinq minutes environ. Il ne dépend pas du dépôt.
#
# La machine d'une session cloud a déjà GCC, Clang, cmake, Python avec pytest, Node avec ESLint, et Chrome.
# Il manque : Playwright (le module Python qui pilote Chrome), et, pour les essais facultatifs, numpy, scipy, Pillow,
# OpenCV, FFmpeg, D-Bus, un écran virtuel et son gestionnaire de fenêtres.
# Playwright n'y télécharge pas son propre Chromium : ajouter, dans « Environment variables » du même environnement,
#     FILAIRE_CHROMIUM=/usr/bin/google-chrome
# pour que les essais prennent le Chrome installé (tests/harness.py).
#
# N'a jamais été exécuté dans une session cloud à ce jour (25 décembre 2026) : écrit d'après la documentation.
export DEBIAN_FRONTEND=noninteractive
(apt-get update -q && apt-get install -y -q xvfb openbox xdotool ffmpeg dbus) || true
pip install -q playwright numpy scipy pillow opencv-python-headless \
  || pip install -q --break-system-packages playwright numpy scipy pillow opencv-python-headless \
  || true
exit 0
