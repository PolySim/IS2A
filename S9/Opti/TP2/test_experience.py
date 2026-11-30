import unittest
from decimal import Decimal
from itertools import product

from experience import DOSSIER, comparer, lire_instance, optimum_exact
from sac_a_dos import objectif


class ExperienceTests(unittest.TestCase):
    def test_reference_exacte_contre_enumeration(self):
        objets = [(4, 0, 0), (5, 2, 0), (6, 3, 0), (9, 4, 0)]
        for capacite in range(11):
            scores = [
                objectif([(v, p, bit) for (v, p, _), bit in zip(objets, bits)], capacite)
                for bits in product((0, 1), repeat=len(objets))
            ]
            self.assertEqual(optimum_exact(objets, capacite), max(scores))

    def test_instance_decimale_exacte(self):
        objets, capacite, echelle = lire_instance(DOSSIER / "instances" / "f5_l-d_kp_15_375")
        self.assertEqual(objets[0], (125126, 56358531, 0))
        self.assertEqual(Decimal(optimum_exact(objets, capacite)) / echelle, Decimal("481.069368"))

    def test_comparaison_sans_perturbation(self):
        objets = [(4, 3, 0), (6, 3, 0)]
        resultats = comparer(objets, 3, iterations=0, repetitions=4, optimum=6)
        self.assertEqual([(score, voisins) for score, voisins, _ in resultats["First"]], [(4, 3)] * 4)
        self.assertEqual([(score, voisins) for score, voisins, _ in resultats["Best"]], [(6, 4)] * 4)


if __name__ == "__main__":
    unittest.main()
