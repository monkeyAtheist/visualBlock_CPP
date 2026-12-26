"""Un faux client OpenSSH, pour les essais de SSH (0.37) : il tient lieu de `ssh` et de `scp`, sans réseau.

Il lit sa ligne de commande comme le font ssh et scp, s'authentifie comme eux (une clé donnée par -i, ou un mot
de passe demandé au programme que désigne SSH_ASKPASS), puis exécute la commande « à distance » sur cette
machine, dans le dossier FAUX_SSH_HOME, ou y copie les fichiers. Ses messages d'erreur sont ceux d'OpenSSH, et
son code de sortie aussi : celui de la commande, ou 255 quand la connexion échoue.

Ce n'est pas OpenSSH : il dit seulement ce que la documentation d'OpenSSH dit de lui. Ce qu'il permet de
vérifier, c'est ce que le programme lui passe (arguments, environnement, entrée) et ce qu'il fait de ses
réponses.

    installe(dossier)   écrit dans `dossier` deux lanceurs, `ssh` et `scp`, à mettre en tête de PATH

Son monde se règle par l'environnement :
    FAUX_SSH_HOME       le dossier du compte distant (commandes et chemins relatifs en partent)
    FAUX_SSH_JOURNAL    un fichier où chaque appel ajoute une ligne JSON (ce qu'il a reçu)
    FAUX_SSH_VERSION    ce que répond « ssh -V » (par défaut une 9.6)
    FAUX_SSH_KEY        le fichier de la clé que le compte accepte
    FAUX_SSH_PHRASE     la phrase secrète de cette clé, si elle en a une
    FAUX_SSH_PASSWORD   le mot de passe du compte (par défaut « framboise »)
    FAUX_SSH_KNOWN      le fichier des hôtes connus ; sans lui, tous les hôtes sont connus
    FAUX_SSH_LENT       des secondes à attendre une fois connecté, avant de faire quoi que ce soit

Les hôtes : « inconnu.test » ne se résout pas, « refuse.test » refuse la connexion, « muet.test » ne répond pas,
« change.test » a changé de clé, « question.test » pose une question par oui ou par non ; tout autre répond, et
n'est connu qu'une fois accepté.
"""
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import time

VERSION = "OpenSSH_9.6p1 Faux-1, OpenSSL 3.0.13 30 Jan 2024"
AVEC_ARGUMENT = set("bcDEeFIiJLlmOoPpQRSWw")   # les options de ssh et de scp qui prennent un argument


