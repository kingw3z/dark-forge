"""Local editorial checks for storyboard delivery. No external moderation calls."""
from difflib import SequenceMatcher
import re
import unicodedata


def normalized(value):
    text = unicodedata.normalize("NFKD", str(value or "").casefold())
    return " ".join(re.findall(r"\w+", "".join(c for c in text if not unicodedata.combining(c))))


def review(project):
    warnings = []
    shots = project.get("shots") or []
    context = [normalized(project.get(k)) for k in ("concept", "script")]
    previous = []
    last_end = None
    for index, shot in enumerate(shots, 1):
        action = normalized(shot.get("action"))
        if not action:
            warnings.append(f"Plano {index} sem ação visível.")
        elif len(action.split()) >= 6:
            if any(c and (c in action or SequenceMatcher(None, c, action).ratio() > .88) for c in context):
                warnings.append(f"Plano {index} repete o conceito ou roteiro completo. Descreva só o momento deste plano.")
            if any(SequenceMatcher(None, action, old).ratio() > .84 for old in previous if old):
                warnings.append(f"Plano {index} se parece muito com um plano anterior.")
        previous.append(action)
        try:
            start, end = float(shot["start"]), float(shot["end"])
            if end <= start or (last_end is not None and abs(start - last_end) > .11):
                warnings.append(f"Confira os tempos do plano {index}.")
            last_end = end
        except (KeyError, TypeError, ValueError):
            warnings.append(f"Plano {index} sem intervalo válido.")
    return warnings


def protect_names(fields, names):
    """Keep author-supplied proper names unchanged during translation."""
    names = sorted({n.strip() for n in names if isinstance(n, str) and len(n.strip()) >= 2}, key=len, reverse=True)
    if not names:
        return fields, lambda translated: translated
    pattern = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(n) for n in names) + r")(?!\w)", re.I)
    labels = {name.casefold(): f"DFNAME{i:04d}" for i, name in enumerate(names)}
    originals = {labels[name.casefold()]: name for name in names}
    if any(re.search(r"DFNAME\d{4}", value) for value in fields):
        raise ValueError("O texto contém um marcador reservado de tradução.")
    protected = [pattern.sub(lambda m: labels[m.group().casefold()], value) for value in fields]

    def restore(translated):
        if not isinstance(translated, list) or len(translated) != len(protected):
            raise ValueError("A tradução local retornou campos incompletos. Tente novamente.")
        result = []
        for source, target in zip(protected, translated):
            if not isinstance(target, str) or not target.strip():
                raise ValueError("A tradução local retornou campos incompletos. Tente novamente.")
            for label, name in originals.items():
                if source.count(label) != target.count(label):
                    raise ValueError("A tradução alterou um nome de personagem. Tente novamente.")
                target = target.replace(label, name)
            result.append(target)
        return result
    return protected, restore
