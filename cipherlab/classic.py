"""Historical demonstrations with user-supplied settings. Never use for secrets."""

from string import ascii_uppercase as ABC

from . import InputError

DEFAULTS = {
    "caesar": "3",
    "vigenere": "LEMON",
    "playfair": "MONARCHY",
    "rail": "3",
    "enigma": "AAA",
}


def letters(s: str) -> str:
    return "".join(c.upper() for c in s if c.isascii() and c.isalpha())


def number(key, low, high):
    if not key.isascii() or not key.isdigit() or not low <= int(key) <= high:
        raise InputError(f"Choose a number between {low} and {high}.")
    return int(key)


def shift(text, key, decrypt, caesar):
    if caesar:
        shifts = [number(key, 0, 25)]
    else:
        if not key or not key.isascii() or not key.isalpha():
            raise InputError("Use a keyword with letters A–Z only.")
        shifts = [ABC.index(c) for c in key.upper()]
    steps, out = [], []
    for c in text:
        if not (c.isascii() and c.isalpha()):
            out.append(c)
            continue
        k = shifts[len(steps) % len(shifts)]
        delta = -k if decrypt else k
        result = ABC[(ABC.index(c.upper()) + delta) % 26]
        steps.append({"src": c.upper(), "dst": result, "delta": delta, "keyword": ABC[k]})
        out.append(result.lower() if c.islower() else result)
    return {"text": "".join(out), "steps": steps}


def playfair(text, key, decrypt):
    if not letters(key):
        raise InputError("Enter a key containing at least one A–Z letter.")
    square = "".join(dict.fromkeys((letters(key) + ABC).replace("J", "I")))
    msg = letters(text).replace("J", "I")
    if decrypt and len(msg) % 2:
        raise InputError("Playfair ciphertext needs an even number of letters.")
    d = -1 if decrypt else 1
    i, steps = 0, []
    while i < len(msg):
        a, b = msg[i], msg[i + 1 : i + 2]
        i += 1
        if not decrypt and (not b or a == b):
            b = "X" if a != "X" else "Q"
        else:
            i += 1
        y, x = divmod(square.index(a), 5)
        v, u = divmod(square.index(b), 5)
        if y == v:
            x, u = (x + d) % 5, (u + d) % 5
            rule = "Same row"
        elif x == u:
            y, v = (y + d) % 5, (v + d) % 5
            rule = "Same column"
        else:
            x, u = u, x
            rule = "Rectangle"
        dst = square[5 * y + x] + square[5 * v + u]
        steps.append({"src": a + b, "dst": dst, "rule": rule})
    return {"text": "".join(s["dst"] for s in steps), "steps": steps, "square": square}


def rail_fence(text, key, decrypt):
    rails = number(key, 2, 8)
    pattern = list(range(rails)) + list(range(rails - 2, 0, -1))
    path = [pattern[i % len(pattern)] for i in range(len(text))]
    order = sorted(range(len(text)), key=path.__getitem__)
    output, steps = [""] * len(text), []
    for row_order, zigzag in enumerate(order):
        src, dst = (row_order, zigzag) if decrypt else (zigzag, row_order)
        output[dst] = text[src]
        steps.append(
            {
                "src": text[src],
                "dst": text[src],
                "row": path[zigzag],
                "col": zigzag,
                "fromIndex": src,
                "toIndex": dst,
            }
        )
    return {"text": "".join(output), "steps": sorted(steps, key=lambda s: s["fromIndex"])}


# Enigma I, left to right. Ring settings AAA, reflector B, no plugboard.
ROTORS = ("EKMFLGDQVZNTOWYHXUSPAIBRCJ", "AJDKSIRUXBLHWTMCQGZNPYFVOE", "BDFHJLCPRTXVZNYEIWGAKMUSQO")
REFLECTOR = "YRUHQSLDPXNGOKMIEBFZCWVJAT"


def enigma(text, key):
    if len(letters(key)) != 3 or len(key) != 3:
        raise InputError("Enter three starting rotor letters, for example AAA.")
    pos = [ABC.index(c) for c in key.upper()]
    out, steps = [], []
    for c in text:
        if not (c.isascii() and c.isalpha()):
            out.append(c)
            continue
        # The middle rotor also steps on its own turnover (double stepping).
        middle, right = ABC[pos[1]] == "E", ABC[pos[2]] == "V"
        pos = [(pos[0] + middle) % 26, (pos[1] + (middle or right)) % 26, (pos[2] + 1) % 26]
        n = ABC.index(c.upper())
        signal = c.upper()
        for i in (2, 1, 0):
            n = (ABC.index(ROTORS[i][(n + pos[i]) % 26]) - pos[i]) % 26
            signal += ABC[n]
        n = ABC.index(REFLECTOR[n])
        signal += ABC[n]
        for i in (0, 1, 2):
            n = (ROTORS[i].index(ABC[(n + pos[i]) % 26]) - pos[i]) % 26
            signal += ABC[n]
        steps.append(
            {
                "src": c.upper(),
                "dst": ABC[n],
                "positions": "".join(ABC[j] for j in pos),
                "signal": signal,
            }
        )
        out.append(ABC[n].lower() if c.islower() else ABC[n])
    return {"text": "".join(out), "steps": steps}


def transform(algorithm: str, text: str, key: str | None = None, decrypt: bool = False):
    if algorithm not in DEFAULTS:
        raise InputError("Unknown algorithm.")
    key = DEFAULTS[algorithm] if key is None else key
    if len(key) > 64:
        raise InputError("Use a key of up to 64 characters.")
    if algorithm in ("caesar", "vigenere"):
        return shift(text, key, decrypt, algorithm == "caesar")
    if algorithm == "playfair":
        return playfair(text, key, decrypt)
    if algorithm == "rail":
        return rail_fence(text, key, decrypt)
    return enigma(text, key)
