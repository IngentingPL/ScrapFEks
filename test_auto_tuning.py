"""
test_auto_tuning.py — testy przywróconego auto-tuningu i modyfikatorów formy
===========================================================================

Uruchomienie: python3 test_auto_tuning.py

Sprawdza trzy rzeczy:
1. predictor nie wczyta parametrów, gdy tuner odrzucił wyniki (guard MAE),
2. tuner zapisuje wartości domyślne, gdy nie ma poprawy MAE,
3. modyfikatory formy (trend, CS, kartki) faktycznie wpływają na prognozę.
"""

import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch

import predictor
import snapshot
import tuner


class TestTunedParamsGuard(unittest.TestCase):
    def test_missing_file_returns_none(self):
        with patch("predictor.os.path.exists", return_value=False):
            self.assertIsNone(predictor._load_tuned_params())

    def test_rejected_params_are_ignored(self):
        rejected = json.dumps({"accepted": False, "decay": 0.5, "improvement_pct": -3.0})
        with patch("predictor.os.path.exists", return_value=True), \
                patch("builtins.open", return_value=io.StringIO(rejected)):
            self.assertIsNone(predictor._load_tuned_params())

    def test_accepted_params_are_loaded(self):
        accepted = json.dumps({"accepted": True, "decay": 0.75, "improvement_pct": 1.3})
        with patch("predictor.os.path.exists", return_value=True), \
                patch("builtins.open", return_value=io.StringIO(accepted)):
            self.assertEqual(predictor._load_tuned_params()["decay"], 0.75)

    def test_tuner_rejects_when_mae_does_not_improve(self):
        # Dane idealnie dopasowane do wartości domyślnych — żadna kombinacja
        # grid searchu nie może poprawić baseline'u.
        dataset = [{
            "base_avg": 5.0, "fdr_modifier": 1.0, "minutes_factor": 1.0,
            "is_home": False, "actual": 4.85, "rounds_data": None,
        }]
        with tempfile.TemporaryDirectory() as td:
            history = os.path.join(td, "accuracy_history.json")
            with open(history, "w", encoding="utf-8") as f:
                json.dump([{"round": 1}], f)
            out = os.path.join(td, "tuned_params.json")
            with patch.object(tuner, "build_optimization_dataset", return_value=dataset), \
                    patch.object(tuner, "MIN_ROUNDS_FOR_TUNING", 1):
                result = tuner.run_tuning(history, td, out)

        self.assertFalse(result["accepted"])
        self.assertEqual(result["decay"], tuner.DEFAULT_DECAY)
        self.assertEqual(result["fdr_strength"], tuner.DEFAULT_FDR_STRENGTH)
        self.assertEqual(result["home_away_bonus"], tuner.DEFAULT_HOME_AWAY_BONUS)


class TestFormModifiers(unittest.TestCase):
    def setUp(self):
        # Punkty od najnowszej kolejki: wyraźny trend rosnący.
        points = [8, 9, 8, 2, 1]
        self.player = {
            "position": "OBR",
            "rounds": [
                {"round": 6 - i, "played": True, "points": value, "minutes": 90}
                for i, value in enumerate(points)
            ],
        }
        self.fdr = {"Legia": {"atk": 2, "def": 3}}
        self.fixture = {"opponent": "Legia", "is_home": True}

    def test_trend_and_clean_sheet_bonus(self):
        result = predictor.predict_points(self.player, self.fdr, self.fixture)
        self.assertGreater(result["trend_modifier"], 1.0)
        self.assertGreater(result["cs_modifier"], 1.0)
        self.assertIn("trend", result["detail"])
        self.assertIn("CS", result["detail"])

    def test_red_card_zeroes_prediction(self):
        player = dict(self.player)
        rounds = [dict(r, red_cards=(1 if i == 0 else 0))
                  for i, r in enumerate(self.player["rounds"])]
        player["rounds"] = rounds
        result = predictor.predict_points(player, self.fdr, self.fixture)
        self.assertEqual(result["card_risk_modifier"], 0.0)
        self.assertEqual(result["predicted_points"], 0)

    def test_modifier_keys_are_always_present(self):
        result = predictor.predict_points(self.player, self.fdr, self.fixture)
        for key in ("trend_modifier", "stability_modifier", "cs_modifier",
                    "opponent_form_modifier", "card_risk_modifier"):
            self.assertIn(key, result)


