"""Mise en page de l'éditeur (Playwright + Chromium) : rien ne déborde, tout se voit et se clique.

    python3 -m pytest tests/test_ui_mise_en_page.py

Le défaut d'origine (0.7.0) : le chemin du workspace, écrit sur une ligne, élargissait la colonne de
gauche dès qu'il était plus long qu'elle, et poussait les boutons de l'en-tête sous la feuille. Les
workspaces des tests, rangés dans un dossier temporaire au chemin court, ne le montraient pas.

Ici le workspace est au bout d'un chemin long, ses projets, ses VI et ses variables portent des noms
longs, et la fenêtre prend plusieurs tailles. Dans chaque état de l'éditeur, on vérifie que :
- chaque commande est dans la fenêtre, entière, et que c'est bien elle qui recevrait le clic ;
- la page ne défile pas de côté ;
- un texte coupé par des points de suspension se lit au survol (attribut title).

Et dans les diagrammes des exemples, cadre par cadre, rien n'est posé l'un sur l'autre.
"""
import os

import pytest

from harness import Server
from test_ui import app, browser  # noqa: F401

# Tailles de fenêtre, en pixels CSS : plein écran, portable, portable à 150 %, demi-écran, petite fenêtre.
VIEWPORTS = [(1920, 1080), (1366, 768), (1280, 720), (1100, 700), (1024, 640), (900, 600), (700, 560)]

DEEP = ["Utilisateur au nom plutôt long", "OneDrive - Une entreprise", "Bureau", "code", "VisualCoding", "filaire", "workspace"]
PROJECT = "Banc de test alimentation 48 V - essais de longue durée en température"
VI_LONG = "Mesure de la tension de sortie sous charge variable (moyenne glissante)"
VI_SUB = "Conversion de la tension brute du convertisseur en volts"
GLOBAL = "seuil d'alerte de la tension de sortie sous charge nominale (V)"

