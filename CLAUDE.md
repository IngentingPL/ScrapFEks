# CLAUDE.md – ScrapFEks

Repozytorium: https://github.com/IngentingPL/ScrapFEks/

## Czym jest projekt

ScrapFEks to automatyczny scraper i dashboard dla Fantasy Ekstraklasy (fantasy.ekstraklasa.org). Śledzi prywatną ligę "Discord FMForumCMF" oraz drużynę "Tokusatsu Soccer". Generuje dashboard HTML oraz wysyła powiadomienia na Discord przez webhook.

---

## Struktura plików

```
ScrapFEks/
├── .github/workflows/
│   ├── scrape.yml              # Główny workflow – uruchamia scraper
│   ├── archive.yml             # Archiwizacja sezonu (workflow_dispatch)
│   └── update_schedule.yml    # Aktualizacja terminarza
├── docs/
│   ├── index.html              # Wygenerowany dashboard (GitHub Pages)
│   └── logo.PNG
├── output/
│   ├── dashboard.html          # Roboczy dashboard
│   ├── discord_sent.json       # Flagi wysłanych powiadomień Discord
│   ├── fantasy_captains_*.csv  # Historia kapitanów
│   └── debug_team_*.html       # Pliki debugowe drużyn (lokalne — nie są w repo, patrz .gitignore)
├── scraper.py                  # GŁÓWNY PLIK – scraping + generowanie HTML
├── config.py                   # Globalne stałe: URL-e, nagłówki, zmienne środowiskowe
├── auth.py                     # Logowanie do fantasy.ekstraklasa.org (OAuth 2.0 + PKCE)
├── network.py                  # Warstwa HTTP: retry, cache 24h dla zewnętrznych statystyk
├── utils.py                    # Normalizacja nazw, bezpieczne konwersje typów
├── dashboard.py                # Generowanie HTML dashboardu (~2900 linii)
├── export.py                   # Zapis CSV/JSON, filtrowanie po kolejce
├── generate_from_cache.py      # Regeneruje dashboard z istniejącego JSON, bez nowego scrapowania
├── archive.py                  # Archiwizacja sezonu do docs/archive/
├── predictor.py                # Logika prognoz zawodników
├── players.py                  # Pobieranie i parsowanie danych zawodników
├── squads.py                   # Scrapowanie składów drużyn, statystyki kapitanów/ownership
├── external_stats.py           # Zewnętrzne statystyki: 90minut.pl i API ekstraklasa.org
├── karpinski_client.py         # Statystyki xG, xA, strzały, chances_created, clean_sheet, goals_conceded, goals_prevented i percentyle z API Karpińskiego (ekstraklasa-scouting), cache 24h
├── fdr.py                      # Obliczenia FDR (Fixture Difficulty Rating)
├── transfers.py                # Transfery ligowe, statystyki per 90 minut
├── schedule.py                 # Parsowanie terminarz.txt, czyszczenie starych plików, has_archive_season()
├── snapshot.py                 # Zapis/odczyt snapshotu danych dashboardu (output/dashboard_snapshot.json, atomowo)
├── build_dashboard.py          # Buduje HTML dashboardu ze snapshotu — bez sieci i logowania (domyślnie /tmp/dashboard_from_snapshot.html)
├── tuner.py                    # Optymalizacja parametrów predykcji
├── accuracy.py                 # Śledzenie trafności prognoz
├── best11.py                   # "Najlepsza Jedenastka": idealny skład z prognoz + historia (output/best11_history.json, best11_next.json)
├── ai_client.py                 # Wspólny klient AI (DeepSeek + Gemini) – używany przez newsletter.py
├── discord_notify.py           # Wysyłanie powiadomień Discord (pre-round, post-round, kapitanowie)
├── newsletter.py               # Newsletter przez DeepSeek (fallback: Gemini)
├── analytics.py                # Wspólne funkcje analityczne (hidden gem, disappointment, kapitanowie)
├── league_tracker.py           # Tracker sezonu ligowego
├── update_schedule.py          # Aktualizacja terminarza kolejek
├── manual_real_cookie.py        # Ręczny test obsługi prawdziwego cookie sesji (env FANTASY_SESSION_COOKIE)
├── manual_potential_value.py    # Ręczna diagnostyka obliczeń wartości potencjalnej
├── test_empty_guards.py         # Testy zabezpieczeń przed pustymi danymi
├── terminarz.txt               # Terminarz kolejek (daty meczów)
├── autumn_points.json          # Punkty z rundy jesiennej
├── duets.json                  # Dane par (duety) w lidze CMF
├── duets_prev_ranking.json     # Poprzedni ranking duetów
├── hockey_prev_ranking.json    # Poprzedni ranking ligi hokejowej
├── design.md                   # Dokumentacja systemu designu
├── requirements.txt            # Zależności Python
└── README.md
```

