// callbacks.js — le VI de rappel d'une commande de l'IHM, vu de l'éditeur (format 50 des VI, format 7 des vues).
//
// Une commande nomme un VI du projet : la clé « on » de son élément, sur une face-avant comme dans une vue web dessinée.
// Le programme appelle ce VI chaque fois que l'utilisateur la règle, pendant que le diagramme exécute l'IHM (« Exécuter
// l'IHM », « Traiter les événements ») : c'est la fonction de rappel d'un contrôle de LabWindows/CVI. Les deux fiches d'un
// élément (face.js, designer.js) ont le même champ, « Au changement », et les mêmes boutons : ouvrir ce VI, en créer un.
//
// Ce qu'un VI de rappel reçoit, et ce qu'il ne peut pas être, se dit dans le cœur (src/view.h, « Les VI de rappel de
// l'IHM ») : la liste n'écarte que ce qui ne conviendrait à aucune commande, la vérification dit le reste.

import { h } from './util.js';
import { field, select } from './fields.js';
import { askText, nameError } from './dialogs.js';
import { proj, projectInfo, openVi, createViWith, viOverloads, reportError } from './store.js';
import { elementEvent } from './elementfields.js';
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

// Le VI de rappel que nomme un élément, s'il est dans le projet.
export const callbackOf = (project, props) => (projectInfo(project)?.vis || []).find((name) => name === props?.on) || null;

// Ce que la fiche d'un élément en montre, pour une commande ; pour un autre élément, seulement s'il lui en reste un.
// project, root : le projet, et le VI d'où part le programme de cette IHM. command : la commande, { name, type, base }, ou
// rien si l'élément n'en est pas une ; why dit alors pourquoi son VI n'est pas appelé. on : le VI qu'il nomme. prefix : le
// début du nom de chaque champ (« vi », « fa »). set(nom) l'écrit, ou le retire (null).
export function callbackFields({ project, root, command, why, on, prefix, set }) {
  const now = typeof on === 'string' ? on : '';
  if (!command && !now) return [];
  const event = elementEvent('on');
  const there = !!callbackOf(project, { on: now });
  const choices = [['', '(aucun)'], ...(command ? candidates(project, root) : []).map((name) => [name, name])];
  if (now && !choices.some(([id]) => id === now)) choices.push([now, !there ? `${now} (absent du projet)` : command ? `${now} (ne convient pas)` : now]);
  return [
    h('div', { class: 'insp-sub' }, 'VI de rappel'),
    field(event.name, select(`${prefix}-on`, now, choices, (v) => set(v || null)), event.hint),
    command ? null : h('p', { class: 'insp-hint warn', 'data-key': `${prefix}-on-none` }, why || 'Un indicateur n\'appelle aucun VI : l\'utilisateur ne le règle pas.'),
    h('div', { class: 'insp-actions' },
      there ? h('button', { type: 'button', class: 'btn', 'data-key': `${prefix}-on-open`, onclick: () => openVi(project, now).catch(reportError) }, `Ouvrir « ${now} »`) : null,
      command ? h('button', { type: 'button', class: 'btn', 'data-key': `${prefix}-on-new`, onclick: () => create({ project, command, set }).catch(reportError) }, 'Nouveau VI de rappel…') : null),
  ];
}

// Celui d'onglets, d'une barre de menus (kind) : appelé quand l'utilisateur y choisit un onglet, un article. C'est leur
// variable qui le dit au programme : il leur en faut une, et que ce soit une commande. bound : cette variable, { name, type,
// base, control }, ou rien. Le reste, comme callbackFields.
export const choiceCallback = ({ kind, bound, ...field }) => callbackFields({
  ...field, command: bound?.control ? bound : null,
  why: bound ? '' : kind === 'menu' ? 'Aucune variable ne reçoit l\'article choisi : son VI n\'est pas appelé.' : 'Aucune variable ne dit l\'onglet montré : leur VI n\'est pas appelé.',
});

// Crée le VI de rappel d'une commande, le lui donne, et l'ouvre : il reste à écrire ce qu'il fait.
async function create({ project, command, set }) {
  const taken = projectInfo(project)?.vis || [];
  const problem = (v) => nameError(v) || (taken.some((x) => x.toLowerCase() === v.toLowerCase()) ? 'Un VI porte déjà ce nom dans ce projet.' : null);
  const name = await askText({
    title: `Nouveau VI de rappel de « ${command.name} »`,
    label: 'Nom du VI',
    value: proposed(command.name, problem),
    okLabel: 'Créer le VI',
    validate: problem,
  });
  if (!name) return;
  await createViWith(project, name, fresh(project, name, command).toJson());
  set(name);
  await openVi(project, name);
}

// Le nom proposé : « Au changement de consigne », « d'arrêt », « d'heure », « de hauteur », sans ce qu'un nom de VI n'admet
// pas ; rien s'il est pris, ou trop long.
function proposed(variable, problem) {
  const said = variable.replace(/[<>:"/\\|?*]+/g, ' ').replace(/\s+/g, ' ').trim();
  const name = `Au changement ${/^(?:[aeiouyàâéèêëîïôûù]|h(?!au))/i.test(said) ? 'd\'' : 'de '}${said}`;
  return said && new TextEncoder().encode(name).length <= 96 && !problem(name) ? name : '';
}

// Un VI de rappel neuf : les quatre entrées que l'événement remplit, sous les noms des bornes d'un cadre de la structure
// d'événements, chacune lue une fois sur le diagramme, à gauche.
function fresh(project, name, command) {
  const doc = new Doc(project, name, {
    description: `VI de rappel : l'IHM l'appelle quand l'utilisateur règle « ${command.name} ». Il reçoit le nom de la commande, sa valeur, celle d'avant le geste, et l'instant du geste.`,
    variables: [], diagram: { nodes: [], wires: [] },
  });
  const value = { type: command.type, base: command.base };   // du type de la commande, montrée dans la même base
  const ids = [['source de l\'événement', { type: 'string' }], ['valeur', value], ['valeur d\'avant', value], ['instant (ms)', { type: 'i32' }]]
    .map(([said, kind]) => doc.addVariable({ name: said, scope: 'in', ...kind }).id);
  const widths = ids.map(accessWidth(doc, proj(project).blocks, 'read'));
  const right = 40 + Math.max(...widths);
  ids.forEach((id, k) => doc.addNode('var', right - widths[k], 40 + 40 * k, { var: id, access: 'read' }));
  return doc;
}
