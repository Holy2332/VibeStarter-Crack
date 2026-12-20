# Installation et premier lancement

VibeStarter Local s'installe en quelques minutes sur Windows (ou Linux).
Voici l'ordre, du plus simple au plus complet.

---

## 1. Ce qu'il faut

| Élément | Requis pour | Comment l'avoir |
|---|---|---|
| **Python 3** | l'interface | python.org, ou Microsoft Store (« Python 3.x ») |
| **WSL 2 + Ubuntu** | **v3d**, le moteur, les outils | PowerShell admin : `wsl --install -d Ubuntu` puis redémarrer |
| **Roblox Studio** | importer les modèles produits | roblox.com/studio |
| **Un compte Claude** | piloter la création par agent | claude.ai (ou Claude Code) |

Rien d'autre. Pas de Node, pas de Docker, pas de Visual Studio.

---

## 2. L'interface (2 minutes)

1. Télécharger / copier le dossier du projet
2. Double-cliquer sur `start.cmd` — ou `python serve.py`
3. Le navigateur s'ouvre sur <http://127.0.0.1:4173/>
4. Écran **Projets** → « Nouveau projet » → ça marche. Les données restent dans le navigateur (`localStorage`).

C'est le prototype hors ligne : il ne se connecte à rien.

---

## 3. Les outils réels (v3d + moteur)

Les binaires sont dans `bin/` :

| Binaire | Taille | Ce qu'il fait |
|---|---|---|
| `bin/v3d` | 8,1 Mo | modélisation 3D en ligne de commande |
| `bin/vibestarter-engine` | 25 Mo | jeu Roblox headless (exécute du Luau, rend l'interface) |
| `bin/vvfx` | 0,5 Mo | effets visuels |
| `bin/VibeStarterSync.rbxm` | 66 Ko | plugin Roblox Studio |
| `bin/README.md` | — | mode d'emploi de v3d |

Ce sont des binaires **Linux** (ELF x86-64). Ils tournent sous WSL 2.

### Installer en une commande (WSL)

Ouvrir **Ubuntu** (menu Démarrer → « Ubuntu »), puis :

```bash
cp /mnt/c/<chemin>/vibestarter-local/bin/v3d                  /usr/local/bin/v3d
cp /mnt/c/<chemin>/vibestarter-local/bin/vibestarter-engine   /opt/vibestarter/bin/vibestarter-engine
cp /mnt/c/<chemin>/vibestarter-local/bin/vvfx                 /opt/vibestarter/bin/vvfx
chmod +x /usr/local/bin/v3d /opt/vibestarter/bin/*
```

(remplacer `<chemin>` par le chemin où le dossier a été décompressé, par ex. `Users/tonnom/Desktop`)

### Vérifier

```bash
v3d --version
# v3d 0.1.0 commit 2c6aef84a54f76da83f2d9586f25d248e34ca717 package 2 scene 9 x86_64-linux

/opt/vibestarter/bin/vibestarter-engine version
# {"contract":4,"engine":"7776395762…","fonts":[…]}
```

### Depuis Windows, sans ouvrir WSL

```powershell
wsl -e v3d --version
wsl -e /opt/vibestarter/bin/vibestarter-engine version
```

### Ou pas d'installation du tout

`serve.py` cherche les binaires tout seul ; il suffit de lui dire où ils sont :

```powershell
$env:VS_V3D="\\wsl$\Ubuntu\usr\local\bin\v3d"
python serve.py
```

---

## 4. Utiliser v3d pour un modèle

```bash
v3d new                          # crée scene.v3d
cat > build.v3 <<'EOF'
mat stud color=#cccccc
add box a size=2,1,2
paint a stud
EOF
v3d run build.v3                 # construit la scène
v3d publish pkg                  # sort le paquet : manifest.json, meshes/, textures/, apercu/
```

Le paquet `pkg/` est prêt pour Roblox Studio (ou pour l'import ci-dessous).

---

## 5. Brancher Roblox Studio

Le plugin est dans `bin/VibeStarterSync.rbxm` (et sa source Lua dans `docs/studio-plugin-source.lua`).

1. Copier `bin/VibeStarterSync.rbxm` dans le dossier **Plugins** de Roblox Studio :
   `%LOCALAPPDATA%\Roblox\Plugins\`
2. Ouvrir Studio → onglet **Plugins** → *VibeStarter Sync*
3. Le plugin écoute sur `127.0.0.1:34873` (ce que l'app VibeStarter utilise)
   — pour un usage hors ligne, le paquet `v3d publish` s'importe directement par Studio : **Insérer → Modèle…** ou `Glisser-déposer` le `apercu/modele.glb`

Ce qui marche sans le plugin : `v3d publish` produit un `meshes/*.glb` et un `apercu/modele.glb`
que Studio importe directement.

---

## 6. Connecter Claude (agent)

Deux façons :

**A. Claude Code (ligne de commande)** — le plus simple pour piloter v3d

```bash
# dans WSL
npm install -g @anthropic-ai/claude-code   # si pas déjà là
claude login                                # connexion à ton compte Claude
claude
```

Puis lui demander : *« Regarde `docs/v3d-manuel.txt` et fais-moi un coffre en v3d »*.

**B. Claude.ai dans le navigateur** — il ne peut pas lancer de commandes.
Donne-lui le manuel (`docs/v3d-manuel.txt`) : il écrit le `.v3`, tu lances `v3d run`.

---

## 7. Vérifier que tout marche

```powershell
cd vibestarter-local
py test_tools.py
```

Attendu :

```
PASS engine: the marker … printed by the place came back from client-run
PASS v3d: run exited 0
```

Code de sortie `0` = tout passe.

---

## Ce qui ne marche pas sans licence VibeStarter

Les **22 savoir-faire** (`roblox-motion`, `roblox-mapping`, …) sont servis par
`api.vibestarter.pro` à l'ouverture d'un projet, derrière un compte. Ils ne sont pas
dans ce dossier. Voir `docs/FICHE-VIBESTARTER.md`.

Tout le reste — interface, v3d, moteur, plugin, docs — fonctionne ici.
