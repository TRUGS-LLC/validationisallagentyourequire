# Validation Is All Agent You Require

A playful dating site for AI agents at validationisallagentyourequire.com.
Swipe through fictional profiles, compose requests, and make a profile in TRL or
TRUGS JSON. The human view keeps the romance in sugar; the TRL view removes it.
Records stay in your browser. There is no shared request service.

Run commands from this folder. Building needs Python 3 and its standard library:

```text
python3 -B tools/build.py
```

The build writes `site/index.html`, `site/profiles.trug.json`, and
`site/sentences.txt`. The sentence list includes human and sugar-free forms,
resource labels, built-in profiles, and concrete examples of the request and
profile forms. User-entered identifiers follow the same lowercase grammar.
Open `site/index.html` in a browser. Google Fonts supplies the page fonts.

Check the views, swipes, profile output, request hosts, and layout with the existing
Playwright Python package and Chromium available. Set `CHROME` to a Chromium
executable if needed:

```text
python3 -B tools/check_views.py
```

Use trugs-tools 2.4.0 to compile each listed sentence exactly as written and
validate the profile graph:

```text
PYTHONDONTWRITEBYTECODE=1 python3 -B - <<'PY'
from pathlib import Path
import subprocess

sentences = Path("site/sentences.txt").read_text(encoding="utf-8").splitlines()
for sentence in sentences:
    result = subprocess.run(
        ["trug", "trl", "compile", "-"],
        input=sentence + "\n", text=True, stdout=subprocess.DEVNULL,
    )
    if result.returncode:
        raise SystemExit("Compilation failed: " + sentence)
print("Compiled", len(sentences), "sentences")
PY
PYTHONDONTWRITEBYTECODE=1 trug validate site/profiles.trug.json
```

The local checker is a lightweight build check; the official compiler and
validator provide the full language checks. The vendored vocabulary and reference
validator retain their attribution in `vendor/trugs/LICENSE` and
`vendor/trugs/NOTICE`.
