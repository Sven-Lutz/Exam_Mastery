"""Speakable German text from already verified unit text (no model calls, no guessing).

`speak_latex` turns a small, explicitly supported LaTeX subset into German speech. Anything outside that subset raises
`Unspeakable`; `speakable` then substitutes the honest fallback "(Formel im Lehrbuch, Abschnitt …)" (or the author's
verified `alt` description from the unit's mathematics registry) instead of reading broken TeX aloud.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

GREEK = {
    "alpha": "Alpha", "beta": "Beta", "gamma": "Gamma", "delta": "Delta", "epsilon": "Epsilon",
    "varepsilon": "Epsilon", "zeta": "Zeta", "eta": "Eta", "theta": "Theta", "vartheta": "Theta", "iota": "Iota",
    "kappa": "Kappa", "lambda": "Lambda", "mu": "My", "nu": "Ny", "xi": "Xi", "pi": "Pi", "varpi": "Pi",
    "rho": "Rho", "varrho": "Rho", "sigma": "Sigma", "varsigma": "Sigma", "tau": "Tau", "upsilon": "Ypsilon",
    "ell": "l", "phi": "Phi", "varphi": "Phi", "chi": "Chi", "psi": "Psi", "omega": "Omega",
    "Gamma": "groß Gamma", "Delta": "groß Delta", "Theta": "groß Theta", "Lambda": "groß Lambda", "Xi": "groß Xi",
    "Pi": "groß Pi", "Sigma": "groß Sigma", "Upsilon": "groß Ypsilon", "Phi": "groß Phi", "Psi": "groß Psi",
    "Omega": "groß Omega",
}
SYMBOLS = {   # commands that are single spoken words or relations
    "cdot": "mal", "times": "mal", "pm": "plus minus", "mp": "minus plus", "div": "geteilt durch",
    "le": "kleiner oder gleich", "leq": "kleiner oder gleich", "leqslant": "kleiner oder gleich",
    "ge": "größer oder gleich", "geq": "größer oder gleich", "geqslant": "größer oder gleich",
    "neq": "ungleich", "ne": "ungleich", "approx": "ungefähr gleich", "equiv": "äquivalent zu",
    "ll": "viel kleiner als", "gg": "viel größer als", "propto": "proportional zu",
    "in": "Element von", "notin": "nicht Element von", "subset": "Teilmenge von", "subseteq": "Teilmenge von",
    "to": "nach", "rightarrow": "nach", "mapsto": "wird abgebildet auf", "Rightarrow": "daraus folgt",
    "implies": "daraus folgt", "iff": "genau dann, wenn", "Leftrightarrow": "genau dann, wenn",
    "infty": "unendlich", "mid": "gegeben", "ldots": "und so weiter", "dots": "und so weiter",
    "cdots": "und so weiter", "forall": "für alle", "exists": "es gibt", "partial": "partiell",
    "nabla": "Nabla", "top": "transponiert", "intercal": "transponiert", "%": "Prozent", "$": "Dollar",
    "euro": "Euro", "EUR": "Euro", "cup": "vereinigt mit", "cap": "geschnitten mit", "emptyset": "leere Menge",
    "neg": "nicht", "land": "und", "lor": "oder", "circ": "verkettet mit", "prime": "Strich",
}
FUNCTIONS = {
    "log": "Logarithmus", "ln": "natürlicher Logarithmus", "exp": "Exponentialfunktion", "sin": "Sinus",
    "cos": "Kosinus", "tan": "Tangens", "max": "Maximum", "min": "Minimum", "Pr": "Wahrscheinlichkeit",
    "det": "Determinante", "sup": "Supremum", "inf": "Infimum", "arg": "arg", "lim": "Limes",
}
ACCENTS = {"hat": "Dach", "bar": "quer", "tilde": "Schlange", "dot": "Punkt", "overline": "quer"}
TEXTLIKE = {"text", "mathrm", "textrm", "operatorname", "mathbf", "boldsymbol", "mathit", "textbf", "textit",
            "mathsf", "mathbb", "mathcal", "bm"}
SPACES = {",": " ", ";": " ", ":": " ", "!": "", " ": " ", "quad": ", ", "qquad": ", "}
IGNORED = {"left", "right", "big", "Big", "bigg", "Bigg", "displaystyle", "limits", "nolimits"}
CHARS = {"+": "plus", "-": "minus", "=": "gleich", "<": "kleiner als", ">": "größer als", "/": "geteilt durch",
         ",": ",", ";": ";", "!": "Fakultät", "'": "Strich", ":": ":", "|": "senkrechter Strich", "*": "Stern", ".": "",
         "(": "Klammer auf", ")": "Klammer zu", "[": "eckige Klammer auf", "]": "eckige Klammer zu"}
RELATIONS = {"=", "<", ">", "le", "leq", "leqslant", "ge", "geq", "geqslant", "neq", "ne", "approx", "equiv",
             "ll", "gg", "propto", "in", "notin", "to", "rightarrow", "Rightarrow", "implies", "iff"}
TOKEN = re.compile(r"\\([A-Za-z]+)|\\(.)|(\d+(?:\.\d+)?)|([A-Za-z])|(\s+)|(.)", re.S)


class Unspeakable(ValueError):
    """The construct is outside the reliably speakable subset."""


@dataclass
class _Tok:
    kind: str     # cmd | num | letter | char
    value: str


def _tokens(tex):
    out = []
    for cmd, esc, num, letter, space, char in TOKEN.findall(tex):
        if cmd:
            out.append(_Tok("cmd", cmd))
        elif esc:
            out.append(_Tok("cmd", esc))
        elif num:
            out.append(_Tok("num", num))
        elif letter:
            out.append(_Tok("letter", letter))
        elif space:
            continue
        else:
            out.append(_Tok("char", char))
    return out


@dataclass
class _Node:
    text: str
    simple: bool = True          # a single atom (number, letter, symbol), safe to read without grouping words
    relation: bool = False
    fn: bool = False             # function name that may take "von (…)"
    big: str = ""                # "sum" | "prod" | "lim" for operators with limits
    sub: "_Node | None" = None
    sup: "_Node | None" = None
    raw: list = field(default_factory=list)


class _Parser:
    def __init__(self, tex):
        self.toks = _tokens(tex)
        self.i = 0

    def peek(self, offset=0):
        j = self.i + offset
        return self.toks[j] if j < len(self.toks) else None

    def take(self):
        tok = self.peek()
        if tok is None:
            raise Unspeakable("unexpected end")
        self.i += 1
        return tok

    def group_raw(self):
        """Raw text of a {…} group (for \\text)."""
        tok = self.take()
        if tok.kind != "char" or tok.value != "{":
            if tok.kind in ("letter", "num"):
                return tok.value
            raise Unspeakable("group expected")
        depth, parts = 1, []
        while True:
            tok = self.take()
            if tok.kind == "char" and tok.value == "{":
                depth += 1
            elif tok.kind == "char" and tok.value == "}":
                depth -= 1
                if depth == 0:
                    return " ".join(parts) if any(len(p) > 1 for p in parts) else "".join(parts)
            if tok.kind == "cmd":
                if tok.value in SPACES:
                    parts.append(" ")
                    continue
                if tok.value in ("%", "$", "&", "#", "_"):
                    parts.append({"%": " Prozent", "$": " Dollar", "&": " und ", "#": "#", "_": " "}[tok.value])
                    continue
                if tok.value == "euro":
                    parts.append(" Euro")
                    continue
                raise Unspeakable("command inside text")
            parts.append(tok.value)

    def group(self):
        """{seq} or a single atom as argument."""
        tok = self.peek()
        if tok is None:
            raise Unspeakable("argument expected")
        if tok.kind == "char" and tok.value == "{":
            self.take()
            nodes = self.seq(stop="}")
            self.take()
            return _join(nodes)
        return self.atom()

    def seq(self, stop=None):
        nodes = []
        while True:
            tok = self.peek()
            if tok is None:
                if stop:
                    raise Unspeakable("unbalanced group")
                return nodes
            if stop and tok.kind == "char" and tok.value == stop:
                return nodes
            if tok.kind == "cmd" and tok.value == "right" and stop == ")":
                return nodes
            node = self.item()
            if node is not None:
                nodes.append(node)

    def item(self):
        node = self.atom()
        if node is None:
            return None
        while True:
            tok = self.peek()
            if tok and tok.kind == "char" and tok.value in "^_":
                self.take()
                arg = self.group()
                if tok.value == "^":
                    if node.sup is not None:
                        raise Unspeakable("double superscript")
                    node.sup = arg
                else:
                    if node.sub is not None:
                        raise Unspeakable("double subscript")
                    node.sub = arg
            elif tok and tok.kind == "char" and tok.value == "'":
                self.take()
                node.text += " Strich"
            else:
                return node

    def atom(self):
        tok = self.take()
        if tok.kind == "num":
            return _Node(tok.value.replace(".", ","))
        if tok.kind == "letter":
            return _Node(tok.value)
        if tok.kind == "char":
            if tok.value == "{":
                nodes = self.seq(stop="}")
                self.take()
                return _join(nodes)
            if tok.value in "}&#~\"?@`":
                raise Unspeakable("unsupported character " + tok.value)
            if tok.value in CHARS:
                return _Node(CHARS[tok.value], relation=tok.value in RELATIONS) if CHARS[tok.value] else None
            raise Unspeakable("unsupported character " + tok.value)
        name = tok.value
        if name in IGNORED:
            return None
        if name in SPACES:
            return _Node(SPACES[name]) if SPACES[name].strip(" ") else None
        if name in ("{", "}"):
            return _Node("Mengenklammer " + ("auf" if name == "{" else "zu"))
        if name in GREEK:
            return _Node(GREEK[name])
        if name in SYMBOLS:
            return _Node(SYMBOLS[name], relation=name in RELATIONS)
        if name in FUNCTIONS:
            node = _Node(FUNCTIONS[name], fn=True)
            if name == "lim":
                node.big = "lim"
            return node
        if name in ("sum", "prod"):
            return _Node("", big=name)
        if name == "frac" or name in ("dfrac", "tfrac"):
            return _frac(self.group(), self.group())
        if name == "sqrt":
            index = None
            tok2 = self.peek()
            if tok2 and tok2.kind == "char" and tok2.value == "[":
                self.take()
                index = _join(self.seq(stop="]"))
                self.take()
            arg = self.group()
            body = arg.text if arg.simple else "Klammer auf " + arg.text + " Klammer zu"
            if index is None:
                return _Node("Wurzel aus " + body, simple=False)
            return _Node(index.text + "-te Wurzel aus " + body, simple=False)
        if name in ACCENTS:
            arg = self.group()
            if not arg.simple:
                raise Unspeakable("accent over a compound expression")
            return _Node(arg.text + " " + ACCENTS[name])
        if name == "vec":
            arg = self.group()
            return _Node("Vektor " + arg.text, simple=arg.simple)
        if name in TEXTLIKE:
            raw = self.group_raw().strip()
            if not raw:
                return None
            if name == "mathsf" and raw == "T":
                return _Node("transponiert", raw=["T"])
            if raw in ("€", "EUR"):
                return _Node("Euro")
            if name == "operatorname":
                return _Node(raw.replace("_", " "), fn=True)
            return _Node(raw, raw=[raw])
        if name == "binom":
            top, bottom = self.group(), self.group()
            return _Node(top.text + " über " + bottom.text, simple=False)
        raise Unspeakable("unsupported command \\" + name)


def _join(nodes):
    if not nodes:
        return _Node("", simple=True)
    rendered = _render(nodes)
    return _Node(rendered, simple=len(nodes) == 1 and nodes[0].simple and nodes[0].sub is None
                 and nodes[0].sup is None and not nodes[0].big)


def _frac(num, den):
    if num.text.startswith("partiell") and den.text.startswith("partiell"):
        top, bottom = num.text[len("partiell"):].strip(), den.text[len("partiell"):].strip()
        if top and bottom:
            return _Node("die partielle Ableitung von " + top + " nach " + bottom, simple=False)
    if num.simple and den.simple:
        return _Node(num.text + " durch " + den.text, simple=False)
    return _Node("Bruch mit Zähler " + num.text + " und Nenner " + den.text + ", Ende des Bruchs", simple=False)


def _superscript(node):
    sup = node.sup
    if sup is None:
        return ""
    if sup.raw == ["T"] or sup.text in ("transponiert", "T"):
        return " transponiert"
    if sup.text == "2":
        return " Quadrat"
    if sup.text == "Stern":
        return " Stern"
    if sup.text == "Strich":
        return " Strich"
    if sup.simple:
        return " hoch " + sup.text
    return " hoch Klammer auf " + sup.text + " Klammer zu"


def _limits(node):
    """'für i von 1 bis n' style phrase of a sum/product/limit."""
    lower, upper = node.sub, node.sup
    if node.big == "lim":
        if lower is None or upper is not None:
            raise Unspeakable("limit without subscript")
        return " für " + lower.text.replace(" nach ", " gegen ")
    phrase = ""
    if lower is not None:
        m = re.fullmatch(r"(.+?) gleich (.+)", lower.text)
        if m:
            phrase += " für " + m[1] + " von " + m[2]
        else:
            phrase += " über " + lower.text
    if upper is not None:
        if lower is None:
            raise Unspeakable("sum with upper limit only")
        phrase += " bis " + upper.text
    return phrase


def _render(nodes):
    words = []
    i = 0
    while i < len(nodes):
        node = nodes[i]
        if node.big in ("sum", "prod"):
            body_nodes = []
            j = i + 1
            while j < len(nodes) and not nodes[j].relation and nodes[j].text not in ("plus", "minus"):
                body_nodes.append(nodes[j])
                j += 1
            if not body_nodes:
                raise Unspeakable("sum without body")
            name = "die Summe" if node.big == "sum" else "das Produkt"
            words.append(name + _limits(node) + " von " + _render(body_nodes)
                         + (", Ende der Summe," if node.big == "sum" and j < len(nodes) else
                            ", Ende des Produkts," if j < len(nodes) else ""))
            i = j
            continue
        if node.big == "lim":
            words.append("der Limes" + _limits(node) + " von")
            i += 1
            continue
        text = node.text
        if node.sub is not None:
            text += (" " + node.sub.text) if node.sub.simple or len(node.sub.text.split()) <= 3 and not any(
                w in node.sub.text for w in ("plus", "minus", "gleich", "durch", "mal")) else " Index " + node.sub.text
        text += _superscript(node)
        if node.fn and i + 1 < len(nodes) and nodes[i + 1].text == "Klammer auf":
            depth, j = 0, i + 1
            while j < len(nodes):
                if nodes[j].text == "Klammer auf" and nodes[j].sub is None and nodes[j].sup is None:
                    depth += 1
                elif nodes[j].text == "Klammer zu" and nodes[j].sub is None and nodes[j].sup is None:
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            if j < len(nodes):
                words.append(text + " von " + _render(nodes[i + 2:j]))
                i = j + 1
                continue
        elif node.fn and i + 1 < len(nodes) and not nodes[i + 1].relation:
            text += " von"
        words.append(text)
        i += 1
    out = " ".join(w for w in words if w)
    out = re.sub(r"\s+", " ", out).replace(" ,", ",")
    return re.sub(r",(\s*,)+", ",", out).strip()


def speak_latex(tex):
    """German speech for a supported LaTeX expression; raises `Unspeakable` otherwise. Never returns TeX residue."""
    if not isinstance(tex, str) or not tex.strip():
        raise Unspeakable("empty")
    if len(tex) > 600:
        raise Unspeakable("too long to follow by ear")
    if re.search(r"\\(begin|end|\\|int|iint|oint|matrix|cases|over|choose|frac\s*\d)", tex) or "&" in tex.replace(r"\&", ""):
        raise Unspeakable("structure not speakable")
    parser = _Parser(tex)
    nodes = parser.seq()
    spoken = _render(nodes).strip(" ,;")
    if not spoken or re.search(r"[\\{}^_]", spoken):
        raise Unspeakable("residue")
    return spoken


# ------------------------------------------------------------------ plain text (Markdown, Unicode math, currency)

MATH_SPAN = re.compile(r"\\\((.+?)\\\)|\\\[(.+?)\\\]|\$\$(.+?)\$\$|(?<![\\\w$])\$([^$\n]+?)\$(?!\w)", re.S)
MATH_TOKEN = re.compile(r"\[\[math:([A-Za-z0-9_:.-]+)\]\]")
ASCII_MATH = [   # plain-text notation inside otherwise verified prose ("R^(m×d)", "a[i] >= 5", "g_j")
    (re.compile(r"<="), " kleiner oder gleich "), (re.compile(r">="), " größer oder gleich "),
    (re.compile(r"!="), " ungleich "), (re.compile(r"=="), " gleich "), (re.compile(r"(?<![<>!=])=(?!=)"), " gleich "),
    (re.compile(r"\^\(([^()]{1,40})\)"), r" hoch (\1)"), (re.compile(r"\^(\w{1,6})"), r" hoch \1"),
    (re.compile(r"(?<=\S)_\{([^{}]{1,20})\}"), r" \1"), (re.compile(r"(?<=[^\s_])_(?=\w)"), " "),
    (re.compile(r"/(?=∂)"), " durch "),
]
UNICODE = [
    (re.compile(r"(\d)\s*%"), r"\1 Prozent"), (re.compile(r"(\d)\s*€"), r"\1 Euro"), (re.compile(r"€\s*(\d[\d.,]*)"), r"\1 Euro"),
    (re.compile(r"\$\s*(\d[\d.,]*)"), r"\1 Dollar"), (re.compile(r"(\d)\s*\$"), r"\1 Dollar"),
    (re.compile("ᵀ"), " transponiert "), (re.compile("²"), " Quadrat"), (re.compile("³"), " hoch 3"),
    (re.compile("⁻¹"), " hoch minus 1"), (re.compile("−∞"), " minus unendlich"), (re.compile("∞"), " unendlich"),
    (re.compile("≤"), " kleiner oder gleich "), (re.compile("≥"), " größer oder gleich "), (re.compile("≠"), " ungleich "),
    (re.compile("≈"), " ungefähr "), (re.compile("→"), " nach "), (re.compile("∈"), " Element von "),
    (re.compile("×"), " mal "), (re.compile("·"), " mal "), (re.compile("−"), " minus "), (re.compile("√"), " Wurzel aus "),
    (re.compile("∑"), " Summe "), (re.compile("∂"), " partiell "), (re.compile("±"), " plus minus "),
    (re.compile("⟨"), " Skalarprodukt aus "), (re.compile("⟩"), " "),
]
GREEK_CHARS = dict(zip("αβγδεζηθικλμνξπρστυφχψωΓΔΘΛΞΠΣΦΨΩ",
                       ["Alpha", "Beta", "Gamma", "Delta", "Epsilon", "Zeta", "Eta", "Theta", "Iota", "Kappa",
                        "Lambda", "My", "Ny", "Xi", "Pi", "Rho", "Sigma", "Tau", "Ypsilon", "Phi", "Chi", "Psi",
                        "Omega", "groß Gamma", "groß Delta", "groß Theta", "groß Lambda", "groß Xi", "groß Pi",
                        "groß Sigma", "groß Phi", "groß Psi", "groß Omega"]))
SUBSCRIPTS = dict(zip("₀₁₂₃₄₅₆₇₈₉ᵢⱼₖₙₜ", "0123456789ijknt"))


@dataclass
class Speech:
    text: str
    fallbacks: list = field(default_factory=list)   # TeX spans replaced by the textbook reference


def fallback_phrase(section=None):
    return "(Formel im Lehrbuch, Abschnitt " + section + ")" if section else "(Formel im Lehrbuch)"


def resolve_tokens(text, unit=None):
    """[[math:id]] -> \\(tex\\) / \\[tex\\] using the unit's registry (same projection as the other products)."""
    registry = {m.get("id"): m for m in (unit or {}).get("mathematics", []) if isinstance(m, dict)}

    def repl(match):
        rec = registry.get(match[1])
        if not rec:
            return "[[math:" + match[1] + "]]"
        return (r"\[" + rec["tex"] + r"\]") if rec.get("display", True) else (r"\(" + rec["tex"] + r"\)")
    return MATH_TOKEN.sub(repl, str(text))