AUDIT = r"""
(rootSelector) => {
  const problems = [];
  const vw = window.innerWidth, vh = window.innerHeight;
  const describe = (el) => {
    if (!el) return '(rien)';
    let s = el.tagName.toLowerCase();
    if (el.id) s += '#' + el.id;
    else if (typeof el.className === 'string' && el.className) s += '.' + el.className.trim().split(/\s+/).join('.');
    const text = (el.getAttribute('aria-label') || el.textContent || el.value || '').trim().replace(/\s+/g, ' ').slice(0, 32);
    return text ? `${s} « ${text} »` : s;
  };
  const shown = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return false;
    if (getComputedStyle(el).visibility !== 'visible') return false;
    for (let p = el; p; p = p.parentElement) if (Number(getComputedStyle(p).opacity) === 0) return false;
    return true;
  };
  const root = document.querySelector(rootSelector);
  if (!root) return [`introuvable : ${rootSelector}`];

  if (document.documentElement.scrollWidth > vw + 1) {
    // Les fautifs : ce qui dépasse à droite sans être dans une zone qui coupe ou défile.
    const culprits = [];
    const walk = (el) => {
      for (const c of el.children) {
        const r = c.getBoundingClientRect();
        if (r.width && r.right > vw + 1) culprits.push(`${describe(c)} → ${Math.round(r.right)}`);
        if (getComputedStyle(c).overflowX === 'visible') walk(c);
      }
    };
    walk(document.body);
    problems.push(`la page défile de côté (${document.documentElement.scrollWidth} px pour ${vw}) : ${culprits.slice(-5).join(' ; ')}`);
  }
  if (rootSelector !== 'body') {
    const r = root.getBoundingClientRect();
    if (r.left < -0.5 || r.top < -0.5 || r.right > vw + 0.5 || r.bottom > vh + 0.5)
      problems.push(`${describe(root)} sort de la fenêtre : ${Math.round(r.left)}, ${Math.round(r.top)} → ${Math.round(r.right)}, ${Math.round(r.bottom)} pour ${vw} × ${vh}`);
  }

  // Dans une zone faite pour défiler (overflow auto ou scroll sur cet axe), on amène la commande en vue.
  // Ailleurs, jamais : une zone qui déborde sans défiler est justement ce que l'on cherche.
  const reveal = (el) => {
    for (let p = el.parentElement; p; p = p.parentElement) {
      const cs = getComputedStyle(p);
      const a = el.getBoundingClientRect(), b = p.getBoundingClientRect();
      if (cs.overflowY === 'auto' || cs.overflowY === 'scroll') {
        if (a.top < b.top) p.scrollTop -= b.top - a.top + 2;
        else if (a.bottom > b.bottom) p.scrollTop += a.bottom - b.bottom + 2;
      }
      if (cs.overflowX === 'auto' || cs.overflowX === 'scroll') {
        if (a.left < b.left) p.scrollLeft -= b.left - a.left + 2;
        else if (a.right > b.right) p.scrollLeft += a.right - b.right + 2;
      }
    }
  };

  const controls = [...root.querySelectorAll('button, select, input, textarea, a[href], [role="button"], [role="tab"]')].filter(shown);
  for (const el of controls) {
    reveal(el);
    const r = el.getBoundingClientRect();
    if (r.left < -0.5 || r.top < -0.5 || r.right > vw + 0.5 || r.bottom > vh + 0.5) {
      problems.push(`hors de la fenêtre : ${describe(el)} (${Math.round(r.left)}, ${Math.round(r.top)} → ${Math.round(r.right)}, ${Math.round(r.bottom)})`);
      continue;
    }
    const inset = Math.min(3, r.width / 4, r.height / 4);
    const points = [[r.left + r.width / 2, r.top + r.height / 2], [r.left + inset, r.top + inset], [r.right - inset, r.top + inset],
                    [r.left + inset, r.bottom - inset], [r.right - inset, r.bottom - inset]];
    for (const [x, y] of points) {
      const hit = document.elementFromPoint(x, y);
      // Une étiquette qui enveloppe sa case reçoit le clic pour elle : c'est voulu.
      if (hit && (el === hit || el.contains(hit) || (hit.tagName === 'LABEL' && hit.contains(el)))) continue;
      problems.push(`recouvert en (${Math.round(x)}, ${Math.round(y)}) par ${describe(hit)} : ${describe(el)}`);
      break;
    }
  }

  for (const el of root.querySelectorAll('*')) {
    if (getComputedStyle(el).textOverflow !== 'ellipsis' || el.scrollWidth <= el.clientWidth + 1 || !shown(el)) continue;
    if (el.tagName === 'INPUT' || el.tagName === 'SELECT' || el.tagName === 'TEXTAREA') continue;
    if (!el.closest('[title]')) problems.push(`texte coupé sans infobulle : ${describe(el)}`);
  }
  return problems;
}
"""


def audit(page, root="body"):
    return page.evaluate(AUDIT, root)


