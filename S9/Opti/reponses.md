# 1

Une solution candidate est un vecteur binaire x = [x_0, ..., x_(N-1)] :

- x_i = 1 signifie que l'objet i est dans le sac ;
- x_i = 0 signifie que l'objet i n'est pas dans le sac.

L'espace de recherche est {0, 1}^N.
Cela comprend les candidats qui dépassent la capacité.

# 2

En Python, on utilise une liste de N entiers égaux à 0 ou 1 :
`x = [1, 0, 1, 0]`

Deux listes de même taille stockent les données des objets : poids[i] et valeurs[i]. La capacité est un nombre. La représentation d'une solution occupe O(N) mémoire et permet l'accès ou la modification d'un bit en O(1).

# 3

## A

Le problème consiste à maximiser la valeur totale :
V(x) = somme, pour i de 0 à N-1, de v_i * x_i
sous la contrainte :
P(x) = somme, pour i de 0 à N-1, de p_i * x_i <= C.

Pour évaluer tous les vecteurs binaires avec une seule fonction, on choisit :
f(x) = V(x) si P(x) <= C ;
f(x) = -infini sinon.

Implémenté dans le fichier `sac_a_doc.py`

## b

Le bit-flip inverse exactement un bit de la solution : 0 devient 1 et
1 devient 0. Pour une position i, le voisin y vérifie :
y_i = 1 - x_i ;
y_j = x_j pour tout j différent de i.

Il y a exactement N voisins distincts dans {0, 1}^N, un pour chaque bit.

# 4

Entrées : une solution binaire x de taille N, un indice i avec 0 <= i < N.
Sortie : un nouveau vecteur y qui diffère de x uniquement à l'indice i.

Algorithme BitFlip(x, i)
y <- copie de x
y[i] <- 1 - y[i]
retourner y
Fin

L'indice est fourni en entrée pour pouvoir parcourir systématiquement tous
les voisins lors de l'exploration Best. Pour tirer un voisin au hasard,
on pourrait choisir i uniformément entre 0 et N-1, si N > 0.
La copie coûte O(N) en temps et en mémoire et l'inversion coûte O(1).

# 5

Voir la fonction bit_flip(x, i) dans sac_a_dos.py. Elle crée une copie,
inverse le bit demandé et renvoie le voisin sans modifier l'original.
Elle lève IndexError si i n'est pas dans l'intervalle [0, N[.
Pour N = 0, aucun voisin ne peut être généré.
