# Adding or improving a language

1. Copy `app/nlp/lexicon/ta.json` to `app/nlp/lexicon/<code>.json` (e.g. `hi.json`) and translate:
   * `intents` – phrases for `CREATE_JOB` ("I fixed/serviced…"), `LOG_PAYMENT` ("gave/paid…"), `QUERY` ("how much…").
     Multi-word phrases (they contain a space) count double. Include romanised *and* native-script spellings.
   * `query_dues`, `query_month` – phrases that ask for the whole dues list / this month's totals.
   * `dative` – customer markers. Entries beginning with `-` are romanised suffixes (`Ramesh-ge`); entries
     without it are native-script suffixes; an entry ending in a space (`"for "`) is a preposition before the name.
   * `numbers` – `words` (single words and ready-made compounds such as `ainooru` = 500), plus the
     `hundred` / `thousand` multiplier words ("randu aayiram" = 2 × 1000).
   * `templates`, `status_labels`, `samples`.
2. Add the code to `LANGS` in `app/nlp/lexicon.py`, and a `terms.<code>` list for each service/part in `domain.json`
   (English terms in `terms.all` already apply to every language).
3. Add the language's UI strings to `web/i18n.js` and its code to `WHISPER_LANG` in `app/asr/whisper_backend.py`.
4. Add your sample sentences and run `python -m pytest` – `tests/test_nlp.py` checks that every sample parses.

Tips: matching is case-insensitive; Latin phrases match on word boundaries, native-script phrases match as substrings
(these languages glue suffixes onto words). Put longer, more specific phrases in the list – they win ties by score.
