// callbacks.js — les VI de rappel d'un élément de l'IHM, vus de l'éditeur (formats 50, 51, 53 et 56 des VI ; 7, 9, 10 et 12
// des vues).
//
// Un élément nomme des VI du projet, un par événement, sur une face-avant comme dans une vue web dessinée : la clé « on »
// pour une commande que l'utilisateur règle, « onClick », « onDouble », « onKey », « onFocus » et « onBlur » pour ce qu'il
// fait de n'importe quel élément, « onCell » et « onPick » pour la case d'un tableur qu'il change ou qu'il choisit,
// « onOpen » et « onFold » pour la branche d'un arbre qu'il ouvre ou qu'il referme, « onClose » pour une fenêtre de l'IHM qu'il
// ferme. Le programme appelle ces VI pendant que le diagramme exécute l'IHM (« Exécuter l'IHM », « Traiter les événements ») :
// ce sont les fonctions de rappel d'un contrôle de LabWindows/CVI. Les fiches d'un élément (face.js, designer.js) ont les mêmes
// champs, « Au changement », « Au clic »… : le VI, de quoi l'ouvrir, de quoi en créer un.
//
// Ce qu'un VI de rappel reçoit, et ce qu'il ne peut pas être, se dit dans le cœur (src/view.h, « Les VI de rappel de
// l'IHM ») : la liste n'écarte que ce qui ne conviendrait à aucun élément, la vérification dit le reste.

import { h } from './util.js';
import { icon } from './icons.js';
import { field, select } from './fields.js';
import { askText, nameError } from './dialogs.js';
import { proj, projectInfo, openVi, createViWith, viOverloads, reportError } from './store.js';
import { elementEvent, takesKeyboard } from './elementfields.js';
import { CALLBACK_KEYS, callbacksOf, gestureForm } from './structures.js';
import { Doc } from './doc.js';
import { accessWidth } from './extract.js';

// Les VI du projet qui peuvent être appelés par l'IHM du programme qui part du VI root : ni lui, ni un VI générique ou
// surchargé, ni un VI qui a une entrée ou une sortie répétable, ou qui lit le lieu de son appel ou le texte de ses
// arguments. Les membres des classes n'en sont pas : il leur faut un objet.
function candidates(project, root) {
  const info = projectInfo(project);
  const analysis = proj(project).analysis?.vis || {};
  return (info?.vis || []).filter((name) => {
    if (name === root || info.fns?.[name] || viOverloads(project, name).length) return false;
    const face = analysis[name]?.interface;
    return !(analysis[name]?.generic || face?.callSite || [...(face?.inputs || []), ...(face?.outputs || [])].some((t) => t.repeat || t.texted));
  });
}

const inProject = (project, name) => (projectInfo(project)?.vis || []).includes(name);

// Le VI qu'un élément nomme pour son changement, s'il est dans le projet.
export const callbackOf = (project, item) => (inProject(project, item?.on) ? item.on : null);

// De quoi ouvrir les VI de rappel d'un élément, dans son menu : une entrée chacun, avec son événement s'il en a plusieurs.
export function callbackItems(project, item) {
  const there = callbacksOf(item).filter(({ vi }) => inProject(project, vi));
  return there.map(({ key, vi }) => ({
    label: there.length > 1 ? `Ouvrir « ${vi} », ${saidEvent(key)}` : `Ouvrir son VI de rappel, « ${vi} »`,
    action: () => openVi(project, vi).catch(reportError),
  }));
}
// Un geste, au milieu d'une phrase : « au changement ».
export const saidEvent = (key) => elementEvent(key).name.replace(/^./, (c) => c.toLowerCase());

// Ce que demande un geste de plus que d'être montré : le clavier, que prend une commande, une liste, un graphe, un tableur,
// un panneau, et qu'un texte ou un voyant ne prennent pas.
const KEYED = new Set(['onKey', 'onFocus', 'onBlur']);
// Les formes qui ont des événements à elles, comme on les dit.
const FORM_OF = { table: 'un tableur', tree: 'un arbre', popup: 'une fenêtre' };
// Ce que la liste d'un champ rend quand on y choisit « Nouveau VI… » : aucun VI ne porte ce nom-là.
const NEW = '*';
let unfolded = false;   // « Autres événements » : les champs que l'élément n'emploie pas se montrent, dans toutes les fiches
// Ceux de la fenêtre du programme, que nomme l'IHM d'un projet textuel (codesheet.js).
const OF_WINDOW = new Set(['onClose', 'onClick', 'onDouble', 'onKey']);

