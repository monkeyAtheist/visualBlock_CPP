// presence.js — la page se signale au serveur. Quand Filaire tourne dans sa fenêtre d'application,
// ou sans console, il s'arrête quand la dernière page de l'éditeur s'est fermée : il le sait parce
// qu'elles disent au revoir en partant. Une page se signale en arrivant, toutes les 30 secondes, et
// quand elle redevient visible ; un rechargement dit au revoir puis bonjour, d'où un délai de grâce
// côté serveur. Les signaux sont sans effet quand le serveur garde la main (console, Ctrl+C).

const token = document.querySelector('meta[name="filaire-token"]')?.content || '';
const id = globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(16).slice(2)}`;

function signal(event, keepalive = false) {
  return fetch('/api/presence', {
    method: 'POST',
    keepalive,
    headers: { 'X-Filaire-Token': token, 'Content-Type': 'application/json' },
    body: JSON.stringify({ id, event }),
  }).catch(() => {});
}

export function startPresence() {
  signal('hello');
  setInterval(() => signal('hello'), 30000);
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') signal('hello');
  });
  // pagehide, et non beforeunload : c'est lui qui vient quand la fenêtre se ferme vraiment. Une page
  // mise en cache pour un retour arrière revient par pageshow.
  window.addEventListener('pagehide', () => signal('bye', true));
  window.addEventListener('pageshow', (e) => {
    if (e.persisted) signal('hello');
  });
}
