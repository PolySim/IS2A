# TP3 — Rétro-ingénierie, module 2 : `base_ique`

**Résultat :** le programme affiche `Good password` avec `Cl1FFoRd+d+S1m4K` comme seul argument.

## 1. Acquisition et commandes statiques

```sh
work=$(mktemp -d /tmp/polytech-module2.XXXXXX)
cd "$work" || exit 1
curl -fsSL -o base_ique 'https://tvantroys.plil.fr/ISIA5/S9_securite/cours/chap4_reverse/mooc/module_2/exercices/base_ique'
file base_ique
wc -c base_ique
shasum -a 256 base_ique
strings -a -t x base_ique
objdump -f -p -h -R base_ique
objdump -s -j .rodata base_ique
objdump -d -M intel --no-show-raw-insn base_ique
```

`file` identifie un ELF 64 bits x86-64 pour Linux, PIE, lié dynamiquement et sans symboles de fonctions internes (`stripped`). Taille : **14 624 octets**. SHA-256 : `f45ad19738f11502f609029090555429f68b002c18adf0ae89b2a8d9a7ea5c7d`.

## 2. Retrouver `main` et suivre la branche de succès

Le point d’entrée est `0x10e0`. À `0x10f8`, le code charge `0x15c0` dans `rdi`, premier argument de l’appel indirect à `0x10ff`. La relocation du pointeur à `0x3fd8` identifie cet appel comme `__libc_start_main` : `0x15c0` est donc l’adresse de `main`.

| Instruction       | Ce qu’elle établit                                                                                             |
| ----------------- | -------------------------------------------------------------------------------------------------------------- |
| `0x15d6`–`0x15da` | Il faut `argc == 2`, sinon, affichage de `Usage: %s <password>` (chaîne à `0x204b`).                           |
| `0x1600`–`0x1604` | `argv[1]` est passé à la routine `0x1440`.                                                                     |
| `0x160d`–`0x1612` | Si la routine renvoie `NULL`, saut à `0x1660` (`Invalid format`).                                              |
| `0x1618`–`0x1623` | `strcmp` compare le tampon décodé (`rdi`) à la constante de `.rodata` à `0x2061` (`rsi`).                      |
| `0x1628`–`0x162b` | Si `strcmp` renvoie zéro, on poursuit à `0x1631` (`Good password`), sinon, saut à `0x1644` (`Wrong password`). |

## 3. Identifier et inverser le décodage

- `0x1440` appelle `strlen`, puis teste `longueur & 3` (`0x145b`) : la longueur doit être multiple de quatre. L’appel à `0x12e0` (`0x1478`) vérifie ensuite les caractères `A–Z`, `a–z`, `0–9`, `+` et `/`, avec `=` admis seulement en toute dernière position.
- `0x13e0` utilise `strchr` pour trouver l’indice d’un caractère dans une table. La relocation à `0x4078` pointe vers `0x200a`, où se trouve l’alphabet `+xz1/Dbg2FL5AHmRYKG0irVIOphZ7oj4e9ucMyBlvWXdSawTCJtPqUk6QnsN83Ef`. C’est une permutation des 64 symboles standard, pas le mot de passe lui-même.
- Entre `0x1524` et `0x1580`, quatre indices `a, b, c, d` donnent trois octets : `(a << 2) | (b >> 4)`, `((b & 15) << 4) | (c >> 2)` et `((c & 3) << 6) | d`. La boucle avance de quatre caractères et trois octets, puis ajoute un zéro terminal à `0x15a1`. Ce sont les assemblages de bits de Base64, avec une table différente.

La cible de `strcmp` est `c2 70 c9 25 d3 eb 02 b0 2c 0c e7 d1 00`, le dernier `00` étant le terminateur. Pour obtenir l’argument, on encode les **12 octets utiles** en Base64 standard (`wnDJJdPrArAsDOfR`), puis on remplace chaque symbole par celui de même indice dans la table du binaire. Les 12 octets forment quatre groupes complets, donc aucun remplissage `=` n’est nécessaire.

```sh
python3 - <<'PY'
from base64 import b64encode
from pathlib import Path

elf = Path('base_ique').read_bytes()
standard = b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
alphabet = elf[0x200a:0x204a]  # Dans .rodata, les offsets et adresses coïncident ici.
cible = elf[0x2061:0x206d]
assert len(alphabet) == 64 and set(alphabet) == set(standard)
assert elf[0x206d] == 0

base64_std = b64encode(cible)
argument = base64_std.translate(bytes.maketrans(standard, alphabet))
indices = [alphabet.index(x) for x in argument]
reconstruit = bytes(
    octet
    for i in range(0, len(indices), 4)
    for a, b, c, d in [indices[i:i + 4]]
    for octet in ((a << 2) | (b >> 4), ((b & 15) << 4) | (c >> 2), ((c & 3) << 6) | d)
)
assert reconstruit == cible
print(cible.hex(' '), base64_std.decode(), argument.decode(), sep='\n')
PY
```

## 4. Validation

| Argument                                     | Sortie observée                 | Code |
| -------------------------------------------- | ------------------------------- | ---: |
| Aucun                                        | `Usage: ./base_ique <password>` |    0 |
| `Cl1FFoRd+d+S1m4K`                           | `Good password`                 |    0 |
| `Jl1FFoRd+d+S1m4K` (un symbole changé)       | `Wrong password`                |    0 |
| `wnDJJdPrArAsDOfR` (Base64 standard)         | `Wrong password`                |    0 |
| `ABC` (longueur invalide)                    | `Invalid format`                |    0 |
| `ABC!` (caractère invalide, longueur valide) | `Invalid format`                |    0 |

**Bilan : 6 essais concordants sur 6.** Le code de sortie `0` n’indique pas que l’argument est accepté, c’est le message qui distingue les chemins.