---

## Zasady – ZAWSZE przestrzegaj

1. **Czytaj przed edycją** – zawsze przeczytaj plik w całości zanim go zmienisz, nigdy nie edytuj z pamięci
2. **Nie ruszaj istniejących zakładek** – chyba że użytkownik wyraźnie o to prosi
3. **Tylko Python standard library** – bez zewnętrznych bibliotek (chyba że już są w requirements.txt)
4. **Komentarze po polsku** – krótkie, beginner-friendly, przy każdej ważniejszej zmianie
5. **Przyrostowe zmiany** – małe kroki, sprawdzaj każdy etap
6. **Jeden plik HTML** – cały CSS i JS inline w generowanym pliku, bez osobnych plików
7. **Nagłówki HTTP do fantasy.ekstraklasa.org** – używaj istniejących stałych `HEADERS` / `BROWSER_HEADERS` / `RANKING_HEADERS` w scraper.py, nie twórz nowych słowników nagłówków od zera

---

## Generowanie dashboardu

- HTML jest generowany dynamicznie przez `scraper.py` – **nie ma osobnego pliku HTML do edycji**
- CSS jest wbudowany w generowany HTML (szukaj sekcji `<style>` w funkcjach generujących)
- Dashboard trafia do `docs/index.html` (GitHub Pages) i `output/dashboard.html`

---

## Motywy CSS

Dashboard obsługuje dwa motywy – każda zmiana CSS musi działać w obu:

- **Dark** – domyślny motyw, oparty na systemie designu opisanym w `design.md` (inspirowany The Verge)
- **Fantasy** – jasny motyw, aktywowany przez klasę `html.theme-fantasy`

### Przed jakąkolwiek zmianą CSS przeczytaj `design.md` w całości.

Kluczowe zasady z `design.md` (skrót):
- Tło canvas: `#131313` (Canvas Black)
- Akcenty: `#3cffd0` (Jelly Mint) i `#5200ff` (Verge Ultraviolet) – używane oszczędnie jako "hazard tape", nie jako tło
- Tekst główny: `#ffffff`, metadane: `#949494`
- Karty: zaokrąglone rogi (20–40px), obramowanie 1px – **zero box-shadow**
- Bez gradientów – tylko solid color blocks
- Hover na linkach: zawsze `#3860be` (Deep Link Blue)

Przykład jak pisać style dla obu motywów:
```css
/* domyślnie dark */
.element { color: #fff; }
/* dla motywu fantasy */
html.theme-fantasy .element { color: #000; }
```

---

## Responsywność

Dashboard musi działać na:
- Mobile: 360px
- Tablet: 768px
- Desktop: 1440px
- Ultrawide: 3440px

Główny kontener powinien mieć `max-width` z `margin: auto` – treść nie może się rozciągać na pełną szerokość ultrawide. Używaj CSS Grid lub Flexbox z wrappingiem zamiast sztywnych szerokości pikselowych.

---

## Powiadomienia Discord

Powiadomienia są wysyłane przez `discord_notify.py` i zarządzane w `scraper.py`. Flagi wysłanych powiadomień są zapisywane w `output/discord_sent.json` – zapobiega to podwójnemu wysyłaniu.

### Typy powiadomień (kolejność w ciągu kolejki):

| Kiedy | Co |
|---|---|
| Dzień przed pierwszym meczem | Pre-match: prognoza |
| Godzinę po pierwszym meczu | Podsumowanie kapitanów (okno ratunkowe: także następnego dnia UTC, jeśli jeszcze nie wysłano) |
| Po ostatnim meczu kolejki | Post-match: wyniki |

Każda wiadomość Discord max **2000 znaków** (limit webhooków).

