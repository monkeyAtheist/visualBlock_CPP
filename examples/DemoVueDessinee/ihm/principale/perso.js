// perso.js — le script de la vue : la page le charge une fois ses éléments dessinés, après perso.css.
// « filaire » y lit et règle les variables du VI principal, par leur nom ; chaque élément de la vue porte le sien.

// La tension passe au rouge quand elle sort de la tolérance (la règle est dans perso.css).
filaire.ecouter('dans la tolérance', (dedans) => {
  document.getElementById('tension').classList.toggle('hors', !dedans);
});
