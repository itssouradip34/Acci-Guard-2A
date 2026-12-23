"""Read plates in ./plates, check Indian formats, send doubtful reads to an officer."""
import re
from pathlib import Path

STATES = set("AN AP AR AS BR CG CH DD DL DN GA GJ HP HR JH JK KA KL LA LD MH ML MN MP MZ NL OD OR PB PY RJ SK TG TN TR TS UA UK UP WB".split())
TO_DIGIT = {"O": "0", "Q": "0", "D": "0", "I": "1", "Z": "2", "S": "5", "B": "8", "G": "6"}
TO_LETTER = {"0": "O", "1": "I", "2": "Z", "5": "S", "8": "B", "6": "G"}


def check(text):
    """Return (plate, ok). O/0 style mix-ups are fixed by position."""
    t = re.sub(r"[\s-]", "", text.upper())
    if re.fullmatch(r"\d{2}BH\d{4}[A-HJ-NP-Z]{1,2}", t):
        return t, True
    found = []
    for district in (1, 2):
        series = len(t) - 6 - district
        if not 0 <= series <= 3:
            continue
        pattern = "LL" + "D" * district + "L" * series + "DDDD"
        fixed = "".join((TO_DIGIT if k == "D" else TO_LETTER).get(c, c) for c, k in zip(t, pattern))
        valid = all(c in ("0123456789" if k == "D" else "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
                    for c, k in zip(fixed, pattern))
        if valid and fixed[:2] in STATES:
            found.append((sum(a != b for a, b in zip(t, fixed)), fixed))
    found.sort()
    if found and (len(found) == 1 or found[0][0] < found[1][0]):
        return found[0][1], True
    return t, False


def main():
    import cv2
    import numpy as np
    from fast_alpr import ALPR

    alpr = ALPR()
    for path in sorted(Path("plates").iterdir()):
        if not path.is_file():
            continue
        image = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
        results = alpr.predict(image) if image is not None else []
        if not results:
            print(f"{path.name:28} -            OFFICER REVIEW")
        for r in results:
            if r.ocr is None:
                print(f"{path.name:28} -            OFFICER REVIEW")
                continue
            plate, ok = check(r.ocr.text)
            conf = r.ocr.confidence
            conf = min(conf) if isinstance(conf, list) else conf
            status = "OK" if ok and conf >= 0.8 else "OFFICER REVIEW"
            print(f"{path.name:28} {plate or '-':12} {status}  ({conf:.2f})")


if __name__ == "__main__":
    main()
