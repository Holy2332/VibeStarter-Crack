# docs/ — ce qu'on a récupéré sur VibeStarter 4.7.3

Tout ce qui suit a été obtenu **sans compte VibeStarter** : lecture statique des binaires,
lecture du système de fichiers de la VM invité, et une VM lancée à la main sous QEMU.

Le lecteur d'ensemble est **`FICHE-VIBESTARTER.md`** : ce qu'on a, ce qu'on n'a pas,
et le mécanisme du dépôt des savoir-faire (`[deposit]`) expliqué en clair.

---

## Fichiers

| Fichier | Ce que c'est |
|---|---|
| `FICHE-VIBESTARTER.md` | **la fiche** : ce qu'on a / ce qu'on n'a pas, tout en un |
| `v3d-manuel.txt` | 2,8 Mo — le manuel intégré du binaire v3d, sorti des strings (toutes les pages `spec`) |
| `v3d-grammar.gbnf` | la grammaire complète du langage de script de v3d, en GBNF |
| `v3d-verbes.txt` | les verbes extraits du manuel (61 retenus, heuristique) |
| `v3d-manifest-example.json` | un **vrai** `manifest.json` produit par `v3d publish` |
| `v3d-publish-session.txt` | la session VM complète : `v3d new` → `run` → `publish` |
| `v3d-publish-test.ps1` | le script qui pilote la VM (serial TCP) et sort un paquet |
| `vm-boot.cmd` | lance la VM invité VibeStarter (double-clic) |
| `v3d-wsl.md` | v3d sous WSL : installation, cycle new → run → publish, options |
| `squashfs_skills.py` | lecteur squashfs 4.0 en Python pur (zstd/lzma/gzip) — `--ls --find --cat --extract` |

---

## Ce que v3d est, en trois lignes

CLI de modélisation 3D pour Roblox, écrite en Rust, sans code source publié.
On lui donne un script `.v3` (verbes chaînés par des pipes) → `v3d run` construit la scène
dans `scene.v3d` → `v3d publish <dossier>` sort un paquet pour Roblox.

```
v3d new                      crée scene.v3d
v3d run build.v3             exécute le script
v3d look                     affiche le résultat
v3d publish pkg              exporte le paquet
v3d spec                     le manuel intégré
```

Le paquet produit :

```
pkg/
├── manifest.json            description complète (JSON lisible)
├── meshes/<sha256>.glb      la géométrie
├── textures/<sha256>.png    color, roughness, metalness
└── apercu/planche.png       774×774, l'aperçu
    apercu/modele.glb        le modèle pour l'app
```

---

## Ce qu'on n'a pas

- **les 22 savoir-faire VibeStarter** (`roblox-motion`, `roblox-mapping`, `roblox-asset-reuse`,
  `v3d-modeling`…) — servis par `api.vibestarter.pro` à l'ouverture d'un projet, derrière un compte
- **le modèle de projet**, le **module Analytics**, les **instructions d'agents**
- **le code source** : dépôt `VibeOrganisation/vibestarter` privé (404), sources de v3d/vvfx/
  engine/sync jamais publiées
- **le backend** — 401 partout sans session, sauf `/health` et `/releases/stable/latest.json`
- **la licence VibeStarter** (147 €) — c'est elle qui ouvre tout le reste

Voir `FICHE-VIBESTARTER.md` pour la liste complète et la méthode.