@pytest.fixture(scope="module")
def loaded(browser, tmp_path_factory):  # noqa: F811
    """(serveur, page) sur un workspace au chemin long, peuplé de noms longs."""
    workspace = str(tmp_path_factory.mktemp("mise-en-page").joinpath(*DEEP))
    with Server(workspace=workspace) as srv:
        assert srv.post("/api/project/create", {"name": PROJECT})[0] == 200
        assert srv.post("/api/vi/create", {"project": PROJECT, "vi": VI_SUB})[0] == 200
        assert srv.post("/api/vi/create", {"project": PROJECT, "vi": VI_LONG})[0] == 200
        globals_ = [{"id": "g1", "name": GLOBAL, "type": "f64", "default": 47.5, "const": True,
                     "description": "en dessous de cette valeur, la mesure est comptée comme un défaut et le banc s'arrête après trois défauts de suite"},
                    {"id": "g2", "name": "journal des mesures de la campagne en cours", "type": "string[]"}]
        assert srv.post("/api/project/globals", {"project": PROJECT, "globals": globals_})[0] == 200
        # Main appelle le VI long, qui appelle le sous-VI : trois niveaux de retrait dans l'arborescence.
        sub = {"format": 4, "description": "", "variables": [{"id": "v1", "name": "tension brute du convertisseur analogique", "type": "f64", "scope": "in", "default": 0},
                                                              {"id": "v2", "name": "tension convertie en volts", "type": "f64", "scope": "out"}],
               "diagram": {"nodes": [{"id": "n1", "type": "var", "x": 40, "y": 60, "props": {"var": "v1", "access": "read"}},
                                     {"id": "n2", "type": "var", "x": 420, "y": 60, "props": {"var": "v2", "access": "write"}}],
                           "wires": [{"id": "w1", "from": ["n1", "out"], "to": ["n2", "in"]}]}}
        assert srv.post("/api/vi/save", {"project": PROJECT, "vi": VI_SUB, "data": sub})[0] == 200
        mid = {"format": 4, "description": "", "variables": [{"id": "v1", "name": "résultat de la mesure moyenne", "type": "f64", "scope": "out"}],
               "diagram": {"nodes": [{"id": "n1", "type": "subvi", "x": 60, "y": 60, "props": {"vi": VI_SUB}},
                                     {"id": "n2", "type": "var", "x": 420, "y": 70, "props": {"var": "v1", "access": "write"}},
                                     {"id": "n3", "type": "var", "x": 420, "y": 130, "props": {"var": "g1", "access": "read"}}],
                           "wires": [{"id": "w1", "from": ["n1", "v2"], "to": ["n2", "in"]}]}}
        assert srv.post("/api/vi/save", {"project": PROJECT, "vi": VI_LONG, "data": mid})[0] == 200
        main = {"format": 4, "description": "", "variables": [],
                "diagram": {"nodes": [{"id": "n1", "type": "subvi", "x": 60, "y": 60, "props": {"vi": VI_LONG}}], "wires": []}}
        assert srv.post("/api/vi/save", {"project": PROJECT, "vi": "Main", "data": main})[0] == 200
        assert srv.post("/api/project/active", {"project": PROJECT})[0] == 200
        options = {"build.includes": ["../../bibliotheques/pilotes du fournisseur/version 4.2.1/include", "vendor/include"], "build.libs": ["../../bibliotheques/pilotes/x64/pilote_alimentation.lib"],
                   "build.debug.defines": ["SIMULER_LE_CONVERTISSEUR_ANALOGIQUE_NUMERIQUE=1"], "build.flags": ["-march=native"], "build.before": ["python outils/generer_les_tables_de_conversion.py --vers code/tables.h"],
                   "run.args": "--journal=C:/mesures/campagne-de-decembre/essai-de-longue-duree.csv --duree=86400", "run.env": {"JOURNAL_DU_BANC_D_ESSAI": "C:/mesures/campagne-de-decembre"}}
        assert srv.post("/api/project/options", {"project": PROJECT, "set": options})[0] == 200

        page = browser.new_page(viewport={"width": 1440, "height": 900})
        problems = []
        page.on("console", lambda m: problems.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: problems.append(str(e)))
        page.goto(srv.url + "/")
        page.wait_for_selector("#tree .tree-row.project")
        # Tout déplier, et ouvrir les trois VI et la page des globales : autant d'onglets aux noms longs.
        for row in page.locator("#tree .tree-row.project").all():
            if row.locator(".twisty").inner_text() == "▸":
                row.locator(".twisty").click()
        for name in (VI_SUB, VI_LONG, "Main"):
            page.locator(f'.tree-row.vi[data-project="{PROJECT}"][data-vi="{name}"]').first.dblclick()
            page.wait_for_selector(".node")
        yield srv, page
        page.close()
        assert not problems, f"erreurs dans la console du navigateur : {problems}"


def resize(page, size):
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.wait_for_timeout(80)


def close_overlays(page):
    for _ in range(3):
        if page.locator(".menu, .dialog, .var-picker, .help-window").count() == 0:
            return
        page.keyboard.press("Escape")
        page.wait_for_timeout(60)


def check(page, size, state, root="body"):
    found = audit(page, root)
    assert not found, f"{size[0]} × {size[1]}, {state} :\n  " + "\n  ".join(found)


