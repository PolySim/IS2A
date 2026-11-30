# TP3 — Rétro-ingénierie, module 1

## Résultats

| Exercice       | Entrée acceptée                      | Preuve principale                                 |
| -------------- | ------------------------------------ | ------------------------------------------------- |
| `01_string`    | `Ors0n Sco77 C4rd` (argument unique) | Chaîne de `.rodata` passée directement à `strcmp` |
| `02_nostring`  | `Ar7hUr c. Cl4rk3` (argument unique) | Tampon réécrit octet par octet avant `strcmp`     |
| `03_stat_link` | `1984` (sur l’entrée standard)       | Inversion du XOR appliqué à l’entier lu           |

Les trois réponses ont été confirmées à l’exécution, avec un témoin négatif pour chacune.

## 01 — `01_string` : chaîne en clair

`strings -a -t x 01_string` donne notamment :

```text
2004 Usage: %s <password>
201a Ors0n Sco77 C4rd
202b Good password
203a Wrong password
```

La présence d’une chaîne ne suffit pas à prouver qu’elle est acceptée. Dans `main`, le test à `0x1166` exige `argc == 2`. À `0x118e`, `rdi` reçoit `argv[1]`, à `0x1192`, `rsi` reçoit l’adresse `0x201a` dans `.rodata`. L’appel `strcmp@plt` à `0x1199` compare donc l’argument avec cette chaîne. Si `eax == 0`, le bloc à `0x11a7` charge le message `Good password`, sinon le saut à `0x11a1` mène à `Wrong password`.

## 02 — `02_nostring` : chaîne reconstruite sur la pile

`strings` trouve ici aussi `Ors0n Sco77 C4rd`, à l’offset `0x2010`. `main` copie réellement cette chaîne depuis `.rodata` vers le tampon à `[rbp-0x30]`, avec son zéro terminal. Mais lorsque `argc == 2`, les 16 instructions `mov byte ptr` de `0x1259` à `0x1295` remplacent ses 16 caractères. Le zéro copié à `[rbp-0x20]` reste intact. La lecture des octets immédiats dans l’ordre des écritures donne :

```text
41 72 37 68 55 72 20 63 2e 20 43 6c 34 72 6b 33 00
 A  r  7  h  U  r     c  .     C  l  4  r  k  3 \0
```

À `0x12a1`, `rsi` reçoit l’adresse de **ce tampon réécrit**, `rdi` contient `argv[1]`. C’est cette valeur que compare le `strcmp@plt` à `0x12a5`. La chaîne initiale est donc un faux candidat, ce que confirme l’essai négatif.

Le fichier comporte aussi un constructeur : `.init_array` référence `init` à `0x1170`. Avant `main`, il appelle `ptrace(PTRACE_TRACEME, …)` entre deux lectures `rdtsc` et appelle `exit(0)` si `ptrace` renvoie `-1` ou si l’écart dépasse `0x30d40` (200 000 unités du compteur). Les essais ont été réalisés sans traceur et sans modifier le binaire ni désactiver ce contrôle.

## 03 — `03_stat_link` : comparaison d’un entier après XOR

`objdump -f -p 03_stat_link` donne le point d’entrée `0x4018c0`. À `0x4018d8`, le démarrage passe `0x4019f0` dans `rdi` à la routine d’amorçage : c’est le `main` retrouvé malgré l’absence de symbole. On peut le recouper avec les références aux messages dans `.rodata` : `Enter a number: ` à `0x4b6004`, `%i` à `0x4b6015`, `Good password` à `0x4b6018` et `Wrong password` à `0x4b6027`.

```asm
401a0d  lea rdi, [rip + 0xb4601]   , format "%i"
401a14  lea rsi, [rbp - 0x8]        , destination de l’entier
401a1a  call 0x40ba10              , lecture de type scanf
401a1f  mov eax, dword ptr [rbp - 0x8]
401a22  xor eax, 0x2323
401a27  cmp eax, 0x24e3
401a2c  jne 0x401a45               , branche « Wrong password »
```

Le XOR s’annule quand on applique deux fois le même masque. Il faut donc saisir `0x24e3 ^ 0x2323 = 0x07c0 = 1984`. Vérification : `1984 ^ 0x2323 == 0x24e3`, alors que `1985 ^ 0x2323 == 0x24e2`. Le format `%i` explique que `0x7c0` soit aussi accepté.

## Validation expérimentale

| Commande (dans le conteneur)            | Sortie standard observée          | Code |
| --------------------------------------- | --------------------------------- | ---: |
| `./01_string`                           | `Usage: ./01_string <password>`   |    0 |
| `./01_string 'invalide'`                | `Wrong password`                  |    0 |
| `./01_string 'Ors0n Sco77 C4rd'`        | `Good password`                   |    0 |
| `./02_nostring`                         | `Usage: ./02_nostring <password>` |    0 |
| `./02_nostring 'Ors0n Sco77 C4rd'`      | `Wrong password`                  |    0 |
| `./02_nostring 'Ar7hUr c. Cl4rk3'`      | `Good password`                   |    0 |
| `printf '%s\n' 1984 \| ./03_stat_link`  | `Enter a number: Good password`   |    0 |
| `printf '%s\n' 1985 \| ./03_stat_link`  | `Enter a number: Wrong password`  |    0 |
| `printf '%s\n' 0x7c0 \| ./03_stat_link` | `Enter a number: Good password`   |    0 |

**Bilan : 9 essais concordants sur 9.** Le code de retour ne distingue pas succès et refus : c’est le texte affiché qui valide la réponse.
