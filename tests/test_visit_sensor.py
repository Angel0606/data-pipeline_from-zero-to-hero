from datetime import date, datetime
import unittest

from src.sensor import visitor

class TestVisitor(unittest.TestCase):

    def test_determinisme_meme_creneau(self):
        sim = visitor(avg_visitors=120, std_visitors=0.25, seed=2)

        v1 = sim.get_visitors(date(2026, 12, 21), 10)
        v2 = sim.get_visitors(datetime(2026, 12, 21, 10, 0))
        v3 = sim.get_visitors("2026-12-21T10:45:00")

        self.assertEqual(v1, v2)
        self.assertEqual(v2, v3)
        self.assertIsInstance(v1, int)
        self.assertGreaterEqual(v1, 0)

    def test_seed_change_le_resultat(self):
        sim_a = visitor(avg_visitors=120, std_visitors=0.25, seed=1)
        sim_b = visitor(avg_visitors=120, std_visitors=0.25, seed=2)

        valeurs_a = [sim_a.get_visitors(date(2026, 12, 21), h) for h in range(24)]
        valeurs_b = [sim_b.get_visitors(date(2026, 12, 21), h) for h in range(24)]

        self.assertNotEqual(valeurs_a, valeurs_b)   


    def test_heure_explicite_surcharge_datetime(self):
        sim = visitor(avg_visitors=100, std_visitors=0.0, seed=2)

        attendu = sim.get_visitors(date(2026, 12, 21), 18)
        obtenu = sim.get_visitors(datetime(2026, 12, 21, 2, 0), hour=18)

        self.assertEqual(obtenu, attendu)


    def test_effet_nuit(self):
        sim = visitor(avg_visitors=100, std_visitors=0.0, seed=3)

        nuit = sim.get_visitors(date(2026, 12, 21), 18)   # nuit
        jour = sim.get_visitors(date(2026, 12, 26), 10)  # jour

        self.assertLess(nuit, jour)

    def test_effet_weekend_sans_variation(self):
        sim = visitor(avg_visitors=100, std_visitors=0.0, seed=3)

        lundi = sim.get_visitors(date(2026, 12, 21), 10)   # lundi
        samedi = sim.get_visitors(date(2026, 12, 26), 10)  # samedi

        self.assertEqual(samedi, lundi)


    def test_borne_zero_si_variation_extreme(self):
        sim = visitor(avg_visitors=10, std_visitors=5.0, seed=2)

        valeurs = [sim.get_visitors(date(2026, 12, 21), h) for h in range(24)]
        self.assertTrue(all(v >= 0 for v in valeurs))

if __name__ == "__main__":
    unittest.main()