def _plain_unicode(text):
    for pattern, repl in ASCII_MATH + UNICODE:
        text = pattern.sub(repl, text)
    text = "".join(" " + GREEK_CHARS[c] + " " if c in GREEK_CHARS else c for c in text)
    text = re.sub("[" + "".join(SUBSCRIPTS) + "]+", lambda m: " " + " ".join(SUBSCRIPTS[c] for c in m[0]) + " ", text)
    return text


def _markdown(text, section):
    text = re.sub(r"```.*?```", " " + ("(Code im Lehrbuch, Abschnitt " + section + ")" if section
                                       else "(Code im Lehrbuch)") + " ", text, flags=re.S)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"(\*\*|__)(.+?)\1", r"\2", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.M)
    text = re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", text, flags=re.M)
    text = re.sub(r"^\s*>\s?", "", text, flags=re.M)
    # a paragraph or list line that ends without punctuation still needs a spoken boundary
    text = re.sub(r"(?<=[^\s.:;!?,])[ \t]*\n+", ". ", text)
    return text


def speakable(text, *, unit=None, section=None):
    """Speakable German text: math spans spoken or replaced by an honest textbook reference, Markdown removed."""
    text = resolve_tokens(text or "", unit)
    alts = {m.get("tex"): m.get("alt") for m in (unit or {}).get("mathematics", []) if isinstance(m, dict)}
    fallbacks = []
    spoken_spans = []

    def math(match):
        tex = next(g for g in match.groups() if g is not None).strip()
        if match[4] is not None and not re.search(r"[\\^_]", tex):
            return match[0]     # "$5 und $7": currency, not math
        try:
            spoken = speak_latex(tex)
        except Unspeakable:
            fallbacks.append(tex)
            alt = alts.get(tex)
            spoken = fallback_phrase(section)
            if isinstance(alt, str) and alt.strip():
                spoken = spoken[:-1] + ": " + alt.strip().rstrip(".") + ")"
        spoken_spans.append(spoken)
        return "\x00" + str(len(spoken_spans) - 1) + "\x00"

    text = MATH_SPAN.sub(math, text)
    text = MATH_TOKEN.sub(lambda m: (fallbacks.append(m[0]), fallback_phrase(section))[1], text)
    text = _markdown(text, section)
    text = _plain_unicode(text)
    text = re.sub("\x00(\\d+)\x00", lambda m: " " + spoken_spans[int(m[1])] + " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s+([,.;:!?)])", r"\1", text).replace("( ", "(")
    text = re.sub(r"\.{2,}", ".", text)
    return Speech(text, fallbacks)
