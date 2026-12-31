# Continuer Filaire dans Claude Code

Écrit le 25 décembre 2026, avec la 0.62.0, pour le passage de la conversation de claude.ai à Claude Code.
Ce qui touche à Claude Code vient de sa documentation, lue ce jour-là (les liens sont à la fin) ;
**rien de ce document n'a été essayé dans Claude Code** : c'est une préparation, à corriger à l'usage.

## Ce que le dépôt apporte à Claude Code

| Fichier | À quoi il sert |
| --- | --- |
| `CLAUDE.md` | lu au début de chaque session : ce qu'est Filaire, compiler, essayer, les règles de la maison |
| `.claude/rules/*.md` | des règles par dossier (`src/`, `resources/`, `web/`, `tests/`), lues quand Claude y travaille |
| `.claude/skills/verifier/` | `/verifier` : contrôles rapides, suites d'un domaine, ou chaîne complète |
| `.claude/skills/livrer/` | `/livrer 0.63.0` : la marche à suivre d'une livraison (lancé par vous seulement) |
| `.claude/skills/format-vi/` | la marche à suivre quand un fichier de VI gagne une donnée |
| `tools/` | les outils de vérification, jusque-là hors du dépôt (`tools/README.md`) |
| `docs/etat.md` | où en est le projet, ce qui a vraiment tourné et où, ce qui est en suspens avec vous |
| `docs/feuille-de-route.md` | les lots à venir et leur contenu |
| `docs/face-avant.md` | vos demandes pour la face-avant, mot pour mot, et ce qui est décidé |
| `docs/verifications.md` | ce que chaque version a vérifié |

Les documents du Projet de claude.ai (« Programmation Visuel C/C++ ») ne sont pas visibles depuis Claude Code :
ce qu'ils disaient d'utile est maintenant dans `docs/`.

## Sur votre PC Windows

