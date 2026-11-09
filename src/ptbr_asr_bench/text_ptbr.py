"""Portuguese text normalization functions used to prepare the test references.

Copied without changes from the preparation recipes that produced the references of every
test set in this benchmark, so that references and hypotheses go through the same code.
Do not edit: `normalize.py` builds the chains from these functions, and the references
of `ptbr-bench prepare` must stay identical to the published ones.
"""

import re

# Matches two or more consecutive whitespace characters.
_SPACE_RE = re.compile(r"\s{2,}")

# ---------------------------------------------------------------------------
# Acronym normalization
# ---------------------------------------------------------------------------
# Known Brazilian Portuguese acronyms whose spaced form (e.g. "I N S S")
# should be collapsed to the compact form ("INSS") before lowercasing.
# Keep the list conservative — only unambiguous, well-known acronyms.
_KNOWN_ACRONYMS: frozenset = frozenset(
    {
        # Health / science
        "AVC",  # Acidente Vascular Cerebral
        "DNA",  # Ácido Desoxirribonucleico
        "EDTA",  # Ácido Etilenodiamino Tetra-Acético
        "DHPP",  # Vacina canina (Distemper, Hepatite, Parainfluenza, Parvovírus)
        "FDA",  # Food and Drug Administration
        "GHB",  # Gama-Hidroxibutirato
        "HIV",  # Human Immunodeficiency Virus
        "HTLV",  # Human T-Lymphotropic Virus
        "IML",  # Instituto Médico Legal
        "OMS",  # Organização Mundial da Saúde
        "ANS",  # Agência Nacional de Saúde Suplementar
        # Tech / communications
        "CD",  # Compact Disc
        "FM",  # Frequência Modulada
        "GPS",  # Global Positioning System
        "MMS",  # Multimedia Messaging Service
        "SMS",  # Short Message Service
        "TV",  # Televisão
        "URL",  # Uniform Resource Locator
        # Brazilian government / institutions
        "BNDES",  # Banco Nacional de Desenvolvimento Econômico e Social
        "CET",  # Companhia de Engenharia de Tráfego
        "CNMP",  # Conselho Nacional do Ministério Público
        "CNPJ",  # Cadastro Nacional da Pessoa Jurídica
        "CPTM",  # Companhia Paulista de Trens Metropolitanos
        "DNPM",  # Departamento Nacional de Produção Mineral
        "INSS",  # Instituto Nacional do Seguro Social
        "MPF",  # Ministério Público Federal
        "PRF",  # Polícia Rodoviária Federal
        "SPU",  # Secretaria do Patrimônio da União
        "UFC",  # Universidade Federal do Ceará / Ultimate Fighting Championship
        "USP",  # Universidade de São Paulo
        # Identification / geography
        "DF",  # Distrito Federal
        "PM",  # Polícia Militar
        "RG",  # Registro Geral
        "SC",  # Santa Catarina
        "SP",  # São Paulo
        # Political parties
        "PDT",  # Partido Democrático Trabalhista
        "PPS",  # Partido Popular Socialista
        "PRB",  # Partido Republicano Brasileiro
        "PSOL",  # Partido Socialismo e Liberdade
        "PSTU",  # Partido Socialista dos Trabalhadores Unificado
        # Media / entertainment / automotive / international
        "BBB",  # Big Brother Brasil
        "BMW",  # Bayerische Motoren Werke
        "CDI",  # Certificado de Depósito Interbancário
        "CDM",  # Conselho de Direitos da Mulher / Clean Development Mechanism
        "CNN",  # Cable News Network
        "CSI",  # Crime Scene Investigation
        "DCI",  # Denominação Comum Internacional
        "DVD",  # Digital Versatile Disc
        "FHC",  # Fernando Henrique Cardoso
        "GNR",  # Guarda Nacional Republicana
        "HSBC",  # Hongkong and Shanghai Banking Corporation
        "MSN",  # MSN Messenger
        "MTV",  # Music Television
        "NBA",  # National Basketball Association
        "NHL",  # National Hockey League
        "PHP",  # PHP programming language
        "RTP",  # Rádio e Televisão de Portugal
        "SUV",  # Sport Utility Vehicle
        "SVU",  # Special Victims Unit
        "VMA",  # Video Music Awards
        "WWW",  # World Wide Web
    }
)