---

## AI: DeepSeek (główny) + Gemini (fallback)

- **DeepSeek** (`deepseek-chat`) – główny model, próbowany pierwszy
- **Gemini** (`gemini-2.5-flash`) – fallback, używany tylko gdy DeepSeek zawiedzie (błąd HTTP, timeout, brak klucza)
- Wspólna logika wywołań HTTP do obu API żyje w `ai_client.py` (funkcje `call_deepseek()`, `call_gemini()`) – używana przez `newsletter.py`
- Logika fallbacku (kolejność prób, retry, parsowanie wyniku) jest w `newsletter.py` (`call_ai()`)
- Klucze API: `DEEPSEEK_API_KEY` (główny), `GEMINI_API_KEY` (fallback)
- Używany w: `newsletter.py` (newsletter)

**Jeśli zmieniasz coś w wywołaniu API (URL, nagłówki, timeout)** – zmień w `ai_client.py`, nie twórz nowej kopii w `newsletter.py`.

---

## GitHub Secrets

| Secret | Do czego |
|---|---|
| `FANTASY_EMAIL` | Login do fantasy.ekstraklasa.org |
| `FANTASY_PASSWORD` | Hasło do fantasy.ekstraklasa.org |
| `DEEPSEEK_API_KEY` | DeepSeek API – główny model AI (newsletter + eksperci Discord) |
| `GEMINI_API_KEY` | Gemini API – fallback, używany tylko gdy DeepSeek zawiedzie |
| `DISCORD_WEBHOOK_URL` | Webhook Discord |
| `EXTRAKLASA_API_TOKEN` | Rozszerzone statystyki zawodników (xG, strzały) z API ekstraklasa.org |
| `WORKFLOW_PAT` | Personal Access Token – wymagany TYLKO przez `update_schedule.yml`. Ten workflow edytuje plik `.github/workflows/scrape.yml`, a domyślny `GITHUB_TOKEN` nie ma uprawnień do modyfikacji plików w `.github/workflows/` (twarde ograniczenie GitHuba). `scrape.yml` i `archive.yml` NIE potrzebują tego sekretu. |

---

## Cache zewnętrznych statystyk (24h)

`output/external_cache.json` cache'uje dwa źródła zewnętrzne na 24h, żeby nie odpytywać ich przy każdym uruchomieniu (workflow odpala się kilka razy w dzień meczowy):
- Tabela z **90minut.pl** (bramki strzelone/stracone)
- Extra statystyki z API ekstraklasa.org (xG, strzały, podania kluczowe)

Jeśli dane wydają się nieaktualne po meczu – to oczekiwane, cache odświeży się automatycznie po 24h. Plik jest commitowany do repo (przetrwa między uruchomieniami workflow).

## Trafność prognoz (accuracy.py)

`accuracy_history.json` śledzi trafność prognoz kolejka po kolejce.

Zawiera guard: jeśli plik prognoz (`fantasy_predictions_*.csv`) dotyczy innej kolejki niż ta którą sprawdzamy, porównanie jest pomijane z jasnym komunikatem w logach – zamiast cichego "0 dopasowań".

## Auto-tuning — WŁĄCZONY (tuner.py)

Scraper uruchamia `run_tuning()` (blok 8.8c) i zapisuje wyniki do `output/tuned_params.json`. Predictor wczytuje ten plik przy imporcie i używa wytunowanych wartości `decay`, `fdr_strength`, `home_away_bonus` oraz modyfikatorów formy (trend, stabilność, clean sheet, kartki). Domyślny `decay=0.85` obowiązuje tylko wtedy, gdy pliku nie ma albo tuner odrzucił wyniki.

**Guard MAE:** tuner zapisuje `accepted=false` i wartości domyślne, gdy najlepszy MAE nie poprawia baseline'u — wtedy predictor nie stosuje strojenia. Status i liczby (MAE przed/po) są widoczne w zakładce **Trafność**.

**Tryby tuningu:** jeśli `output/prediction_inputs.json` ma co najmniej `MIN_FULL_SAMPLES=30` obserwacji, tuner działa w trybie **pełnego pipeline'u** — wywołuje prawdziwy `predict_points` i stroi też parametry formy (trend, stabilność). Scraper zapisuje wejścia prognozy do tego pliku dla każdej kolejki (`snapshot.py`). Dopóki danych nie ma, tuner działa w trybie uproszczonym (3 parametry z CSV) i parametry formy pozostają domyślne — tryb jest widoczny w zakładce Trafność.

