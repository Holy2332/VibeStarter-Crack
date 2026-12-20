# v3d sous WSL — mode d'emploi

Testé le 19/12/2026 : le binaire `v3d` (ELF x86-64) tourne dans WSL 2 (Ubuntu, glibc 2.43)
sans la VM VibeStarter.

## Installer

Depuis WSL, en root :

```bash
install -m 755 /mnt/c/<chemin>/bin/v3d /usr/local/bin/v3d
v3d --version
# v3d 0.1.0 commit 2c6aef84a54f76da83f2d9586f25d248e34ca717 package 2 scene 9 x86_64-linux
```

Ou sans installer, juste pour un essai :

```bash
chmod +x ./bin/v3d && ./bin/v3d --version
```

Depuis PowerShell, appeler WSL directement :

```powershell
wsl -e v3d --version
wsl -e v3d new
wsl -e v3d run build.v3
```

Dépendances : `libc.so.6`, `libgcc_s.so.1` — rien d'autre.

## Le cycle de travail

```bash
v3d new                       # crée scene.v3d (vide, style=stud)
vim build.v3                  # écrire le script
v3d run build.v3              # construit la scène, affiche « + a 12t 24v 2x1x2 at 0,0,0 »
v3d look                      # rendu console du résultat
v3d publish pkg               # exporte le paquet
```

`v3d publish pkg` sort :

```
pkg/
├── manifest.json
├── meshes/<sha256>.glb
├── textures/<sha256>.png
└── apercu/planche.png
    apercu/modele.glb
```

## Un script minimal qui passe

```
mat stud color=#cccccc
add box a size=2,1,2
paint a stud
```

Sortie de `v3d run` :

```
+ a 12t 24v 2x1x2 at 0,0,0
+ mat stud color=#cccccc metal=0 rough=0.5
= 1 objects 12t asset: ok; whole 2x1x2 from y=-0.5 (0.5 under the floor);
  0.4x a player (5 studs); 1 MeshPart, a 12t (20000 per MeshPart)
```

## Les refus — c'est là que le message compte

`v3d` refuse avant d'écrire, et il **dit pourquoi et quoi faire** :

```
refused publish-faults: 1 fault a player would see: b floats 0.75 from a along -y
  [floats]; fix: move it by 0,-0.75,0; or, kept on purpose: publish pkg allow=b:floats
```

```
refused not-found at 3:1 (paint a stud): no material named stud;
  fix: create it with: mat stud color=#rrggbb
```

C'est ce qui rend l'outil pilotable par un agent : la correction est écrite dans l'erreur.

## Les options globales

```
--scene <file>   le fichier de scène (défaut : scene.v3d)
--json           sortie JSON
--force          écrase
--check          vérifie seulement, n'applique rien
--fresh          reconstruit depuis le script
--outside        inclut ce qui sort de la scène
--all            tous les objets
--grammar        la grammaire du langage (GBNF)
--help / --version
```

## Avec Claude Code

1. lancer Claude Code **dans WSL**, d'un dossier de travail
2. lui donner le contexte : `v3d spec` (le manuel intégré) ou `docs/v3d-manuel.txt`
3. demander un modèle — il écrit le `.v3`, lance `v3d run`, lit les refus, corrige
4. `v3d publish` sort le paquet

Le binaire doit être dans le `PATH` (ou donné par son chemin complet à chaque appel).

## Ce qui n'est pas fourni

- le code source de v3d (privé, jamais publié) — voir docs/FICHE-VIBESTARTER.md
- la documentation officielle en ligne : elle n'existe pas, tout est dans `v3d spec`