# Pre-compile one pattern per acronym, sorted longest-first to avoid
# partial matches (e.g. match "B N D E S" before "B N D").
_ACRONYM_SUBS: list = sorted(
    [
        (
            re.compile(
                r"(?<!\w)" + re.escape(" ".join(a)) + r"(?!\w)",
                re.IGNORECASE,
            ),
            a,
        )
        for a in _KNOWN_ACRONYMS
    ],
    key=lambda pair: -len(pair[0].pattern),
)


def normalize_acronyms(text: str) -> str:
    """Collapse known spaced acronyms to compact uppercase form.

    Must be called BEFORE .lower() so the uppercase compact form is then
    lowercased uniformly with the rest of the text.

    Example:
        'o I N S S vai recolher'  →  'o INSS vai recolher'
        'via G P S'               →  'via GPS'
    """
    for pat, acronym in _ACRONYM_SUBS:
        text = pat.sub(acronym, text)
    return text


# ---------------------------------------------------------------------------
# Compound-word normalization
# ---------------------------------------------------------------------------
# Standardises common Portuguese compound words that transcribers often write
# without the conventional hyphen.  Applied AFTER lowercasing.
_COMPOUND_WORD_SUBS: list = [
    # Days of the week
    (re.compile(r"\bsegunda[\s-]feira\b", re.IGNORECASE), "segunda-feira"),
    (re.compile(r"\bterça[\s-]feira\b", re.IGNORECASE), "terça-feira"),
    (re.compile(r"\bteça[\s-]feira\b", re.IGNORECASE), "terça-feira"),  # typo
    (re.compile(r"\bquarta[\s-]feira\b", re.IGNORECASE), "quarta-feira"),
    (re.compile(r"\bquinta[\s-]feira\b", re.IGNORECASE), "quinta-feira"),
    (re.compile(r"\bsexta[\s-]feira\b", re.IGNORECASE), "sexta-feira"),
    # Email — normalise all variants to the hyphenated form
    (re.compile(r"\be[\s-]mails\b", re.IGNORECASE), "e-mails"),
    (re.compile(r"\bemails\b", re.IGNORECASE), "e-mails"),
    (re.compile(r"\be[\s-]mail\b", re.IGNORECASE), "e-mail"),
    (re.compile(r"\bemail\b", re.IGNORECASE), "e-mail"),
]


def normalize_hyphens(text: str) -> str:
    """Remove invalid hyphens; keep only those flanked by word chars on both sides.

    Applied AFTER punctuation removal (which already keeps '-').

    Examples:
        '-americano'    → 'americano'
        '---da'         → 'da'
        '--'            → ''
        'al-din'        → 'al-din'        (kept)
        'segunda-feira' → 'segunda-feira'  (kept)
    """
    # Step 1: collapse runs of multiple hyphens to a single one
    text = re.sub(r"-{2,}", "-", text)
    # Step 2: drop hyphens not flanked by word chars on both sides
    text = re.sub(r"(?<!\w)-|-(?!\w)", "", text)
    return text


def normalize_compound_words(text: str) -> str:
    """Standardise unhyphenated compound words to their canonical hyphenated form.

    Apply AFTER lowercasing.  Examples:
        'segunda feira'  →  'segunda-feira'
        'email'          →  'e-mail'
    """
    for pat, repl in _COMPOUND_WORD_SUBS:
        text = pat.sub(repl, text)
    return text


def normalize_trema(text: str) -> str:
    """Replace ü/Ü with u/U (pre-AO1990 Portuguese trema).

    Applied after lowercase so only the lowercase form needs to be handled,
    but the uppercase replacement is kept for callers that apply this before
    lowercasing.

    Examples:
        tranqüilo  → tranquilo
        freqüência → frequência
        cinqÜenta  → cinqUenta  (before lowercase)
    """
    return text.replace("ü", "u").replace("Ü", "U")


