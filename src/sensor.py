from __future__ import annotations
from datetime import date, datetime
import numpy as np

class visitor():

    _PROFIL_HORAIRE = (
        0.00, 0.00, 0.00, 0.00, 0.00, 0.00,  # 00h - 05h
        0.35, 0.65, 0.95, 1.20, 1.35, 1.40,  # 06h - 11h
        1.25, 1.30, 1.35, 1.20, 1.15, 130,    # 12h - 17h
        0.0, 0.00, 0.00, 0.00, 0.00, 0.00    # 18h - 23h
    )
    def __init__(self, avg_visitors: float, std_visitors: float, seed:int = 1, perc_break: float = 0.05, perc_malfunction: float = 0.03) -> None:
        self.avg_visitors = avg_visitors
        self.std_visitors = std_visitors
        self.seed = seed
        self.perc_break = perc_break
        self.perc_malfunction = perc_malfunction

    def get_visitors(self, date:date|datetime|str, hour:int|None = None)-> int:
        # Generate a constant number of visitors based on the day and hour
        day_norm = self._normaliser_creneau(date, hour)
        np.random.seed(seed=self.seed)
        visit = np.random.normal(self.avg_visitors, self.std_visitors)
        nb_visit = int(visit * self._PROFIL_HORAIRE[day_norm[1]])

        proba_malfunction = np.random.random()
        if proba_malfunction < self.perc_malfunction:
            print("Sensor malfunction detected. No visitors counted.")
            nb_visit = None  # Simulate a malfunction where no visitors are counted
        if np.random.rand() < self.perc_break:
            print("Sensor break detected. Fewer visitors counted.")
            nb_visit = 0.2  # Simulate a break where less than 1 visitor are counted
  
        return nb_visit

    @staticmethod
    def _normaliser_creneau(jour: date | datetime | str, heure: int | None) -> tuple[date, int]:
        if isinstance(jour, datetime):
            jour_norm = jour.date()
            heure_norm = jour.hour if heure is None else heure
        elif isinstance(jour, str):
            dt = datetime.fromisoformat(jour)
            jour_norm = dt.date()
            heure_norm = dt.hour if heure is None else heure
        else:
            jour_norm = jour
            if heure is None:
                raise ValueError("You need to give an hour (0..23) if the day is a date object")
            heure_norm = heure

        if not 0 <= heure_norm <= 23:
            raise ValueError("L'heure doit être comprise entre 0 et 23.")
        return jour_norm, heure_norm
            
if __name__ == "__main__":
    visitor_generator = visitor(avg_visitors=100, std_visitors=20, seed=2)
    test_date = date(2024, 6, 15)
    test_hour = 0
    while test_hour < 23:
        test_hour += 1
        visitors_count = visitor_generator.get_visitors(test_date, test_hour)
        print(f"Estimated visitors on {test_date} at {test_hour}:00 is {visitors_count}")
    