// Les événements d'un élément, dans sa fiche, sous un titre : « Au changement » s'il est une commande, « Au clic », ceux que seul
// un tableur ou un arbre a, s'il en est un, et les autres sur demande, ou dès qu'il s'en sert. kind : ce qu'il est dans la table des
// éléments, ou « window », la fenêtre du programme. now : ce qui répond à chacun, par sa clé. row(clé, événement, offert) : la ligne
// de l'un d'eux ; offert : faux s'il nomme de quoi répondre à un événement qu'il n'a pas. again : redessine la fiche.
export function eventFields({ title, kind, command, now, prefix, again, row }) {
  const keyboard = command || takesKeyboard(kind);
  const offered = (key) => {
    if (kind === 'window') return OF_WINDOW.has(key);
    if (gestureForm(key)) return gestureForm(key) === kind && (key !== 'onCell' || command);
    return key === 'on' ? command : keyboard || !KEYED.has(key);
  };
  const first = (key) => key === 'on' || (key === 'onClick' && kind !== 'window') || !!gestureForm(key);
  const shown = (key) => now[key] || (offered(key) && (first(key) || unfolded));
  const more = CALLBACK_KEYS.some((key) => offered(key) && !now[key] && !first(key));
  return [
    h('div', { class: 'insp-sub' }, title),
    CALLBACK_KEYS.filter(shown).map((key) => row(key, elementEvent(key), offered(key))),
    more ? h('div', { class: 'insp-actions' }, h('button', {
      type: 'button', class: 'btn', 'data-key': `${prefix}-events`, 'aria-expanded': String(unfolded),
      title: kind === 'window' ? 'Clic, double clic, touche' : 'Double clic, touche, clavier reçu ou perdu', onclick: () => {
        unfolded = !unfolded;
        again();
      },
    }, unfolded ? 'Moins d\'événements' : 'Autres événements…')) : null,
  ];
}

// Les champs des VI de rappel d'un élément, dans sa fiche. project, root : le projet, et le VI d'où part le programme de cette
// IHM. item : ses réglages, qui nomment ses VI. kind : ce qu'il est dans la table des éléments. name : le nom de sa commande ;
// id : son ID, s'il est autre. command : vrai s'il est une commande liée ; why dit sinon pourquoi le VI de son changement n'est
// pas appelé. value : la variable qu'il montre, { type, base }, ou rien. prefix : le début du nom de chaque champ (« vi »,
// « fa »). set(clé, nom) écrit un VI, ou le retire (null). again : redessine la fiche.
export function callbackFields({ project, root, item, kind, name, id = name, command, why, value, prefix, set, again }) {
  const now = Object.fromEntries(callbacksOf(item).map(({ key, vi }) => [key, vi]));
  // Pourquoi le VI d'un événement que cet élément n'a pas ne sera pas appelé.
  const never = (key) => {
    if (key === 'on') return why || 'Un indicateur n\'appelle aucun VI : l\'utilisateur ne le règle pas.';
    const form = gestureForm(key);
    if (form && form === kind) return 'Un indicateur n\'appelle pas ce VI : l\'utilisateur n\'en change pas les cases.';
    return form ? `Cet élément n'est pas ${FORM_OF[form]} : ce VI n'est pas appelé.` : 'Cet élément ne prend pas le clavier : ce VI n\'est pas appelé.';
  };
  const vis = candidates(project, root);
  const row = (key, event, offered) => {
    const vi = now[key] || '';
    const there = inProject(project, vi);
    const choices = [['', '(aucun)'], ...(offered ? vis : []).map((v) => [v, v])];
    if (vi && !choices.some(([v]) => v === vi)) choices.push([vi, !there ? `${vi} (absent du projet)` : offered ? `${vi} (ne convient pas)` : vi]);
    if (offered) choices.push([NEW, 'Nouveau VI…']);
    const list = select(`${prefix}-${key}`, vi, choices, (v) => {
      if (v !== NEW) {
        set(key, v || null);
        return;
      }
      list.value = vi;   // le nom se demande d'abord ; renoncer ne change rien
      create({ project, key, name: key === 'on' ? name : id, value, set }).catch(reportError);
    });
    return [
      field(event.name, h('div', { class: 'insp-pair' }, list,
        there ? h('button', {
          type: 'button', class: 'mini', 'data-key': `${prefix}-${key}-open`, title: `Ouvrir « ${vi} »`, 'aria-label': `Ouvrir « ${vi} »`,
          onclick: () => openVi(project, vi).catch(reportError),
        }, icon('open', 13)) : null), event.hint),
      offered ? null : h('p', { class: 'insp-hint warn', 'data-key': `${prefix}-${key}-none` }, never(key)),
    ];
  };
  return eventFields({ title: 'VI de rappel', kind, command, now, prefix, again, row });
}

// Ce que l'utilisateur règle dans des onglets, dans une barre de menus (kind), pour leurs VI de rappel : l'onglet qu'il
// montre, l'article qu'il choisit. C'est leur variable qui le dit au programme : il leur en faut une, et que ce soit une
// commande. bound : cette variable, { name, type, base, control }, ou rien. Rend ce qu'en attend callbackFields.
export const choiceBound = (kind, bound) => (bound
  ? { command: bound.control, value: { type: bound.type, base: bound.base }, name: bound.name }
  : { why: kind === 'menu' ? 'Aucune variable ne reçoit l\'article choisi : son VI n\'est pas appelé.' : 'Aucune variable ne dit l\'onglet montré : leur VI n\'est pas appelé.' });