@pytest.mark.parametrize("size", VIEWPORTS, ids=lambda s: f"{s[0]}x{s[1]}")
def test_tout_se_voit_et_se_clique(loaded, size):
    srv, page = loaded
    close_overlays(page)
    resize(page, size)
    wide = size[0] > 600          # en dessous, la colonne des projets est masquée

    # 1. Un VI ouvert, un bloc sélectionné : barre d'outils, arborescence, palette, onglets, propriétés, console.
    page.locator(".tab", has_text=VI_LONG).first.click()
    page.wait_for_selector(".node")
    page.locator(".node").first.click()
    page.wait_for_timeout(250)
    check(page, size, "un VI ouvert, un bloc sélectionné")

    # 2. Rien de sélectionné : les propriétés du VI.
    page.keyboard.press("Escape")
    page.wait_for_timeout(150)
    check(page, size, "les propriétés du VI")

    # 3. Les trois volets du bas.
    for tab, label in (("errors", "Erreurs"), ("code", "Code C++"), ("console", "Console")):
        page.locator(f'#dock .dock-tabs button[data-tab="{tab}"]').click()
        page.wait_for_timeout(200)
        check(page, size, f"volet « {label} »")

    if wide:
        # 4. La page des variables globales.
        page.locator(f'.tree-row[data-project="{PROJECT}"][data-page="globals"]').first.dblclick()
        page.wait_for_selector("#page:not([hidden])")
        page.wait_for_timeout(200)
        check(page, size, "la page des variables globales")
        page.locator(".tab", has_text=VI_LONG).first.click()
        page.wait_for_selector(".node")

        # Les options du projet : chaque rubrique, et une recherche.
        page.locator(f'.tree-row.project[data-project="{PROJECT}"]').click(button="right")
        page.locator(".menu-item", has_text="Options du projet…").click()
        for rubrique in ("ensemble", "sortie", "execution", "compilateur", "liaison", "etapes", "commandes"):
            page.locator(f'#page [data-key="rub-{rubrique}"]').click()
            page.wait_for_function("(id) => document.querySelector(`#page [data-key='rub-${id}']`).getAttribute('aria-current') === 'true'", arg=rubrique)
            page.wait_for_timeout(200)
            check(page, size, f"les options du projet, « {rubrique} »")
        page.locator('#page [data-key="rub-query"]').fill("dossier")
        page.wait_for_selector(".po-found")
        check(page, size, "une recherche dans les options du projet")
        page.locator('#page [data-key="rub-clear"]').click()
        page.locator(".tab", has_text=VI_LONG).first.click()
        page.wait_for_selector(".node")

        # 5. Les menus : celui du workspace, celui d'un projet en bas de liste, celui d'un VI.
        page.locator("#btn-workspace-menu").click()
        page.wait_for_selector(".menu")
        check(page, size, "le menu du workspace", ".menu")
        close_overlays(page)
        last = page.locator("#tree .tree-row.project").last
        last.scroll_into_view_if_needed()
        last.click(button="right")
        page.wait_for_selector(".menu")
        check(page, size, "le menu du dernier projet", ".menu")
        close_overlays(page)
        row = page.locator(f'.tree-row.vi[data-project="{PROJECT}"][data-vi="{VI_SUB}"]').first
        row.scroll_into_view_if_needed()
        row.click(button="right")
        page.wait_for_selector(".menu")
        check(page, size, "le menu d'un VI", ".menu")
        close_overlays(page)

        # 6. Les boîtes de dialogue : nouveau projet, exemples, choix d'un dossier (chemins longs).
        page.locator("#btn-new-project").click()
        page.wait_for_selector(".dialog")
        check(page, size, "la boîte « Nouveau projet »", ".dialog")
        close_overlays(page)
        for label, state in (("Ajouter un exemple", "le choix d'un exemple"), ("Ouvrir un autre workspace", "le choix d'un dossier"),
                             ("Importer un projet", "l'import d'un projet"), ("Nouveau workspace", "la création d'un workspace")):
            page.locator("#btn-workspace-menu").click()
            page.locator(".menu-item", has_text=label).click()
            page.wait_for_selector(".dialog")
            page.wait_for_timeout(250)
            check(page, size, state, ".dialog")
            close_overlays(page)
        # Le navigateur de fichiers au complet, tel qu'il s'ouvre pour l'entrée « chemin » d'un bloc : le nom, les sortes
        # de fichiers, « Écrire le chemin depuis le dossier du projet », « Choisir ce dossier ».
        page.evaluate("""async (project) => {
            const { pickPath } = await import('/js/pathpick.js');
            const wish = { kind: 'any', files: ['Image PNG|*.png', 'Image JPEG|*.jpg;*.jpeg'], where: [{ pin: 'chemin', block: 'Écrire une image' }] };
            pickPath(project, wish, 'captures du banc/vue de face du montage.png');
        }""", PROJECT)
        page.wait_for_selector(".dialog.fb .fb-crumb.here")
        page.wait_for_selector(".dialog.fb [data-key=fb-relative]")
        check(page, size, "le choix d'un chemin pour un bloc", ".dialog")
        close_overlays(page)
        row = page.locator(f'.tree-row.project[data-project="{PROJECT}"]')
        row.scroll_into_view_if_needed()
        for label in ("Renommer", "Dupliquer", "Supprimer"):
            row.click(button="right")
            page.locator(".menu-item", has_text=label).click()
            page.wait_for_selector(".dialog")
            check(page, size, f"la boîte « {label} » d'un projet", ".dialog")
            close_overlays(page)

    # 7. Le menu de pose (clic droit sur la feuille), ouvert contre le bord droit puis contre le bas de la
    #    feuille, et le menu d'un bloc.
    sheet = page.locator("#canvas-wrap").bounding_box()
    for where, x, y in (("contre le bord droit", sheet["x"] + sheet["width"] - 12, sheet["y"] + 30),
                        ("en bas", sheet["x"] + 12, sheet["y"] + sheet["height"] - 8)):
        page.mouse.click(x, y, button="right")
        page.wait_for_selector(".menu, .pose")
        page.wait_for_timeout(100)
        check(page, size, f"le menu de pose, ouvert {where} de la feuille", ".menu, .pose")
        # La plaque d'une grande famille : à droite des tuiles, à gauche, ou par-dessus dans une fenêtre
        # étroite ; toujours dans la fenêtre, ses blocs à portée de clic.
        page.locator('.pose-tile[data-family="Numérique"]').click()
        page.wait_for_selector(".pose-family:not([hidden])")
        check(page, size, f"la plaque d'une famille, le menu de pose ouvert {where} de la feuille", ".pose-family")
        close_overlays(page)
    page.locator(".node").first.click(button="right")
    page.wait_for_selector(".menu")
    check(page, size, "le menu d'un bloc", ".menu")
    close_overlays(page)

    # 8. L'aide.
    page.locator("#btn-help").click()
    page.wait_for_selector(".help-window")
    check(page, size, "l'aide", ".help-window")
    close_overlays(page)


