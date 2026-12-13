# magot-osm

Base OpenStreetMap des hébergements de Magot Voyage : mesure, puis fabrication.

Données © contributeurs OpenStreetMap, licence [ODbL](https://opendatacommons.org/licenses/odbl/). Extraits : download.geofabrik.de.

- `mesure/extraire.py` : extrait les hébergements d'un extrait `.osm.pbf`.
- `mesure/m0.py` : mesure (volumes, cases de 0,5°, résultats par rayon, fermetures, frontières).
- `.github/workflows/m0.yml` : tâche « Mesure M0 » ; résultat dans la branche `mesure-m0`, dossier `sortie/`.

Aucune clé, aucun secret, aucun code de l'application.