**Installer.** Dans PowerShell (pas besoin d'être administrateur) :

```
irm https://claude.ai/install.ps1 | iex
```

Puis, dans un nouveau terminal, `claude --version` doit afficher un numéro ; `claude doctor` dit si quelque chose cloche.
Autres voies : `winget install Anthropic.ClaudeCode`, ou l'application de bureau Claude, onglet « Code ».
Il faut un compte Pro, Max, Ultra, Team, Enterprise ou Console. Les processeurs x64 et ARM64 sont pris en charge.
Git pour Windows est recommandé : Claude Code s'en sert pour son outil de commandes (Bash) ; sans lui, il passe
par PowerShell.

**Ouvrir le projet.**

```
cd C:\Users\jerry\OneDrive\Bureau\code\VisualCoding\filaire
claude
```

Dans l'application de bureau : onglet « Code », environnement « Local », « Open folder… », et ce même dossier.
`CLAUDE.md` est lu d'office ; `/context all` montre ce qui a été chargé (sous « Memory files »).
Inutile de lancer `/init` : il proposerait seulement des retouches à un `CLAUDE.md` qui existe déjà.

**Ce qui s'y fait bien.** Tout ce qui demande votre Windows : compiler avec `build.bat`, lancer l'outil, essayer
un exemple, lire une erreur de votre g++ 16.1, et surtout le prochain lot — la fenêtre que le programme crée
lui-même (WebView2), qui ne s'essaie pour de bon que là.

**Ce qui ne s'y fait pas.** Les suites d'essais (`tests/`) sont écrites pour Linux ; seules celles du débogage ont été jouées
sous Windows natif (`tests/natif.py`, le 31 décembre). Trois façons de jouer les autres :
- WSL (Ubuntu) sur ce PC : dans l'application de bureau, l'environnement « WSL » ; ou Claude Code installé dans WSL
  (`curl -fsSL https://claude.ai/install.sh | bash`). Une fois : `sudo tools/installer-dependances.sh`.
  C'est là que la chaîne complète (`tools/verifier.sh`, cinq heures) a sa place.
- une session cloud (ci-dessous) pour des suites ciblées ;
- ou laisser les essais à une session Linux, et garder le PC pour ce qui est Windows.

**Git.** Votre dossier est déjà un dépôt, et il reste le vôtre : `CLAUDE.md` demande à Claude de ne valider (commit)
et de ne pousser que si vous le demandez. `tools/gitignore.exemple` propose un `.gitignore` ; à vous de voir si
`workspace/` et `Boite_a_idee.txt` doivent être dans le dépôt.

## Sur le web, avec GitHub

Une session cloud travaille sur un clone neuf du dépôt, dans une machine Ubuntu 24.04 (x86_64 ; environ 4 processeurs,
16 Go de mémoire, 30 Go de disque). Elle ne voit ni votre PC ni votre dossier : seulement ce qui est sur GitHub.

1. **Mettre le dépôt sur GitHub** (privé, si vous préférez) : créer le dépôt sur github.com, puis, dans votre dossier,
   `git remote add origin <adresse>` et `git push -u origin <votre branche>`.
2. **Relier GitHub** sur claude.ai/code (l'application GitHub de Claude, proposée à la première utilisation), puis choisir
   le dépôt.
3. **Régler l'environnement** (une fois), dans sa boîte de réglages :
   - « Setup script » : le contenu de `tools/cloud-setup.sh` (« Choose file ») ;
   - « Environment variables » : `FILAIRE_CHROMIUM=/usr/bin/google-chrome` ;
   - « Network access » : laisser « Limited », avec « Allow package managers ».
4. **Demander.** On n'a pas de terminal dans la machine : c'est Claude qui lance les commandes.
   Première demande utile : « Compile l'outil (`tools/construire.sh`), puis joue `/verifier ihm`. »

Ce que la machine a déjà : GCC, Clang, cmake, Python avec pytest, Node avec ESLint, et Chrome.
Ce que le script ajoute : Playwright, numpy, scipy, Pillow, OpenCV, FFmpeg, D-Bus, un écran virtuel.

**Limites à connaître.**
- Une session cloud se met en pause après quelques minutes d'inactivité, et ses commandes ont une durée limitée :
  on y joue des suites et `tools/controles.sh`, **pas la chaîne de cinq heures**.
- Rien de Windows : ni votre compilateur, ni Edge, ni WebView2.
- `workspace/` n'y est que si vous l'avez mis dans le dépôt.
- Playwright y pilote le Chrome de la machine au lieu de son propre Chromium : quelques essais de l'éditeur, réglés
  au pixel sur l'autre, pourraient s'en ressentir. À voir à la première passe.

On démarre une session cloud depuis claude.ai/code, l'application mobile (onglet « Code »), l'application de bureau
(environnement « Cloud ») ou le terminal (`claude --cloud`).

## Pour commencer

Trois demandes qui mettent une session sur les rails :

- « Lis `docs/etat.md` et `docs/feuille-de-route.md`, et dis-moi en dix lignes ce que tu comprends du lot 2. »
- « Compile avec `build.bat`, lance `DemoIHM`, et dis-moi ce que tu vois. » (sur le PC)
- « `/verifier rapide` » après un changement ; « `/livrer 0.63.0` » quand un lot est prêt.
- « Compile `tests/banc_fils_detaches.cpp` sans option, lance-le cinquante fois, et dis-moi si une ligne diffère de
  “200 200”. » (sur le PC) — une minute, et la seule façon de savoir si votre MinGW a le défaut des fils que la 0.62
  contourne (`docs/architecture.md` § 8, « Un fil par requête ») : sans option, ce banc détache ses fils comme Filaire
  le faisait jusqu'à la 0.61. À la main, dans PowerShell :
  `g++ -std=c++17 -O1 -static -o fils.exe tests\banc_fils_detaches.cpp`, puis `1..50 | % { .\fils.exe 200 }`.

Pour un lot entier, demander d'abord un plan (le mode plan de Claude Code), le corriger, puis laisser faire.

## Ce qui change par rapport à la conversation

- Plus d'archive à extraire : Claude Code travaille dans votre dossier. `git diff` montre ce qu'il a changé,
  et `git` permet de revenir en arrière.
- Vous voyez les commandes avant qu'elles s'exécutent, et vous pouvez les refuser.
- Les essais sous Linux ne viennent plus d'office avec chaque version : ils demandent WSL ou une session cloud.
  En échange, ce qui ne s'essayait jamais — votre Windows — est enfin sous la main.
- La mémoire d'une session à l'autre, ce sont ces fichiers : `CLAUDE.md`, `docs/etat.md`, `docs/feuille-de-route.md`.
  Les tenir à jour à chaque version (c'est dans `/livrer`). Claude Code garde aussi ses propres notes,
  hors du dépôt (`~/.claude/projects/…/memory/`).

## Sources

Documentation de Claude Code, lue le 25 décembre 2026 :

- <https://code.claude.com/docs/en/setup> — installation, systèmes pris en charge, Windows natif et WSL
- <https://code.claude.com/docs/en/quickstart> et <https://code.claude.com/docs/en/desktop-quickstart>
- <https://code.claude.com/docs/en/memory> — `CLAUDE.md`, `.claude/rules/`, la mémoire automatique
- <https://code.claude.com/docs/en/skills> — les skills
- <https://code.claude.com/docs/en/claude-code-on-the-web> et <https://code.claude.com/docs/en/cloud-environments> —
  les sessions cloud, leur machine, le script de préparation, le réseau, les limites
