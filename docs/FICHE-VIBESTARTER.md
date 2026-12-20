# VibeStarter 4.7.3 — fiche de ce qu'on a et de ce qu'on n'a pas

État au 19/12/2026. Reconnaissance statique + VM lancée à la main.
Aucune session VibeStarter : tout ce qui est écrit ici a été obtenu sans compte.

---

## CE QU'ON A

### 1. L'interface (le frontend)

| Élément | Détail | Où |
|---|---|---|
| Build minifié complet | 4.7.3, 300+ fichiers JS/CSS/HTML/fonts | `VibeStarter-Local\app\` + dépôt GitHub |
| Le pont runtime | `bridge.js` (18,7 Ko) — recréé, simule le runtime Tauri | `vibeStarter-local\bridge.js` |
| Le serveur local | `serve.py` (2,6 Ko) + `start.cmd` | idem |
| Publication | dépôt public `Holy2332/VibeStarter-Crack` — 394 fichiers, 21,6 Mo | GitHub |

Prototype fonctionnel : démarre sur Projets, création/ouverture de projet, tous les onglets,
tous les Paramètres, Compte, Consommation, Abonnement. Zéro erreur console, zéro requête externe.

### 2. La VM invité (Ubuntu 24.04 x86-64)

| Élément | Taille | Où |
|---|---|---|
| `vibestarter-guest.squashfs` | 127,3 Mo | `VIBESTARTER-KIT\06-sources-vm\` |
| `vm-rootfs.tar` (déplié) | 473,5 Mo | idem |
| `vmlinuz` + `initrd.img` | 14,3 + 7,7 Mo | `AppData\Local\Vibe Starter\resources\vm\` |
| La VM **démarre** | testé : `-accel whpx`, kernel VibeStarter, shell root | `vm-boot.cmd` |
| Lecteur squashfs en Python pur | zstd/lzma/gzip, 12 995 inodes lus | `VIBESTARTER-KIT\04-scripts\squashfs_skills.py` |

### 3. Les 4 outils maison (binaires, sources non publiées)

| Binaire | Taille | Rôle | Où |
|---|---|---|---|
| `vibestarter-engine` | 25,05 Mo | jeu Roblox headless : API Studio en Luau (`@studio/*`), phys classe | `RE-VibeStarter\vm\opt\vibestarter\bin\` |
| `v3d` | 8,06 Mo | modélisation 3D en CLI : 76 verbes, `publish` → paquet | idem |
| `vibestarter-sync` | 7,85 Mo | serveur de synchro (l'ex-rojo) | idem |
| `vvfx` | 0,47 Mo | effets visuels | idem |
| `vem.exe` | 11,0 Mo | moteur de montage des films | `Vibe Starter\engine\` |

### 4. v3d — documentation et sorties

| Élément | Taille | Où |
|---|---|---|
| Le binaire | 8,06 Mo | `RE-VibeStarter\vm\opt\vibestarter\bin\v3d` |
| Le manuel intégré (strings) | 2,77 Mo | `VIBESTARTER\v3d-manuel.txt` |
| La grammaire du script (GBNF) | 14,7 Ko | `VIBESTARTER\v3d-grammar.gbnf` |
| Les verbes extraits | 61 | `VIBESTARTER\v3d-verbes.txt` |
| Un vrai `manifest.json` de publish | 3,9 Ko | `VIBESTARTER\v3d-manifest-example.json` |
| La session VM complète (new → run → publish) | 8,1 Ko | `VIBESTARTER\v3d-publish-session.txt` |
| Le script qui a tout fait | 3,9 Ko | `VIBESTARTER\v3d-publish-test.ps1` |

Ce que `publish` produit : `manifest.json` + `meshes/<sha256>.glb` + `textures/<sha256>.png` +
`apercu/planche.png` + `apercu/modele.glb`.

### 5. Les scripts et protocoles

| Élément | Détail |
|---|---|
| Plugin Roblox Studio **en source Lua** | 443 lignes, 140 Ko — `08-re-vibestarter\studio-plugin-source.txt` |
| Protocole du plugin | `/hello?challenge=`, `/attach`, `/bundle` ; HMAC-SHA256 maison ; `InstallationCredential` lue puis effacée |
| Canal Studio | `127.0.0.1:34873` (protocole 2), fallback 34877 |
| MCP gateway | `127.0.0.1:63118` — tous les endpoints + en-têtes `X-VibeStarter-*` |
| Notify server | `127.0.0.1:63117` |
| 14 scripts `.cjs`/`.sh` de la VM | `mcp-stub.cjs` (50 Ko), `vibestarter-build.cjs`, `game-facts.cjs`… dans `05-dumps-binaire` |

### 6. La documentation

| Élément | Détail |
|---|---|
| Doc officielle complète | 122 pages, 2,5 Mo — `07-doc-publique\docs-agent-fr.txt` |
| La liste des 22 savoir-faire + leur rôle | idem (`/application/agents/ce-qu-ils-savent-faire/`) |
| Le mécanisme du dépôt | `[deposit] agent`, `server_key`, index `vibestarter.deposit.json` |
| Les 22 noms exacts | `roblox-ui`, `roblox-motion`, `roblox-mapping`, `roblox-analytics`, `roblox-asset-reuse`, `v3d-modeling`… |

### 7. Le reverse du binaire hôte

| Élément | Détail |
|---|---|
| Strings du `.exe` (82,8 Mo) | 109 URLs uniques, 30 routes — `05-dumps-binaire\exe-strings.txt` |
| Symboles Rust | 283 126 fonctions `.pdata`, symboles non strippés — `08-re-vibestarter\rust_symbols_vibe_starter_lib.txt` |
| Prompts extraits | `prompts\` — 114 blobs, 782 Ko, plus `mesh_creation_policy.md`, `asset_modes_and_rules.md`… |
| Le prompt de review | `review_list` / `review_read` / `studio_review_verdict` — dans `en-DYL6LgdW.js` |
| URLs publiques | `api.vibestarter.pro/health` (200), `/releases/stable/latest.json` (200) |

### 8. Les 28 skills publics (pas VibeStarter)

`01-skills-publics\` — pack EL4CTEO + game-* + systematic-debugging.
Identique octet pour octet à `Desktop\Claude\skills_publics\EL4CTEO-roblox-skills`.
**Ce ne sont pas les savoir-faire VibeStarter.**

---

## CE QU'ON N'A PAS

### 1. Les 22 savoir-faire VibeStarter (le gros trou)

Servis par `api.vibestarter.pro` à l'ouverture d'un projet, déposés dans
`.claude/skills/<nom>/` et `.agents/skills/<nom>/` dans la VM.

Le binaire le dit : `[deposit] agent: no server_key, skipping`.
Sans session : l'app elle-même ne demande rien. Et la VM n'a jamais démarré en usage réel
→ aucun disque de travail, donc aucun skill sur le disque.

Manquent : `roblox-motion`, `roblox-mapping`, `roblox-asset-reuse`, `v3d-modeling`,
et les 18 autres de la liste (roblox-game-design, roblox-backend, roblox-icon, roblox-vfx,
roblox-cinematic, roblox-film, roblox-release, roblox-promotion, merge-resolver…).

### 2. Ce que le dépôt livre avec

- le **modèle de projet** (`roblox-template`) — squelette TypeScript du jeu
- le **module Analytics** (4 fichiers `.luau` + manifeste)
- les **fichiers d'instructions par famille d'agent** (AGENTS.md, CLAUDE.md…)

### 3. Le code source

| Manquant | Pourquoi |
|---|---|
| Rust de l'hôte (Tauri) | dépôt `VibeOrganisation/vibestarter` → **404 privé** |
| Sources de `v3d`, `vvfx` | « jamais publiées » (THIRD-PARTY-NOTICES) |
| Sources de `vibestarter-engine`, `vibestarter-sync`, `vem.exe` | non publiées |
| Source maps du frontend | non livrées |

### 4. Le backend

`api.vibestarter.pro` : auth, cloud, crédits, banque d'assets, dépôt des skills.
Tout répond `401` sans session — sauf `/health` et `/releases/stable/latest.json`.

### 5. Les secrets

Clés de signature de l'updater, certificats, `server_key`, tokens, `VIBESTARTER_AGENT_MCP_TOKEN`
(injecté en variable d'environnement du CLI, jamais sur disque).

### 6. L'accès

**Compte VibeStarter (licence 147 €).** Sans lui : 401 sur tout, l'app ne démarre pas la VM
en usage réel, aucun `[deposit]`. C'est la seule clé qui ouvre les points 1 et 2.

---

## LE MÉCANISME, EN UNE LIGNE

```
compte + licence → session + server_key → l'app ouvre un projet
   → [deposit] agent : GET index + fichiers depuis api.vibestarter.pro
   → écrit dans /home/app-user/projects/<nom>/{.claude,.agents}/skills/<skill>/
```

---

## CE QUI A ÉTÉ TESTÉ ET ÉCARTÉ (12 passes)

- `guest.squashfs` (127 Mo, zstd) — 12 995 inodes parcourus, `/workspace` et `/home/app-user` vides
- `vibe-starter.exe` (82,8 Mo de strings) — les noms des skills sont cités, jamais leur contenu
- `Ert-IA/vibe-starter-release` (GitHub public) — 30 releases, aucun skill
- `guest-sources-arm64-6fd5c3d06254` (658 Mo, lu en flux) — 330 entrées, que des tarballs Ubuntu
- `VibeOrganisation/vibe-editor-release` (public) — 0 release, dépôt vide
- `VibeOrganisation/vibestarter` — 404, privé
- 24 routes candidates de l'API — toutes 404
- Disque entier — `.claude-a`, `.claude-b`, `.codex` = pack public EL4CTEO, pas la souche VibeStarter

---

## LES FICHIERS IMPORTANTS, EN UN COUP D'ŒIL

```
VIBESTARTER\
├── FICHE-VIBESTARTER.md           ← ce document
├── vm-boot.cmd                    lance la VM (double-clic)
├── v3d-manuel.txt                 2,77 Mo — le manuel intégré de v3d
├── v3d-grammar.gbnf               la grammaire du langage de script
├── v3d-manifest-example.json      un vrai manifest de publish
├── v3d-publish-session.txt        la session VM (new → run → publish)
├── v3d-verbes.txt                 les verbes extraits
├── RE-VibeStarter\                la recon d'origine, 1,7 Go
│   ├── studio-plugin-source.txt   le plugin Studio en source Lua
│   ├── vm\opt\vibestarter\bin\    v3d, vvfx, engine, sync
│   └── prompts\                   les prompts extraits du .exe
├── VibeStarter-Build-IA\
│   └── VIBESTARTER-KIT\           le kit rangé (617 Mo, 8 tiroirs)
└── VibeStarter-Local\             le prototype hors ligne (21,6 Mo)
```