def test_le_chemin_du_workspace_se_lit_au_survol(loaded):
    """Le dossier du workspace reste lisible quel que soit sa longueur : la fin du chemin à l'écran,
    le chemin entier au survol du titre et de la ligne."""
    srv, page = loaded
    close_overlays(page)
    resize(page, (1366, 768))
    line = page.locator("#workspace-path")
    assert srv.workspace in line.get_attribute("title")
    assert srv.workspace in page.locator("#tree-panel .panel-head h2").get_attribute("title")
    left = page.locator("#left").bounding_box()
    box = line.bounding_box()
    assert box["x"] >= left["x"] and box["x"] + box["width"] <= left["x"] + left["width"] + 0.5
    for button in ("#btn-new-project", "#btn-workspace-menu"):
        b = page.locator(button).bounding_box()
        assert b["x"] + b["width"] <= left["x"] + left["width"], f"{button} sort de la colonne"
    # C'est la fin du chemin qui se voit : le dossier du workspace, pas la racine du disque.
    shown_end = page.evaluate("""() => {
      const el = document.getElementById('workspace-path');
      const r = el.getBoundingClientRect();
      const range = document.caretRangeFromPoint(r.right - 4, r.top + r.height / 2);
      return range ? range.startOffset : -1;
    }""")
    assert shown_end >= len(srv.workspace) - 2, shown_end
    assert os.path.isdir(srv.workspace)


