import unittest
from itertools import product
from random import Random

from sac_a_dos import (
    Statistiques,
    bit_flip,
    hill_climbing,
    ils_best,
    ils_first,
    meilleur_voisin,
    objectif,
    premier_voisin,
    solution_initiale,
)


class ExplorateursTests(unittest.TestCase):
    def test_objectif_et_solution_initiale(self):
        objets = [(5, 3, 1), (4, 2, 1)]
        self.assertEqual(objectif(objets, 5), 9)
        self.assertEqual(objectif(objets, 4), float("-inf"))
        self.assertEqual(solution_initiale(objets), [(5, 3, 0), (4, 2, 0)])
        self.assertEqual(objets, [(5, 3, 1), (4, 2, 1)])

    def test_ordre_et_strategie(self):
        x = [(4, 3, 0), (6, 3, 0)]
        self.assertEqual(premier_voisin(x, 3), [(4, 3, 1), (6, 3, 0)])
        self.assertEqual(meilleur_voisin(x, 3), [(4, 3, 0), (6, 3, 1)])
        inverse = x[::-1]
        attendu = [(6, 3, 1), (4, 3, 0)]
        self.assertEqual(premier_voisin(inverse, 3), attendu)
        self.assertEqual(meilleur_voisin(inverse, 3), attendu)

    def test_ex_aequo_et_arret_sans_mouvement_neutre(self):
        x = [(4, 2, 0), (4, 1, 0), (0, 0, 0)]
        attendu = [(4, 2, 1), (4, 1, 0), (0, 0, 0)]
        for explorer in (premier_voisin, meilleur_voisin):
            with self.subTest(explorer=explorer.__name__):
                self.assertEqual(explorer(x, 2), attendu)
                stats = Statistiques()
                self.assertIs(explorer(attendu, 2, stats), attendu)
                self.assertEqual(stats.voisins_evalues, 3)
                self.assertEqual(objectif(attendu, 2), 4)

    def test_compte_les_voisins_inadmissibles_et_arrete_first_plus_tot(self):
        x = [(20, 5, 0), (5, 2, 0), (6, 2, 0)]
        stats = Statistiques()
        self.assertEqual(premier_voisin(x, 2, stats), [(20, 5, 0), (5, 2, 1), (6, 2, 0)])
        self.assertEqual(stats.voisins_evalues, 2)
        self.assertEqual(meilleur_voisin(x, 2, stats), [(20, 5, 0), (5, 2, 0), (6, 2, 1)])
        self.assertEqual(stats.voisins_evalues, 5)
        self.assertEqual(x, [(20, 5, 0), (5, 2, 0), (6, 2, 0)])

    def test_evaluation_differentielle_contre_recalcul_complet(self):
        objets = [(7, 3), (5, 2), (-2, 1), (0, 0)]
        for bits in product((0, 1), repeat=len(objets)):
            x = [(v, p, b) for (v, p), b in zip(objets, bits)]
            original = x.copy()
            voisins = [x.copy() for _ in x]
            for i, voisin in enumerate(voisins):
                bit_flip(voisin, i)
            for capacite in range(7):
                with self.subTest(bits=bits, capacite=capacite):
                    score = objectif(x, capacite)
                    ameliorants = [v for v in voisins if objectif(v, capacite) > score]
                    premier = ameliorants[0] if ameliorants else x
                    meilleur = max(ameliorants, key=lambda v: objectif(v, capacite), default=x)
                    self.assertEqual(premier_voisin(x, capacite), premier)
                    self.assertEqual(meilleur_voisin(x, capacite), meilleur)
                    self.assertEqual(x, original)

    def test_hill_climbing_part_de_la_solution_fournie_et_atteint_un_optimum_local(self):
        x = [(2, 2, 0), (5, 2, 1), (1, 0, 0)]
        for explorer in (premier_voisin, meilleur_voisin):
            with self.subTest(explorer=explorer.__name__):
                stats = Statistiques()
                resultat = hill_climbing(x, 2, explorer, stats)
                self.assertEqual(resultat, [(2, 2, 0), (5, 2, 1), (1, 0, 1)])
                self.assertEqual(stats.voisins_evalues, 6)
                for i in range(len(resultat)):
                    voisin = resultat.copy()
                    bit_flip(voisin, i)
                    self.assertLessEqual(objectif(voisin, 2), objectif(resultat, 2))
                self.assertEqual(x, [(2, 2, 0), (5, 2, 1), (1, 0, 0)])


