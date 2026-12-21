# Model lokalny do oceny ofert (Windows, Radeon RX 7900 XT 20 GB)

Cel: ten sam test co Haiku (`python -m app judge`), ale na darmowym modelu na komputerze właściciela.
Instrukcję wykonuje Claude Code na komputerze (Remote Control); właściciel tylko zatwierdza instalacje
i sam wkleja `DATABASE_URL` do pliku `engine/.env` (Claude nie widzi i nie zapisuje klucza).

1. **Ollama**: zainstaluj z https://ollama.com/download (Windows). Radeon RX 7900 XT (gfx1100) jest na liście
   obsługiwanych kart (ROCm/HIP w sterowniku AMD Adrenalin; bez tego Ollama użyje Vulkan – też działa).
   Sprawdź: `ollama run <model> "test"` i `ollama ps` → kolumna PROCESSOR ma pokazać `100% GPU`.
2. **Model** (mieści się w 20 GB VRAM; sprawdzone: gemma4 26B q4, qwen3.8 27B q4): kandydaci z biblioteki Ollama, wybierz aktualną nazwę przez stronę
   https://ollama.com/library – Gemma 4 26B (MoE, szybki), Qwen 27B/32B w kwantyzacji Q4. Zacznij od Gemmy.
3. **Silnik**: Python 3.12, `git clone https://github.com/SebastianWojcik22/abroad-jobs`, potem
   `cd abroad-jobs/engine && pip install -e .`
4. **Klucz**: właściciel tworzy `engine/.env` z linią `DATABASE_URL=...` (Supabase → Project Settings →
   Database → Connection string, ta sama wartość co sekret w GitHub Actions). Plik `.env` jest w `.gitignore`.
5. **Próba**: `python -m app judge --model <nazwa> --limit 5`, potem całość:
   `python -m app judge --model <nazwa>` – cały zestaw testowy 400 ofert (przerwany przebieg rusza od miejsca przerwania).
6. **Porównanie**: Actions → Zadania dzienne → krok `judge-compare`, pole „model” = nazwa modelu lokalnego.

Wieczorny przebieg (później, po teście): Harmonogram zadań Windows, codziennie o wybranej godzinie,
`python -m app judge ...` w folderze `engine`.

## Bez klucza do bazy (zalecane)

1. GitHub → Actions → „Test modeli AI” → Run workflow, krok `export` → pobierz artefakt `test_set` (zip z
   `test_set.jsonl`, 400 ofert; artefakt znika po 1 dniu) i rozpakuj do `engine`.
2. `python -m app judge --model <nazwa> --input test_set.jsonl` → plik `verdicts_<model>.jsonl`
   (przerwany przebieg rusza od miejsca przerwania). Plik z werdyktami wgraj do wątku – porównanie robi Claude.

## Test tłumaczeń (opis oferty po polsku)

1. Actions → „Test modeli AI” → krok `tr-export` → pobierz artefakt `tr_set` i rozpakuj `tr_set.jsonl` do `engine`.
2. `python -m app tr-run --input tr_set.jsonl --model qwen3.8:27b-q4_K_M` (ten sam prompt co Haiku, bez bazy).
3. `python -m app tr-compare --output tr_qwen3.8_27b-q4_K_M.jsonl` → plik `tr_porownanie.md` do przejrzenia.

## Szybciej: bez myślenia modelu

Do `judge` i `tr-run` można dodać `--no-think`: ten sam prompt i schemat, ale model nie pisze ukrytego rozumowania
(Qwen: zwykle 2–3× szybciej). Wynik idzie do osobnego pliku z dopiskiem `_nothink`, żeby porównać trafność.