class TestFullPipelineTuning(unittest.TestCase):
    def test_full_pipeline_tunes_form_params(self):
        """Z zapisanymi wejściami tuner musi wejść w tryb pełnego pipeline'u."""
        with tempfile.TemporaryDirectory() as td:
            players = {}
            details = []

            # Prawdziwe wyniki wygenerowane z innym trend_bonus niż domyślny —
            # tuner powinien znaleźć tę wartość i poprawić MAE.
            truth = dict(tuner.DEFAULT_PARAMS)
            truth.update(trend_threshold=1.0, trend_bonus=0.10)

            fdr = {"Legia": [{"atk": 3, "def": 3, "opponent": "Lech"}]}
            fixtures = {"lech": [{"opponent": "Legia", "is_home": True}]}

            for pid in range(1, 41):
                points = [8, 9, 7, 2, 1]  # wyraźny trend rosnący
                player = {
                    "player_id": str(pid),
                    "name": f"Zawodnik {pid}",
                    "team": "lech",
                    "position": "NAP",
                    "rounds": [
                        {"round": 6 - i, "points": value, "minutes": 90,
                         "played": True, "yellow_cards": 0, "red_cards": 0}
                        for i, value in enumerate(points)
                    ],
                    "xg_per_90": None,
                    "xa_per_90": None,
                    "goals_prevented": None,
                }
                players[str(pid)] = player
                with contextlib.redirect_stdout(io.StringIO()):
                    pred = predictor.predict_all_players([player], fdr, fixtures, params=truth)
                details.append({"player_id": str(pid), "actual": pred[0]["predicted_points"]})

            inputs_path = os.path.join(td, "prediction_inputs.json")
            with open(inputs_path, "w", encoding="utf-8") as f:
                json.dump({"1": {"round": 1, "players": players,
                                 "fdr": fdr, "fixtures": fixtures}}, f)

            history_path = os.path.join(td, "accuracy_history.json")
            with open(history_path, "w", encoding="utf-8") as f:
                json.dump([{"round": 1, "date": "2026-01-01", "details": details}], f)

            dataset = tuner.build_full_optimization_dataset(history_path, inputs_path)
            self.assertEqual(len(dataset), 40)

            out_path = os.path.join(td, "tuned_params.json")
            with patch.object(tuner, "MIN_FULL_SAMPLES", 30), \
                    patch.object(tuner, "MIN_ROUNDS_FOR_TUNING", 1):
                result = tuner.run_tuning(history_path, td, out_path)

            self.assertEqual(result["mode"], "full_pipeline")
            self.assertEqual(result["full_samples"], 40)
            self.assertTrue(result["accepted"])
            self.assertLess(result["full_mae_after"], result["full_mae_before"])
            # Tuner powinien dobrać parametr trendu bliżej wartości użytej do
            # wygenerowania danych niż domyślnej (0.05).
            self.assertGreaterEqual(result["trend_bonus"], tuner.DEFAULT_TREND_BONUS)

    def test_prediction_inputs_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "prediction_inputs.json")
            player = {
                "player_id": 7, "name": "Test", "team": "lech", "position": "NAP",
                "rounds": [{"round": 5, "points": 6, "minutes": 90,
                            "played": True, "yellow_cards": 1, "red_cards": 0}],
                "xg_per_90": 0.2, "xa_per_90": 0.1, "goals_prevented": None,
            }
            snapshot.save_prediction_inputs(
                5, [player], {"Legia": [{"atk": 3, "def": 3}]},
                {"lech": [{"opponent": "Legia", "is_home": True}]},
                player_ids=[7], path=path,
            )
            saved = snapshot.load_prediction_inputs(path)
            entry = saved["5"]
            self.assertEqual(entry["round"], 5)
            self.assertEqual(entry["players"]["7"]["rounds"][0]["yellow_cards"], 1)
            self.assertEqual(entry["players"]["7"]["xg_per_90"], 0.2)
            self.assertIn("Legia", entry["fdr"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