def normalize_whitespace(text: str) -> str:
    """Collapse runs of whitespace to a single space and strip edges."""
    return _SPACE_RE.sub(" ", text).strip()


# ---------------------------------------------------------------------------
# PT-BR alphabet guard
# ---------------------------------------------------------------------------
# Lowercase alphabetic characters that are valid in Brazilian Portuguese.
_PT_ALPHA: frozenset = frozenset("abcdefghijklmnopqrstuvwxyzáéíóúâêôãõàç")


def has_non_pt_chars(text: str) -> bool:
    """Return True if *text* contains alphabetic characters outside PT-BR.

    Use to drop lines with Icelandic, Nordic, or other non-PT text before
    BPE training.  The check is performed on the lowercased string after
    trema normalisation so that 'ü' (already handled) is not flagged.

    Examples:
        'þórður kakali'   → True   (Icelandic thorn)
        'björk'           → True   (Nordic ö)
        'segunda-feira'   → False
        'tranquilo'       → False
    """
    return any(c.isalpha() and c not in _PT_ALPHA for c in text.lower())


# ---------------------------------------------------------------------------
# PT-BR number-format pre-normalisation
# ---------------------------------------------------------------------------
# In PT-BR: '.' is the thousands separator and ',' is the decimal separator.
# We normalise these BEFORE number expansion so that num2words receives
# standard Python float/int literals.
#
# Examples:
#   '5.000'     → '5000'
#   '210.000'   → '210000'
#   '2.000.000' → '2000000'
#   '2,2'       → '2.2'
#   '3,14'      → '3.14'

# Matches a dot that is a PT-BR thousands separator:
#   preceded by a digit AND followed by exactly 3 digits that are NOT
#   themselves followed by another digit.
_PT_THOUSANDS_RE = re.compile(r"(?<=\d)\.(?=\d{3}(?!\d))")
# Matches a comma used as PT-BR decimal separator (digit on both sides).
_PT_DECIMAL_RE = re.compile(r"(?<=\d),(?=\d)")


def normalize_pt_number_format(text: str) -> str:
    """Convert PT-BR number format to a neutral one suitable for num2words.

    - Removes thousands-separator dots:  '5.000'     → '5000'
    - Converts decimal commas to dots:   '2,2'       → '2.2'

    Must be called BEFORE any number-expansion step.
    """
    text = _PT_THOUSANDS_RE.sub("", text)
    text = _PT_DECIMAL_RE.sub(".", text)
    return text


# ---------------------------------------------------------------------------
# PT-BR degree-symbol expansion
# ---------------------------------------------------------------------------
# Converts degree symbols to words so that the subsequent number-expansion
# step can handle the leading digit as a plain cardinal.
#
# Examples (before number expansion):
#   '32°C'  → '32 graus celsius'
#   '100°F' → '100 graus fahrenheit'
#   '90°'   → '90 graus'

_DEGREE_RE = re.compile(r"(\d+)\s*°\s*([CF])?", re.IGNORECASE)


def _expand_degree(match: re.Match) -> str:
    num = match.group(1)
    unit = (match.group(2) or "").upper()
    if unit == "C":
        return f"{num} graus celsius"
    elif unit == "F":
        return f"{num} graus fahrenheit"
    return f"{num} graus"


def normalize_pt_degrees(text: str) -> str:
    """Replace degree symbols with Portuguese words.

    Must be called BEFORE number expansion so the digit is later
    converted to words together with the rest of the sentence.
    """
    return _DEGREE_RE.sub(_expand_degree, text)


# ---------------------------------------------------------------------------
# Number expansion (PT-BR, via num2words)
# ---------------------------------------------------------------------------