def installe(dossier):
    """Écrit les lanceurs `ssh` et `scp` dans le dossier, et rend son chemin."""
    os.makedirs(dossier, exist_ok=True)
    ici = os.path.abspath(__file__)
    for nom in ("ssh", "scp"):
        chemin = os.path.join(dossier, nom)
        with open(chemin, "w", encoding="utf-8") as f:
            f.write('#!/bin/sh\nexec "%s" "%s" %s "$@"\n' % (sys.executable, ici, nom))
        os.chmod(chemin, os.stat(chemin).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return dossier


def dit(texte):
    sys.stderr.write(texte + "\n")
    sys.stderr.flush()


def echec(texte, code=255):
    dit(texte)
    sys.exit(code)


def version():
    texte = os.environ.get("FAUX_SSH_VERSION", VERSION)
    m = re.search(r"OpenSSH_(?:for_Windows_)?(\d+)\.(\d+)", texte)
    return texte, (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def lit_la_ligne(arguments):
    """Les options et ce qui les suit, à la façon de getopt : les options s'arrêtent au premier argument qui
    n'en est pas une, ou à « -- »."""
    options, reglages, reste = [], {}, []
    k = 0
    while k < len(arguments):
        a = arguments[k]
        if a == "--":
            reste = arguments[k + 1:]
            break
        if not a.startswith("-") or a == "-":
            reste = arguments[k:]
            break
        lettre = a[1]
        if lettre in AVEC_ARGUMENT:
            valeur = a[2:] if len(a) > 2 else arguments[k + 1]
            k += 1 if len(a) > 2 else 2
            if lettre == "o":
                nom, _, v = valeur.partition("=")
                reglages[nom.strip().lower()] = v.strip()
            options.append((lettre, valeur))
        else:
            for l in a[1:]:
                options.append((l, None))
            k += 1
    return options, reglages, reste


def demande(question, env):
    """Pose une question au programme que désigne SSH_ASKPASS, comme le fait ssh : rend sa réponse, ou None s'il
    n'y a personne à qui la poser, ou si le programme refuse de répondre."""
    programme = env.get("SSH_ASKPASS")
    exige = env.get("SSH_ASKPASS_REQUIRE", "").lower()
    _, (majeur, mineur) = version()
    if (majeur, mineur) < (8, 4):
        exige = ""                              # une version qui ne connaît pas SSH_ASKPASS_REQUIRE
    permis = exige == "force" or (bool(env.get("DISPLAY")) and exige != "never")
    if not programme or not permis:
        return None                             # ni programme ni terminal : personne à qui demander
    r = subprocess.run([programme, question], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, env=env)
    if r.returncode != 0:
        return None
    return r.stdout.decode("utf-8", "replace").rstrip("\r\n")


def connecte(hote, reglages, cle, env, journal):
    """La connexion et l'authentification : rend, ou finit sur le message d'OpenSSH et le code 255."""
    port = reglages.get("port", "22")
    utilisateur = reglages.get("user", "")
    journal.update({"hote": hote, "port": port, "utilisateur": utilisateur, "cle": cle, "reglages": reglages})
    strict = reglages.get("stricthostkeychecking", "ask").lower()
    mot_de_passe_permis = True
    if hote == "inconnu.test":
        echec("ssh: Could not resolve hostname inconnu.test: Name or service not known")
    if hote == "refuse.test":
        echec("ssh: connect to host refuse.test port %s: Connection refused" % port)
    if hote == "muet.test":
        time.sleep(min(float(reglages.get("connecttimeout", "30")), 30.0))
        echec("ssh: connect to host muet.test port %s: Connection timed out" % port)
    if hote == "change.test":
        dit("@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@")
        dit("@    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @")
        dit("@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@")
        dit("IT IS POSSIBLE THAT SOMEONE IS DOING SOMETHING NASTY!")
        if strict != "no":
            dit("Host key for change.test has changed and you have requested strict checking.")
            echec("Host key verification failed.")
        # Sans vérification, ssh continue, mais ne donne plus de mot de passe à un hôte qui a changé.
        dit("Password authentication is disabled to avoid man-in-the-middle attacks.")
        mot_de_passe_permis = False
    if hote == "question.test":
        reponse = demande("The authenticity of host 'question.test (192.0.2.7)' can't be established.\n"
                          "ED25519 key fingerprint is SHA256:abcdefghijklmnopqrstuvwxyz.\n"
                          "Are you sure you want to continue connecting (yes/no/[fingerprint])? ", env)
        journal["reponse a la question"] = reponse
        if reponse != "yes":
            echec("Host key verification failed.")
    # Un hôte encore inconnu : accepté et retenu, refusé, ou sans importance, selon StrictHostKeyChecking.
    connus_chemin = env.get("FAUX_SSH_KNOWN")
    if connus_chemin and hote not in ("change.test", "question.test"):
        connus = open(connus_chemin, encoding="utf-8").read().split() if os.path.exists(connus_chemin) else []
        if hote not in connus:
            if strict in ("yes", "ask"):
                dit("No ED25519 host key is known for %s and you have requested strict checking." % hote)
                echec("Host key verification failed.")
            with open(connus_chemin, "a", encoding="utf-8") as f:
                f.write(hote + "\n")
    qui = (utilisateur or "pi") + "@" + hote
    if utilisateur not in ("", "pi"):
        echec("%s: Permission denied (publickey,password)." % qui)
    par_lots = reglages.get("batchmode", "no").lower() == "yes"
    bonne_cle = env.get("FAUX_SSH_KEY", "")
    phrase = env.get("FAUX_SSH_PHRASE", "")
    if cle and bonne_cle and os.path.abspath(cle) == os.path.abspath(bonne_cle) and reglages.get("pubkeyauthentication", "yes").lower() != "no":
        if not phrase:
            return
        if not par_lots:
            journal["question"] = "Enter passphrase for key '%s': " % cle
            if demande(journal["question"], env) == phrase:
                return
    if par_lots or not mot_de_passe_permis:
        echec("%s: Permission denied (publickey,password)." % qui)
    essais = int(reglages.get("numberofpasswordprompts", "3"))
    journal["essais"] = essais
    for k in range(essais):
        journal["question"] = "%s's password: " % qui
        reponse = demande(journal["question"], env)
        if reponse is None:
            break
        if reponse == env.get("FAUX_SSH_PASSWORD", "framboise"):
            return
        if k + 1 < essais:
            dit("Permission denied, please try again.")
    echec("%s: Permission denied (publickey,password)." % qui)


def traine(env):
    if env.get("FAUX_SSH_LENT"):
        time.sleep(float(env["FAUX_SSH_LENT"]))


def note(journal):
    chemin = os.environ.get("FAUX_SSH_JOURNAL")
    if chemin:
        with open(chemin, "a", encoding="utf-8") as f:
            f.write(json.dumps(journal, ensure_ascii=False) + "\n")


def ssh(arguments):
    env = dict(os.environ)
    journal = {"programme": "ssh", "arguments": arguments, "demande": {k: env.get(k) for k in ("SSH_ASKPASS", "SSH_ASKPASS_REQUIRE", "DISPLAY")},
               "secret present": "FILAIRE_SSH_SECRET" in env}
    try:
        options, reglages, reste = lit_la_ligne(arguments)
        if ("V", None) in options:
            dit(version()[0])
            return 0
        if not reste:
            echec("usage: ssh [-46AaCfGgKkMNnqsTtVvXxYy] destination [command]")
        hote, commande = reste[0], reste[1:]
        # Comme ssh, les options peuvent suivre l'hôte : un premier mot de commande qui commence par un tiret en serait une.
        while commande and commande[0].startswith("-") and commande[0] != "--":
            autres, plus, commande = lit_la_ligne(commande)
            options += autres
            reglages.update(plus)
        if commande[:1] == ["--"]:
            commande = commande[1:]
        if "@" in hote:
            utilisateur, _, hote = hote.rpartition("@")
            reglages.setdefault("user", utilisateur)
        for lettre, valeur in options:
            if lettre == "p":
                reglages["port"] = valeur
            if lettre == "l":
                reglages["user"] = valeur
        cle = next((v for l, v in options if l == "i"), "")
        journal["sans terminal"] = ("T", None) in options
        journal["commande"] = commande
        connecte(hote, reglages, cle, env, journal)
    finally:
        note(journal)
    traine(env)
    maison = env.get("FAUX_SSH_HOME") or os.getcwd()
    distant = dict(env, FAUX_SSH_DISTANT="1")
    for nom in ("FILAIRE_SSH_SECRET", "FILAIRE_SSH_ASKPASS", "SSH_ASKPASS", "SSH_ASKPASS_REQUIRE", "FAUX_SSH_PASSWORD", "FAUX_SSH_PHRASE"):
        distant.pop(nom, None)                  # l'autre machine n'a rien de l'environnement d'ici
    # L'interpréteur du compte, et ce qu'il lance, dans un groupe à eux : arrêter ce programme les arrête aussi,
    # et rien ne reste derrière un essai.
    p = subprocess.Popen(["/bin/sh", "-c", " ".join(commande)] if commande else ["/bin/sh"], cwd=maison, env=distant, start_new_session=True)

    def arret(*_):
        try:
            os.killpg(p.pid, signal.SIGTERM)
        except OSError:
            pass
        os._exit(255)

    signal.signal(signal.SIGTERM, arret)
    return p.wait()


def scp(arguments):
    env = dict(os.environ)
    journal = {"programme": "scp", "arguments": arguments, "demande": {k: env.get(k) for k in ("SSH_ASKPASS", "SSH_ASKPASS_REQUIRE", "DISPLAY")}}
    try:
        options, reglages, reste = lit_la_ligne(arguments)
        if len(reste) != 2:
            echec("usage: scp [-346ABCOpqRrsTv] [-c cipher] [-F ssh_config] [-i identity_file] source ... target", 1)
        for lettre, valeur in options:
            if lettre == "P":
                reglages["port"] = valeur
        cle = next((v for l, v in options if l == "i"), "")
        recursif = ("r", None) in options

        def distant(chemin):
            """(hôte, chemin sur cette machine) si le chemin est de la forme « hôte:chemin », sinon None."""
            m = re.match(r"^(\[[^\]]+\]|[^/:\\]+):(.*)$", chemin)
            if not m or re.match(r"^[A-Za-z]:[\\/]", chemin):
                return None
            hote = m.group(1).strip("[]")
            if "@" in hote:
                utilisateur, _, hote = hote.rpartition("@")
                reglages.setdefault("user", utilisateur)
            maison = env.get("FAUX_SSH_HOME") or os.getcwd()
            return hote, m.group(2) if os.path.isabs(m.group(2)) else os.path.join(maison, m.group(2))

        source, cible = distant(reste[0]), distant(reste[1])
        if (source is None) == (cible is None):
            echec("scp: un seul des deux chemins est sur l'hôte, dans ces essais", 1)
        hote = (source or cible)[0]
        journal["sens"] = "vers l'hôte" if cible else "depuis l'hôte"
        try:
            connecte(hote, reglages, cle, env, journal)
        except SystemExit:
            echec("scp: Connection closed")     # ce que scp ajoute quand ssh n'a pas pu se connecter
        traine(env)
        de = source[1] if source else reste[0]
        vers = cible[1] if cible else reste[1]
        journal.update({"de": de, "vers": vers, "recursif": recursif})
        if not os.path.exists(de):
            echec("scp: %s: No such file or directory" % (reste[0].split(":", 1)[1] if source else de), 1)
        if os.path.isdir(de):
            if not recursif:
                echec("scp: %s: not a regular file" % de, 1)
            arrivee = os.path.join(vers, os.path.basename(de.rstrip("/"))) if os.path.isdir(vers) else vers
            shutil.copytree(de, arrivee, dirs_exist_ok=True)
        else:
            if not os.path.isdir(vers) and not os.path.isdir(os.path.dirname(vers) or "."):
                echec("scp: %s: No such file or directory" % vers, 1)
            shutil.copy(de, os.path.join(vers, os.path.basename(de)) if os.path.isdir(vers) else vers)
        return 0
    finally:
        note(journal)


if __name__ == "__main__":
    sys.exit(ssh(sys.argv[2:]) if sys.argv[1] == "ssh" else scp(sys.argv[2:]))