Tuning działa **po** prognozie w kolejności kroków scrapera — nowe parametry wchodzą w życie dopiero przy następnym uruchomieniu. Forma rywala i clean sheet nadal nie mają historycznych danych (brak FDR atk i wyników meczów w zapisie), więc ich parametry nie są strojone.

---

## Najlepsza Jedenastka (best11.py)

`best11.py` buduje "dream team" z prognoz predictora i sprawdza, jak by wypadał na prawdziwych punktach:

- `output/best11_next.json` — proponowany skład na **nadchodzącą** kolejkę (z aktualnych prognoz),
- `output/best11_history.json` — dla każdej **rozegranej** kolejki: skład wybrany po prognozach (przed meczami) + realne punkty tych graczy, porównanie z najlepszą drużyną ligi CMF,
- `output/best11_picks.json` — zapisane wybory (używane przy migracji starych plików).

Zasady wyboru są **deterministyczne** (te same dane = ten sam wynik): 1 bramkarz + 10 zawodników z pola, na każdej pozycji najwyższa prognoza, formacja daje najwyższą prognozowaną sumę, kapitan = gracz z najwyższą prognozą (jego realne punkty liczą się ×2, jak w grze fantasy).

W dashboardzie to pod-widok zakładki **Prognoza** (przełącznik "Tabela" / "Najlepsza 11"): boisko ze składem na następną kolejkę + tabela historyczna z różnicą względem najlepszej drużyny CMF. Błąd Best11 nie wywraca runu scrapera (tylko ⚠️ w logach).

---

## Inne nazwane stałe (sesja optymalizacyjna)

| Stała | Plik | Wartość | Co kontroluje |
|---|---|---|---|
| `FDR_NEUTRAL` | predictor.py | 3 | Środek skali FDR (1-5), neutralny fallback |
| `AI_TEMPERATURE` | ai_client.py | 0.7 | Temperatura modeli DeepSeek/Gemini |
| `AI_MAX_RETRIES` | discord_notify.py | 3 | Liczba prób wywołań AI dla ekspertów |
| `DISCORD_CONTENT_MAX_LEN` | discord_notify.py | 1900 | Limit znaków na część wiadomości (margines pod limitem Discorda 2000) |
| `ERROR_PREVIEW_LEN` | ai_client.py | 300 | Ile znaków błędu HTTP pokazać w logach |
| `DEEPSEEK_MODEL` | ai_client.py | "deepseek-chat" | Nazwa modelu DeepSeek |
| `GEMINI_MODEL` | ai_client.py | "gemini-2.5-flash" | Nazwa modelu Gemini |
| `DEEPSEEK_TIMEOUT` | ai_client.py | 30 | Timeout (s) dla wywołań DeepSeek |
| `GEMINI_TIMEOUT` | ai_client.py | 30 | Timeout (s) dla wywołań Gemini |
| `GEMINI_THINKING_BUDGET` | ai_client.py | 0 | Budżet thinking dla Gemini (0 = wyłączone) |
| `HIT_THRESHOLD` | accuracy.py | 3 | Próg błędu (pkt) poniżej którego prognoza uznawana za trafną |
| `DEFAULT_LOOKBACK` | predictor.py | 5 | Liczba ostatnich kolejek branych pod uwagę w prognozie |
| `MIN_ROUNDS_FOR_PREDICTION` | predictor.py | 2 | Minimalna liczba rozegranych kolejek wymagana do prognozy |
| `DEEPSEEK_MAX_OUTPUT_TOKENS` | discord_notify.py | 1500 | Maksymalna liczba tokenów w odpowiedzi DeepSeek (eksperci) |
| `GEMINI_MAX_OUTPUT_TOKENS` | discord_notify.py | 1500 | Maksymalna liczba tokenów w odpowiedzi Gemini (eksperci) |
| `MAX_NEWSLETTER_CHARS` | newsletter.py | 1500 | Limit znaków newslettera po generacji |
| `GEMINI_MAX_OUTPUT_TOKENS` | newsletter.py | 2200 | Maksymalna liczba tokenów w odpowiedzi Gemini (newsletter) |