// Une entrée qu'un VI de rappel neuf peut avoir : son nom, celui d'une borne d'un cadre de la structure d'événements ; ce
// qu'on en dit ; son type — sans lui, celui de la variable que montre l'élément : il n'a pas l'entrée s'il n'en montre pas.
const INPUTS = {
  value: ['valeur', 'sa valeur'],
  before: ['valeur d\'avant', 'celle d\'avant le geste'],
  x: ['x', 'l\'endroit du clic', { type: 'i32' }],
  y: ['y', '', { type: 'i32' }],
  key: ['touche', 'la touche', { type: 'string' }],
  row: ['ligne', 'la ligne de la case', { type: 'i32' }],
  col: ['colonne', 'sa colonne', { type: 'i32' }],
  name: ['nom de la colonne', 'le nom de cette colonne', { type: 'string' }],
  branch: ['branche', 'le nom de la branche', { type: 'string' }],
};
// Un VI de rappel neuf, par événement : le début de son nom, ce qui le fait appeler, et ce qu'il reçoit.
const BORN = {
  on: ['Au changement de', 'règle', ['value', 'before']],
  onClick: ['Au clic sur', 'clique sur', ['value', 'x', 'y']],
  onDouble: ['Au double clic sur', 'fait un double clic sur', ['value', 'x', 'y']],
  onKey: ['À une touche dans', 'frappe une touche dans', ['value', 'key']],
  onFocus: ['Au focus reçu par', 'amène le clavier à', ['value']],
  onBlur: ['Au focus perdu par', 'retire le clavier à', ['value']],
  onCell: ['À une case changée de', 'change une case de', ['value', 'row', 'col', 'name']],
  onPick: ['À une case choisie de', 'choisit une case de', ['value', 'row', 'col', 'name']],
  onOpen: ['À une branche ouverte de', 'ouvre une branche de', ['branch']],
  onFold: ['À une branche refermée de', 'referme une branche de', ['branch']],
  onClose: ['À la fermeture de', 'ferme', []],
};

// Crée le VI de rappel d'un élément pour un événement, le lui donne, et l'ouvre : il reste à écrire ce qu'il fait.
async function create({ project, key, name, value, set }) {
  const taken = projectInfo(project)?.vis || [];
  const problem = (v) => nameError(v) || (taken.some((x) => x.toLowerCase() === v.toLowerCase()) ? 'Un VI porte déjà ce nom dans ce projet.' : null);
  const vi = await askText({
    title: `Nouveau VI de rappel de « ${name} »`,
    label: 'Nom du VI',
    value: proposed(BORN[key][0], name, problem),
    okLabel: 'Créer le VI',
    validate: problem,
  });
  if (!vi) return;
  await createViWith(project, vi, fresh(project, vi, key, name, value).toJson());
  set(key, vi);
  await openVi(project, vi);
}

// Le nom proposé : « Au changement de consigne », « Au clic sur Texte1 », sans ce qu'un nom de VI n'admet pas ; rien s'il
// est pris, ou trop long.
function proposed(stem, element, problem) {
  const said = element.replace(/[<>:"/\\|?*]+/g, ' ').replace(/\s+/g, ' ').trim();
  const name = stem.endsWith(' de') && /^(?:[aeiouyàâéèêëîïôûù]|h(?!au))/i.test(said) ? `${stem.slice(0, -1)}'${said}` : `${stem} ${said}`;
  return said && new TextEncoder().encode(name).length <= 96 && !problem(name) ? name : '';
}

// Un VI de rappel neuf : les entrées que l'événement remplit, chacune lue une fois sur le diagramme, à gauche.
function fresh(project, vi, key, name, value) {
  const [, when, gets] = BORN[key];
  const given = gets.map((id) => INPUTS[id]).filter(([, , type]) => type || value);
  const told = [key === 'on' ? 'le nom de la commande' : 'l\'ID de l\'élément', ...given.map(([, said]) => said).filter(Boolean)];
  const doc = new Doc(project, vi, {
    description: `VI de rappel : l'IHM l'appelle quand l'utilisateur ${when} « ${name} ». Il reçoit ${told.join(', ')}, et l'instant du geste.`,
    variables: [], diagram: { nodes: [], wires: [] },
  });
  // La valeur, et celle d'avant, sont montrées dans la même base que la variable.
  const ids = [['source de l\'événement', '', { type: 'string' }], ...given, ['instant (ms)', '', { type: 'i32' }]]
    .map(([said, , type = { type: value.type, base: value.base }]) => doc.addVariable({ name: said, scope: 'in', ...type }).id);
  const widths = ids.map(accessWidth(doc, proj(project).blocks, 'read'));
  const right = 40 + Math.max(...widths);
  ids.forEach((id, k) => doc.addNode('var', right - widths[k], 40 + 40 * k, { var: id, access: 'read' }));
  return doc;
}