class ILSTests(unittest.TestCase):
    def test_chaque_ils_utilise_sa_strategie_des_le_hc_initial(self):
        objets = [(4, 3, 0), (6, 3, 0)]
        for ils, score in ((ils_first, 4), (ils_best, 6)):
            with self.subTest(ils=ils.__name__):
                resultat = ils(objets, 3, 0, Random(7))
                self.assertEqual(objectif(resultat, 3), score)

    def test_depart_vide_et_sortie_du_piege(self):
        objets = [(5, 3, 0), (4, 2, 1), (4, 2, 1)]
        for ils in (ils_first, ils_best):
            with self.subTest(ils=ils.__name__):
                local = ils(objets, 4, 0, Random(7))
                self.assertEqual(local, [(5, 3, 1), (4, 2, 0), (4, 2, 0)])
                resultat = ils(objets, 4, 20, Random(7))
                self.assertEqual(resultat, [(5, 3, 0), (4, 2, 1), (4, 2, 1)])
                self.assertEqual(objectif(resultat, 4), 8)
                self.assertEqual(objets, [(5, 3, 0), (4, 2, 1), (4, 2, 1)])

    def test_reparation_retire_uniquement_des_objets_selectionnes_jusqua_faisabilite(self):
        class Tirages:
            def __init__(self):
                self.echantillons = []
                self.choix = []

            def sample(self, population, k):
                self.echantillons.append((tuple(population), k))
                return [1, 2]

            def choice(self, population):
                self.choix.append(tuple(population))
                return [1, 0][len(self.choix) - 1]

        objets = [(5, 3, 0), (4, 2, 0), (4, 2, 0)]
        for ils in (ils_first, ils_best):
            with self.subTest(ils=ils.__name__):
                rng = Tirages()
                resultat = ils(objets, 4, 1, rng)
                self.assertEqual(rng.echantillons, [((0, 1, 2), 2)])
                self.assertEqual(rng.choix, [(0, 1, 2), (0, 2)])
                self.assertEqual(objectif(resultat, 4), 8)

    def test_refuse_un_optimum_de_meme_valeur(self):
        objets = [(5, 2, 0), (5, 2, 0)]
        for ils in (ils_first, ils_best):
            with self.subTest(ils=ils.__name__):
                resultat = ils(objets, 2, 1, Random(7))  # Les deux bits sont inversés.
                self.assertEqual(resultat, [(5, 2, 1), (5, 2, 0)])

    def test_reproductibilite_solution_et_mesures(self):
        objets = [(4, 3, 0), (6, 2, 0), (5, 2, 0), (8, 4, 0), (2, 1, 0)]
        for ils in (ils_first, ils_best):
            with self.subTest(ils=ils.__name__):
                stats_a, stats_b = Statistiques(), Statistiques()
                a = ils(objets, 5, 12, Random(2025), stats_a)
                b = ils(objets, 5, 12, Random(2025), stats_b)
                self.assertEqual(a, b)
                self.assertEqual(stats_a.voisins_evalues, stats_b.voisins_evalues)
                self.assertGreater(stats_a.voisins_evalues, 0)

    def test_cas_limites_et_compteur_incluant_le_hc_initial(self):
        for ils in (ils_first, ils_best):
            with self.subTest(ils=ils.__name__):
                stats = Statistiques()
                self.assertEqual(ils([], 0, 3, Random(7), stats), [])
                self.assertEqual(stats.voisins_evalues, 0)
                self.assertEqual(ils([(6, 2, 0)], 2, 3, Random(7), stats), [(6, 2, 1)])
                self.assertEqual(stats.voisins_evalues, 8)  # 2 par HC, initial compris.
                self.assertEqual(ils([(3, 1, 1)], 0, 3, Random(7)), [(3, 1, 0)])
                self.assertEqual(ils([(3, 0, 0)], 0, 3, Random(7)), [(3, 0, 1)])


if __name__ == "__main__":
    unittest.main()
