# bin/v3d — l'outil de modélisation 3D de VibeStarter

`bin/v3d` est le binaire de modélisation 3D en ligne de commande de VibeStarter
(8,06 Mo, ELF x86-64, Linux). Il tourne sous WSL 2 ou dans n'importe quel Linux.

```
v3d 0.1.0 commit 2c6aef84a54f76da83f2d9586f25d248e34ca717 package 2 scene 9 x86_64-linux
sha256 : f4c2c7e3d7a0d4816c36e73ac06127e03e29f3530067bb0c30faaa84029c47c4
```

## Installer

```bash
cp bin/v3d ~/v3d && chmod +x ~/v3d
~/v3d --version
```

Dépendances : `libc.so.6`, `libgcc_s.so.1`. Rien d'autre.

## Utiliser

```bash
v3d new                       # crée scene.v3d
vim build.v3                  # écrire le script
v3d run build.v3              # construit la scène
v3d look                       # rendu console
v3d publish pkg               # exporte le paquet
```

Un script minimal :

```
mat stud color=#cccccc
add box a size=2,1,2
paint a stud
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

## Documentation

- `docs/v3d-manuel.txt` — le manuel intégré complet (2,8 Mo)
- `docs/v3d-grammar.gbnf` — la grammaire du langage de script, en GBNF
- `docs/v3d-verbes.txt` — les verbes extraits
- `docs/v3d-manifest-example.json` — un vrai manifest de publish
- `docs/v3d-wsl.md` — le mode d'emploi WSL, options, cycle avec Claude Code

## Origine et licence

`v3d` est un outil **propriétaire** de VibeStarter. Son code source n'est pas publié.
Ce binaire provient de l'image invitée `vibestarter-guest.squashfs` de l'application
VibeStarter 4.7.3. Il est déposé ici pour archivage et usage personnel.
Tous les droits sur v3d appartiennent à leurs auteurs.
