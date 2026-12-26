# Ce que partagent les scripts de tools/ (à inclure par « . ») : la racine du dépôt, et le dossier de travail des
# vérifications, que FILAIRE_VERIF déplace (/tmp/filaire-verif d'office).
TOOLS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RACINE="$(dirname "$TOOLS")"
VERIF="${FILAIRE_VERIF:-/tmp/filaire-verif}"