def _expand_percentage(match: re.Match) -> str:
    """'99%' / '2,2%' / '2.2%' → 'noventa e nove por cento' / 'dois vírgula dois por cento'"""
    try:
        from num2words import num2words

        raw = match.group(1)
        if "," in raw:
            # PT-BR format: '.' = thousands sep, ',' = decimal sep
            number = float(raw.replace(".", "").replace(",", "."))
        elif "." in raw:
            _, dec = raw.rsplit(".", 1)
            if len(dec) == 3:
                # thousands separator dot: '2.200' → 2200
                number = float(raw.replace(".", ""))
            else:
                # already-normalised decimal point: '2.2' → 2.2
                number = float(raw)
        else:
            number = float(raw)
        return num2words(number, lang="pt_BR") + " por cento"
    except Exception:
        return match.group(0)


def _expand_ordinal(match: re.Match) -> str:
    """'1º' / '2ª' → 'primeiro' / 'segunda'"""
    try:
        from num2words import num2words

        number = int(match.group(1))
        feminine = match.group(2) == "ª"
        try:
            return num2words(
                number, lang="pt_BR", to="ordinal", gender="f" if feminine else "m"
            )
        except TypeError:
            masc = num2words(number, lang="pt_BR", to="ordinal")
            if feminine:
                return re.sub(r"o\b", "a", masc)
            return masc
    except Exception:
        return match.group(0)


def _is_thousand_sep(int_part: str, dec_part: str) -> bool:
    """Decide if a dot is a thousands separator (already normalised) or decimal."""
    return len(dec_part) == 3


def _expand_number(match: re.Match) -> str:
    """Expand standalone numbers (integers and decimal floats)."""
    try:
        from num2words import num2words

        raw = match.group(0)
        if "." in raw:
            int_part, dec_part = raw.split(".", 1)
            if _is_thousand_sep(int_part, dec_part):
                return num2words(int(raw.replace(".", "")), lang="pt_BR")
            else:
                return num2words(float(raw), lang="pt_BR")
        else:
            return num2words(int(raw), lang="pt_BR")
    except Exception:
        return match.group(0)


def _expand_int(s: str) -> str:
    """Convert a digit string to Portuguese words."""
    try:
        from num2words import num2words

        return num2words(int(s), lang="pt_BR")
    except Exception:
        return s


def _expand_alpha_digit(match: re.Match) -> str:
    """'g1' → 'g um', 'px5s' → 'px cinco s'"""
    prefix = match.group(1)
    digits = match.group(2)
    suffix = match.group(3)
    parts = [prefix, _expand_int(digits)]
    if suffix:
        parts.append(suffix)
    return " ".join(parts)


def _expand_digit_alpha(match: re.Match) -> str:
    """'3g' → 'três g', '18horas' → 'dezoito horas'"""
    return _expand_int(match.group(1)) + " " + match.group(2)


# Compiled patterns — must be applied in the order used by normalize_numbers_pt.
_PERCENT_RE = re.compile(r"([\d.,]+)\s*%")
_ORDINAL_RE = re.compile(r"(\d+)\s*([ºª])")
_ALPHA_DIGIT_RE = re.compile(r"\b([a-zA-Z]+)(\d+)([a-zA-Z]*)\b")
_DIGIT_ALPHA_RE = re.compile(r"\b(\d+)([a-zA-Z]+)\b")
_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?\b")


def normalize_numbers_pt(text: str) -> str:
    """Expand all numeric tokens in a PT-BR string to Portuguese words.

    Handles percentages, ordinals, alphanumeric tokens, and plain
    cardinals / decimals.

    Expected call order in a full pipeline:
        normalize_pt_degrees(text)        # '32°C'  → '32 graus celsius'
        normalize_pt_number_format(text)  # '5.000' → '5000', '2,2' → '2.2'
        normalize_numbers_pt(text)        # '5000'  → 'cinco mil'
    """
    text = _PERCENT_RE.sub(_expand_percentage, text)
    text = _ORDINAL_RE.sub(_expand_ordinal, text)
    text = _ALPHA_DIGIT_RE.sub(_expand_alpha_digit, text)
    text = _DIGIT_ALPHA_RE.sub(_expand_digit_alpha, text)
    text = _NUMBER_RE.sub(_expand_number, text)
    return text
