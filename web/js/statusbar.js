// statusbar.js — la barre d'état, au bas de la fenêtre : où l'on est (le workspace, le projet actif et son état), ce qui
// vient de se passer (le message de main.js, #status), avec quoi l'on compile, les panneaux affichés, le thème.
// Chaque élément se clique : il mène à ce qu'il nomme.

import { h } from './util.js';
import { S, on, proj, activeProject, projectInfo, isTextProject, optionOf, changeOptions, reveal, reportError, saveSettings } from './store.js';
import { icon } from './icons.js';
import { showMenu } from './dialogs.js';
import { baseName } from './workspace.js';
import { openDockTab } from './dock.js';
import { showInTree } from './sidebar.js';
import { showSettings } from './settings.js';
import { THEMES, prefs, setPrefs, nextTheme } from './theme.js';
import { PANELS, panelShown, togglePanel, setPanel } from './panels.js';
import { shownFile, fileCommand } from './filepage.js';
import { paused } from './debug.js';

const $ = (id) => document.getElementById(id);
const run = (promise) => Promise.resolve(promise).catch(reportError);

function renderWorkspace() {
  const el = $('sb-workspace');
  const path = S.info?.workspace || '';
  el.replaceChildren(icon('folder', 14), h('span', {}, path ? baseName(path) : ''));
  el.title = path ? `Workspace : ${path}\nCliquez pour ouvrir son dossier` : '';
  el.setAttribute('aria-label', path ? `Workspace ${baseName(path)} : ouvrir son dossier` : 'Workspace');
}

// Le projet actif et ce que l'analyse en dit : exécutable, ou tant d'erreurs ; pendant un travail, ce qu'il fait.
let halted = false;   // ce que la barre en montre : son programme attend, on le débogue
function renderProject() {
  halted = paused();
  const el = $('sb-project');
  const name = activeProject();
  el.hidden = !name;
  if (!name) return;
  const analysis = proj(name).analysis;
  const errors = analysis ? analysis.diagnostics.filter((d) => d.severity === 'error').length : 0;
  const warnings = analysis ? analysis.diagnostics.filter((d) => d.severity === 'warning').length : 0;
  const library = (projectInfo(name)?.type || 'exe') !== 'exe';
  let state = '';
  let kind = '';
  if (S.job.running) {
    state = S.job.phase !== 'run' ? 'compilation…' : halted ? 'en pause' : 'en cours d\'exécution';
    kind = 'busy';
  } else if (!analysis) {
    state = '';
  } else if (errors) {
    state = errors === 1 ? '1 erreur' : `${errors} erreurs`;
    kind = 'bad';
  } else {
    // D'un projet textuel, seul le compilateur sait dire s'il est exécutable.
    state = [isTextProject(name) ? '' : library ? 'compilable' : 'exécutable', warnings ? (warnings === 1 ? '1 avertissement' : `${warnings} avertissements`) : ''].filter(Boolean).join(', ');
    kind = 'good';
  }
  el.className = 'sb-item ' + kind;
  el.replaceChildren(icon(kind === 'bad' ? 'error' : kind === 'good' ? 'check' : 'chip', 14),
    h('span', {}, h('b', {}, name), state ? ' — ' : '', state ? h('span', { class: 'sb-state' }, state) : null));
  el.title = errors ? `Projet actif : ${name}. Cliquez pour voir ses erreurs` : `Projet actif : ${name}. Cliquez pour le montrer dans l'arborescence`;
}

// Dans un fichier de code : la ligne et la colonne du curseur, ou ce qui est choisi.
function renderCaret(at) {
  const el = $('sb-caret');
  el.hidden = !at;
  if (at) el.textContent = `Ligne ${at.line}, colonne ${at.column}` + (at.chosen ? ` (${at.chosen} choisi${at.chosen > 1 ? 's' : ''})` : '');
}

// L'architecture que les options du projet actif demandent, si ce n'est pas celle du compilateur du workspace : '' sinon.
function otherBits(chain) {
  const bits = activeProject() ? optionOf(activeProject(), 'build.bits') : '';
  return bits && bits !== String(chain?.bits) ? bits : '';
}

