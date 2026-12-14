"""
snapshot.py - zapis i odczyt snapshotu danych dashboardu.

Scraper przed wygenerowaniem HTML zapisuje wszystkie dane wejściowe
dashboardu do jednego pliku JSON (output/dashboard_snapshot.json).
Dzięki temu można potem przebudować HTML (build_dashboard.py)
bez ponownego scrapowania, bez sieci i bez logowania.
"""

import json
import os

# Wersja schematu snapshotu — zwiększaj przy zmianie struktury "inputs"
SCHEMA_VERSION = 1

# Domyślna ścieżka pliku snapshotu (względem katalogu projektu)
SNAPSHOT_PATH = os.path.join("output", "dashboard_snapshot.json")

# Wejścia prognozy zapisywane per kolejka — tuner potrzebuje ich, żeby
# przeliczyć pełny pipeline predict_points na danych historycznych.
PREDICTION_INPUTS_PATH = os.path.join("output", "prediction_inputs.json")

# Ile ostatnich kolejek trzymać na zawodnika (wystarczy dla lookback <= 7)
ROUNDS_PER_PLAYER = 10


def build_snapshot(inputs: dict, generated_at: str) -> dict:
    """Buduje słownik snapshotu ze stałą kolejnością kluczy:
    schema_version, generated_at, inputs."""
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": generated_at,
        "inputs": inputs,
    }


def save_dashboard_snapshot(inputs: dict, generated_at: str, path: str = SNAPSHOT_PATH) -> str:
    """Zapisuje snapshot danych dashboardu ATOMOWO.

    Najpierw piszemy do pliku tymczasowego (path + ".tmp"), robimy flush
    i fsync, a dopiero potem os.replace — dzięki temu nawet przy przerwaniu
    skryptu w połowie zapisu stary snapshot nie zostanie uszkodzony.
    Zwraca ścieżkę zapisanego pliku.
    """
    data = build_snapshot(inputs, generated_at)

    # Upewnij się, że katalog nadrzędny istnieje (np. output/)
    parent_dir = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent_dir, exist_ok=True)

    tmp_path = path + ".tmp"  # plik tymczasowy w tym samym katalogu
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)  # bez sort_keys — kolejność kluczy zostaje
        f.flush()
        os.fsync(f.fileno())  # wymuś zapis na dysk przed atomowym podmianą
    os.replace(tmp_path, path)
    return path


def load_dashboard_snapshot(path: str = SNAPSHOT_PATH):
    """Wczytuje snapshot jako słownik. Zwraca None, gdy plik nie istnieje."""
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# ============================================================
# WEJŚCIA PROGNOZY (dla auto-tunera)
# ============================================================


def build_prediction_inputs(round_number, players_for_pred, pred_fdr, pred_fixtures,
                            player_ids=None):
    """Zbuduj zwartą migawkę danych, z których liczona była prognoza.

    Tunerek dostaje dzięki temu: punkty/minuty/kartki z ostatnich kolejek,
    xG/xA/goals_prevented, FDR rywala i mecze kolejki — czyli wszystko,
    czego predict_points potrzebuje do pełnego przeliczenia.
    """
    keep = {str(pid) for pid in player_ids} if player_ids is not None else None

    players = {}
    for p in players_for_pred:
        pid = str(p.get("player_id", ""))
        if not pid or (keep is not None and pid not in keep):
            continue

        rounds = sorted(p.get("rounds", []),
                        key=lambda r: r.get("round", 0), reverse=True)[:ROUNDS_PER_PLAYER]
        players[pid] = {
            "player_id": pid,
            "name": p.get("name", ""),
            "team": p.get("team", ""),
            "position": p.get("position", ""),
            # Tylko pola, których predict_points faktycznie używa
            "rounds": [
                {
                    "round": r.get("round"),
                    "points": r.get("points", 0),
                    "minutes": r.get("minutes", 0),
                    "played": bool(r.get("played")),
                    "yellow_cards": r.get("yellow_cards", 0),
                    "red_cards": r.get("red_cards", 0),
                }
                for r in rounds
            ],
            "xg_per_90": p.get("xg_per_90"),
            "xa_per_90": p.get("xa_per_90"),
            "goals_prevented": p.get("goals_prevented"),
        }

    return {
        "round": round_number,
        "players": players,
        # defaultdict(list) → zwykły dict, żeby JSON był czytelny
        "fdr": {k: list(v) for k, v in dict(pred_fdr).items()},
        "fixtures": {k: list(v) for k, v in dict(pred_fixtures).items()},
    }


def save_prediction_inputs(round_number, players_for_pred, pred_fdr, pred_fixtures,
                           player_ids=None, path=PREDICTION_INPUTS_PATH):
    """Zapisz wejścia prognozy dla kolejki ATOMOWO (jak snapshot).

    Kolejka jest kluczem — kolejne uruchomienia w trakcie tej samej kolejki
    nadpisują wpis najnowszymi danymi (tak jak nadpisujemy prognozę).
    """
    if not round_number:
        return None

    payload = load_prediction_inputs(path) or {}
    payload[str(round_number)] = build_prediction_inputs(
        round_number, players_for_pred, pred_fdr, pred_fixtures, player_ids
    )

    # Trzymamy tylko ostatnie 20 kolejek — plik nie rośnie w nieskończoność
    def _round_key(key):
        try:
            return int(key)
        except (ValueError, TypeError):
            return -1

    if len(payload) > 20:
        keep = sorted(payload, key=_round_key)[-20:]
        payload = {k: payload[k] for k in keep}

    parent_dir = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent_dir, exist_ok=True)
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, path)
    return path


def load_prediction_inputs(path=PREDICTION_INPUTS_PATH):
    """Wczytuje wejścia prognoz. Zwraca {} gdy plik nie istnieje lub jest uszkodzony."""
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, IOError, OSError):
        return {}
