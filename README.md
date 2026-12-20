# VibeStarter Local — aperçu hors ligne

Prototype de l'interface VibeStarter qui démarre directement dans un navigateur, sans compte, sans code de connexion, sans VM, sans Roblox Studio et sans backend. Les projets de démo et les réglages sont conservés dans le `localStorage` du navigateur.

## Lancer

Prérequis : Python 3 (testé avec Python 3.12), sans dépendance supplémentaire.

- Double-cliquer sur `start.cmd` (lance le serveur local et ouvre le navigateur).
- Ou en ligne de commande :

```powershell
python serve.py
```

Puis ouvrir <http://127.0.0.1:4173/>. Un autre port peut être passé en argument : `python serve.py 4180` (ou via la variable `PORT` pour `start.cmd`).

## Structure

| Élément | Rôle |
|---|---|
| `app/` | Interface web servie localement (build minifié : HTML, JS, CSS, polices, ressources). **Ne pas modifier.** |
| `bridge.js` | Implémentation navigateur du runtime utilisé par l'interface : compte de démo, réglages, projets persistés, réponses aux commandes, neutralisation du WebSocket de présence. |
| `serve.py` | Petit serveur HTTP local sur `127.0.0.1` qui sert `app/` et injecte `bridge.js`. |
| `start.cmd` | Lanceur Windows. |

## Ce qui fonctionne

- **Démarrage direct** sur l'écran **Projets**, sans onboarding, sans demande de connexion et sans fenêtre « Quoi de neuf ». Aucune erreur console, aucune requête réseau externe.
- **Création de projet** : le formulaire « Nouveau projet » crée un projet persisté dans le `localStorage` (clé `vibestarter:preview-projects`). Le projet apparaît dans la liste et survit au rechargement.
- **Ouverture de projet** : « Ouvrir le projet » (ou un clic sur une carte de projet) ouvre l'espace de travail. Comme aucun outil local ne tourne, l'écran de préparation affiche « Mise en route… » ; le bouton **Continuer sans attendre** mène directement à l'espace de travail.
- **Navigation** dans l'espace projet : onglets Bibliothèque, Mise en ligne, Notes, Équipe, Agents, Atelier, Assets, Carte — tous stables, en état vide propre.
- **Écrans principaux** : le menu **Compte**, l'écran **Consommation** (statistiques à zéro), l'écran **Abonnement**, et toutes les sections des **Paramètres** (Apparence, Espace de travail, Stockage, Raccourcis, Dictée, Roblox, Clés et génération, Agents et outils, Abonnements, Consommation, Application) s'affichent sans crash.
- **Réglages** du compte de démo conservés dans le `localStorage` (clé `vibestarter:preview-store`).
- La présence temps réel est neutralisée : `bridge.js` empêche l'ouverture de toute socket réseau réelle.

## Limites

Cet aperçu simule le runtime côté navigateur ; il ne reproduit pas les services réels.

- **Pas de backend, pas de VM, pas de Roblox Studio, pas d'agents.** Les outils de dev (rokit, npm, wally, compilateur, synchro Rojo) restent en « En attente… » : aucun processus local n'est lancé. La liaison Roblox, la publication, la synchro cloud et le lancement d'agents (Claude Code, etc.) ne sont pas fonctionnels.
- **Bibliothèque et banque d'assets vides** : les écrans s'affichent correctement mais ne contiennent aucun asset (aucune génération réelle, et aucune image distante n'est chargée pour respecter la contrainte « aucune requête externe »).
- **Statistiques de consommation à zéro** : temps d'utilisation, stockage et compteurs d'assets sont des valeurs de démo nulles.
- Les projets de démo sont de simples entrées `localStorage` : aucun dossier n'est réellement créé sur le disque ; le « Dossier du projet » affiché est fictif.
- Les données vivent dans le `localStorage` du navigateur : vider les données du site réinitialise projets et réglages.

## Architecture de `bridge.js`

`bridge.js` fournit `window.__TAURI_INTERNALS__.invoke(cmd, args)`. Les commandes sont traitées en trois temps :

1. **Store du plugin** (`plugin:store|*`) → lecture/écriture dans `vibestarter:preview-store`.
2. **Handlers explicites** (`handlers`) → réponses de démo cohérentes. Les principales :
   - Projets : `create_project` (persiste et renvoie le `path`), `list_projects` / `projects`, `rename_project`, `delete_project`.
   - Cloud neutralisé mais bien formé : `cloud_sync`, `cloud_host_project` renvoient un objet vide valide (sinon l'UI plante en lisant `removed_by_merge`).
   - Listes attendues comme tableaux : `assets_list`, `notes_list`, `bank_get_type_counts`, `dictation_devices`.
   - Objets structurés attendus par l'UI : `mcp_connectors_list` (`{connectors, installed}`), `audit_mcp_configs` (`{anomalies, configs}`), `cloud_my_stats` (temps d'utilisation / assets / stockage / projets), `release_notes` (liste vide).
3. **Repli générique** (`defaultFor`) : toute commande de type liste (`*_list`, `list_*`, `entries`…) renvoie `[]` ; les lectures renvoient `null` ; les actions renvoient `true`.

Pour ajouter une donnée de démo ou corriger un écran, ajouter/ajuster un handler dans l'objet `handlers`. Si un écran plante avec `x.map`/`x.length`/`not iterable`, c'est qu'une commande renvoie `null` là où l'UI attend un tableau ou un objet : lui donner la forme attendue dans `handlers`.

## Dossier docs/

Ce dépôt documente aussi ce qui a été récupéré sur VibeStarter 4.7.3 hormis l'interface :
lecture statique des binaires, système de fichiers de la VM invité, et une VM lancée à la main.

| Fichier | Ce que c'est |
|---|---|
| docs/FICHE-VIBESTARTER.md | la fiche complète : ce qu'on a / ce qu'on n'a pas |
| docs/v3d-manuel.txt | le manuel intégré du binaire v3d (2,8 Mo de strings) |
| docs/v3d-grammar.gbnf | la grammaire du langage de script de v3d, en GBNF |
| docs/v3d-verbes.txt | les verbes extraits du manuel |
| docs/v3d-manifest-example.json | un vrai manifest.json produit par v3d publish |
| docs/v3d-publish-session.txt | la session VM : v3d new → run → publish |
| docs/v3d-publish-test.ps1 | le script qui pilote la VM par serial TCP |
| docs/vm-boot.cmd | lance la VM invité VibeStarter (double-clic) |
| docs/squashfs_skills.py | lecteur squashfs 4.0 en Python pur (zstd/lzma/gzip) |

Voir docs/README.md pour le détail.