function renderToolchain() {
  const el = $('sb-toolchain');
  const list = S.info?.toolchains || [];
  const wanted = S.info?.settings?.toolchain;
  const current = list.find((t) => t.id === wanted) || list[0] || null;
  const debug = !!S.info?.settings?.debug;
  const bits = otherBits(current);
  el.replaceChildren(h('span', {}, current ? `${bits ? `${bits} bits` : current.name} · ${debug ? 'Débogage' : 'Optimisé'}` : 'Aucun compilateur'));
  el.title = current ? `Compilateur : ${bits ? `celui des projets en ${bits} bits, l'architecture de ${activeProject()}` : current.name + (current.path ? ' (' + current.path + ')' : '')}. `
    + `${debug ? 'Sans optimisation, avec les symboles de débogage' : 'Avec optimisation'}.\nCliquez pour changer`
    : 'Aucun compilateur C++ trouvé : cliquez pour ouvrir les paramètres';
}

function toolchainMenu(e) {
  const list = S.info?.toolchains || [];
  if (!list.length) {
    showSettings('compilation');
    return;
  }
  const wanted = S.info?.settings?.toolchain;
  const current = list.find((t) => t.id === wanted) || list[0];
  const debug = !!S.info?.settings?.debug;
  const project = activeProject();
  const usual = String(current.bits || '');
  const narrow = !!project && (optionOf(project, 'build.bits') || usual) === '32';
  const other = narrow ? '64' : '32';
  const r = e.currentTarget.getBoundingClientRect();
  const items = [
    { head: 'Compilateur' },
    ...list.map((t) => ({ label: t.name, checked: t === current, action: () => run(saveSettings({ toolchain: t.id })) })),
    '-',
    { label: 'Débogage', checked: debug, action: () => run(saveSettings({ debug: !debug })) },
    project ? { label: `${project} en 32 bits`, checked: narrow, action: () => run(changeOptions(project, { 'build.bits': other === usual ? null : other })) } : null,
    '-',
    { label: 'Paramètres de compilation…', action: () => showSettings('compilation') },
  ];
  showMenu(r.left, r.top - 2, items, { above: true });
}

function renderPanels() {
  $('sb-panels').replaceChildren(...PANELS.map(([name, label, glyph]) => h('button', {
    class: 'sb-item ic', type: 'button', 'data-panel': name, 'aria-pressed': String(panelShown(name)), 'aria-label': label,
    title: `${label} : ${panelShown(name) ? 'cacher' : 'montrer'}`,
    onclick: () => togglePanel(name),
  }, icon(glyph, 15))));
}

function renderTheme() {
  const el = $('sb-theme');
  const [value, label, glyph] = THEMES.find(([v]) => v === prefs().theme) || THEMES[0];
  const next = THEMES.find(([v]) => v === nextTheme());
  el.replaceChildren(icon(glyph, 14));
  el.dataset.theme = value;
  el.setAttribute('aria-label', `Thème : ${label}`);
  el.title = `Thème : ${label}. Cliquez pour passer à « ${next[1]} »`;
}

export function initStatusbar() {
  $('sb-workspace').addEventListener('click', () => run(reveal('workspace')));
  $('sb-project').addEventListener('click', () => {
    const name = activeProject();
    if (!name) return;
    const analysis = proj(name).analysis;
    if (analysis?.diagnostics.some((d) => d.severity === 'error')) {
      openDockTab('errors');
    } else {
      setPanel('left', true);
      showInTree(name, projectInfo(name)?.main || null);
    }
  });
  $('sb-toolchain').addEventListener('click', toolchainMenu);
  $('sb-theme').addEventListener('click', () => run(setPrefs({ theme: nextTheme() })));

  on('state', () => {
    renderWorkspace();
    renderProject();
    renderToolchain();
    renderTheme();
    $('sb-version').textContent = S.info?.version ? `Filaire ${S.info.version}` : '';
  });
  on('analysis', renderProject);
  on('debug', () => {
    if (paused() !== halted) renderProject();
  });
  on('file-caret', renderCaret);
  on('active', () => shownFile() || renderCaret(null));
  $('sb-caret').addEventListener('click', () => fileCommand('line'));
  on('job', renderProject);
  on('prefs', renderTheme);
  on('panels', renderPanels);
  renderPanels();
  renderTheme();
}