# Un VI ouvert, chaque cadre de chaque structure affiché à son tour : ce qui s'y gêne. Les places se lisent dans le dessin (la boîte d'un
# bloc, le texte d'un commentaire, le titre et les bornes d'une structure, le tracé d'un fil), dans le repère du cadre.
DIAGRAMME = r"""
async ([projet, vi]) => {
  const store = await import('/js/store.js');
  const { isStructure, isFlat } = await import('/js/structures.js');
  await store.openVi(projet, vi);
  const doc = store.activeDoc();
  const fautes = [];
  let cadres = 0;
  // Les types, donc les broches, les tailles et les couleurs, viennent de l'analyse du cœur.
  for (let k = 0; k < 400 && !store.proj(projet).analysis?.vis?.[vi]; k++) await new Promise((r) => setTimeout(r, 25));
  if (!store.proj(projet).analysis?.vis?.[vi]) fautes.push(`${projet} / ${vi} : pas d'analyse`);

  const nombre = (el, nom) => Number(el.getAttribute(nom)) || 0;
  const place = (el) => el.getAttribute('transform').match(/-?[\d.]+/g).map(Number);
  // Ce que deux boîtes ont en commun, dans le sens où elles en ont le moins.
  const commun = (a, b) => Math.min(Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x), Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
  const dedans = (el) => el.closest('.node');

  const poses = (structure) => [...document.querySelectorAll('#canvas .node')].filter((el) => dedans(el.parentElement) === structure).map((el) => {
    const n = doc.node(el.dataset.id), [x, y] = place(el), halo = el.querySelector(':scope > .halo'), bord = isStructure(n) ? 0 : 8;
    const pose = { n, x, y, w: nombre(halo, 'width') - bord, h: nombre(halo, 'height') - bord, nom: `${n.id} (${n.type})` };
    const titre = el.querySelector(':scope > .legend');
    if (titre) {
      const fond = titre.querySelector('.legend-bg');
      pose.titre = { x: x + place(titre)[0], y: y + nombre(fond, 'y'), w: nombre(fond, 'width'), h: nombre(fond, 'height') };
    }
    if (n.type === 'comment') {
      const t = el.querySelector('text').getBBox();
      pose.texte = { x: x + t.x, y: y + t.y, w: t.width, h: t.height };
    }
    return pose;
  });
  const bornes = (structure) => [...structure.querySelectorAll(':scope > .term')].map((el) => {
    const [x, y] = place(el), r = el.querySelector('rect');
    return { el, x: x + nombre(r, 'x'), y: y + nombre(r, 'y'), w: nombre(r, 'width'), h: nombre(r, 'height'), nom: `la borne ${el.textContent.trim() || el.classList[1]} (${x}, ${y})` };
  });

  const regarde = (proprietaire, k) => {
    cadres++;
    const structure = proprietaire ? document.querySelector(`#canvas .node[data-id="${proprietaire.id}"]`) : null;
    const dit = (quoi) => fautes.push(`${projet} / ${vi}, ${proprietaire ? `cadre ${k + 1} de ${proprietaire.id}` : 'la feuille'} : ${quoi}`);
    const blocs = poses(structure);
    for (const [i, a] of blocs.entries()) for (const b of blocs.slice(i + 1)) if (commun(a, b) > 3) dit(`${a.nom} et ${b.nom} se recouvrent`);
    for (const a of blocs) for (const b of blocs) if (a.titre && a !== b && commun(a.titre, b) > 1) dit(`${b.nom} cache le titre de ${a.nom}`);
    // Ce qu'un fil ne doit pas traverser : [la boîte, le nombre de points de 3 px à partir duquel il la traverse, ce qu'on en dit].
    const libres = [];
    for (const b of blocs) {
      if (b.texte) libres.push([b.texte, 1, `barre le commentaire ${b.nom}`]);
      if (b.titre) libres.push([b.titre, 1, `barre le titre de ${b.nom}`]);
    }
    if (proprietaire) {
      const siennes = bornes(structure), halo = structure.querySelector(':scope > .halo'), large = nombre(halo, 'width'), haut = nombre(halo, 'height');
      for (const [i, a] of siennes.entries()) {
        for (const b of siennes.slice(i + 1)) if (commun(a, b) > 1) dit(`${a.nom} et ${b.nom} se recouvrent`);
        for (const b of blocs) if (commun(a, b.texte || b) > 1) dit(`${b.nom} et ${a.nom} se recouvrent`);
        if (!getComputedStyle(a.el).getPropertyValue('--tc').trim()) dit(`${a.nom} n'a pas la couleur de son type`);
        // Le fil qui part de « i » la touche ; celui qui la longe reste dessus.
        if (a.el.textContent.trim() === 'i') libres.push([{ x: a.x - 3, y: a.y - 3, w: a.w + 6, h: a.h + 6 }, 5, `longe ${a.nom}`]);
      }
      // Les bandes d'une séquence à plat sont affichées ensemble : chacune a ses bords.
      const traits = [0, ...[...structure.querySelectorAll(':scope > .band-sep')].map((el) => Number(el.getAttribute('d').match(/^M([\d.]+)/)[1])), large];
      for (const b of blocs) {
        const c = isFlat(proprietaire) ? proprietaire.frames.findIndex((f) => f.nodes.includes(b.n)) : 0;
        if (b.x < traits[c] + 2 || b.x + b.w > traits[c + 1] - 2 || b.y < 2 || b.y + b.h > haut - 2) dit(`${b.nom} dépasse de son cadre`);
      }
    }
    for (const fil of (structure || document.querySelector('#canvas')).querySelectorAll('.wire')) {
      const trait = dedans(fil) === structure && fil.querySelector('path.line');
      if (!trait) continue;
      const vus = new Map();
      for (let d = 0, fin = trait.getTotalLength(); d <= fin; d += 3) {
        const p = trait.getPointAtLength(d);
        for (const l of libres) if (p.x > l[0].x + 1 && p.x < l[0].x + l[0].w - 1 && p.y > l[0].y + 1 && p.y < l[0].y + l[0].h - 1) vus.set(l, (vus.get(l) || 0) + 1);
      }
      for (const [l, n] of vus) if (n >= l[1]) dit(`le fil ${fil.dataset.id} ${l[2]}`);
    }
  };

  // Le cadre affiché est un réglage d'affichage : le changer ne modifie pas le VI. « analysis » redessine la feuille aussitôt.
  const parcourt = (blocs) => {
    for (const n of blocs.filter((b) => b.frames)) {
      if (isFlat(n)) {
        regarde(n, 0);
        n.frames.forEach((f) => parcourt(f.nodes));
        continue;
      }
      const avant = n.props.shown;
      n.frames.forEach((f, k) => {
        n.props.shown = k;
        store.emit('analysis', projet);
        regarde(n, k);
        parcourt(f.nodes);
      });
      n.props.shown = avant;
      store.emit('analysis', projet);
    }
  };
  store.emit('analysis', projet);
  regarde(null, 0);
  parcourt(doc.nodes);
  return [cadres, fautes];
}
"""


def test_les_diagrammes_des_exemples_se_lisent(app):  # noqa: F811
    """C'est sur eux qu'on apprend, et le mode d'emploi en montre plus d'un. Dans chaque cadre : aucun bloc n'en recouvre un autre, ni une
    borne, ni le titre d'une structure ; aucun ne dépasse ; aucun fil ne barre un commentaire ou un titre, ni ne longe la borne « i » ;
    chaque borne a la couleur de ce qu'elle porte. (Un fil passe encore derrière un bloc : le tracé automatique ne le contourne pas.)"""
    _, page = app
    vis = page.evaluate("async () => (await import('/js/store.js')).S.info.projects.flatMap((p) => (p.vis || []).map((v) => [p.name, v.name || v]))")
    cadres, fautes = 0, []
    for projet, vi in vis:
        vus, trouve = page.evaluate(DIAGRAMME, [projet, vi])
        cadres += vus
        fautes += trouve
    assert not fautes, "\n  ".join([f"{len(fautes)} :"] + fautes)
    assert len(vis) > 90 and cadres > 250, (len(vis), cadres)   # tous les VI des exemples ont été ouverts, et leurs cadres parcourus