---

## Tabela CMF League

- Tabela kombinowana: **jesień + wiosna** (suma punktów z obu rund)
- To jest "tabela sumaryczna" – używana do sortowania drużyn w widoku kapitanów i przy zawodnikach
- Dane z rundy jesiennej są w `autumn_points.json`
- Scraper oblicza tabelę sumaryczną podczas działania – dane są dostępne w pamięci

---

## Średnia ocen zawodników

- Średnia za **ostatnie 5 kolejek**
- Uwzględnia **tylko rozegrane** kolejki z ostatnich 5 — nierozegrane (brak wpisu) są pomijane, nie liczone jako 0
- Ta sama logika musi być używana wszędzie: zakładka Zawodnicy, zakładka Prognoza, Discord

---

## Zakładki dashboardu

1. **⚽ Zawodnicy** — statystyki zawodników, klikalne (modal z właścicielami posortowanymi wg tabeli sumarycznej)
2. **📋 Liga CMF** — tabela sumaryczna jesień+wiosna + widok Duety
3. **📅 Terminarz** — wszystkie kolejki sezonu
4. **🔄 Transfery** — historia transferów
5. **🔮 Prognoza** — predykcje na następną kolejkę (predictor.py); przełącznik u góry: widok "Tabela" lub "Najlepsza 11" (idealny skład z prognoz + historia, patrz best11.py)
6. **📊 Trafność** — accuracy tracker (śledzenie trafności prognoz)
7. **📈 Sezon** — league tracker sezonu
8. **⚖️ Porównanie** — porównanie drużyn/zawodników
9. **📁 Archiwum** — linki do zarchiwizowanych sezonów (`docs/archive/`); wyszarzona jeśli nie ma jeszcze żadnego zarchiwizowanego sezonu

> Uwaga: "Liga Hokejowa" nie istnieje jako osobna zakładka — jest to wewnętrzna logika przetwarzania danych (combined standings jesień+wiosna).
>
> Uwaga: "FDR" nie istnieje jako osobna zakładka — jest to funkcjonalność osadzona w zakładce **Terminarz** (kolory trudności meczów, Fixture Planner) oraz wykorzystywana w zakładkach **Prognoza** i **Porównanie**.

---

## Uruchamianie lokalne

```bash
python scraper.py
```

Dashboard generuje się do `output/dashboard.html` i `docs/index.html`.

### Snapshot danych dashboardu

Przed wygenerowaniem HTML scraper zapisuje wszystkie dane wejściowe dashboardu do `output/dashboard_snapshot.json` (przez `snapshot.py`; zapis atomowy — najpierw plik `.tmp`, potem `os.replace`; błąd zapisu tylko loguje ostrzeżenie). Skrypt `python build_dashboard.py` wczytuje snapshot i generuje HTML bez scrapowania, sieci i logowania (domyślnie `/tmp/dashboard_from_snapshot.html`; nadpisuje `filename` ze snapshotu, więc nie rusza `docs/index.html`). Round-trip test: `python3 test_snapshot_roundtrip.py`.

---

## Archiwizacja sezonu

Archiwizacja została przeniesiona do osobnego pliku `archive.py` i workflow `archive.yml`.

### Uruchamianie lokalne

```bash
python archive.py 2025-26
python archive.py "2025-26 Wiosna"
```

Lub przez zmienną środowiskową:

```bash
SEASON_NAME=2025-26 python archive.py
```

### Uruchamianie przez GitHub Actions

1. Przejdź do zakładki **Actions**
2. Wybierz workflow **Archive Season**
3. Kliknij **Run workflow**
4. Wpisz nazwę sezonu (np. `2025-26` lub `2025-26 Wiosna`)
5. Kliknij **Run workflow**

Archiwizacja:
- Generuje plik HTML `docs/archive/sezon-{SEASON}.html`
- Kopiuje dane do `docs/archive/`:
  - `autumn_points_{SEASON}.json`
  - `league_history_{SEASON}.json`
  - `duets_{SEASON}.json`
  - `players_{SEASON}.json`
- Aktualizuje index archiwum `docs/archive/index.html`
