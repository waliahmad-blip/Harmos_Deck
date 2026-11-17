
"""Verify one HARMOS receipt's ML-DSA-87 signature, and prove that this verifier can reject.

WHAT THIS FILE ANSWERS
======================
It reads one JSON file describing one receipt and answers exactly one question: do the
signature bytes in that file verify, under the public key bytes in that file, over the
UTF-8 encoding of the message in that file? The scheme is ML-DSA-87 as standardised in
FIPS 204 at NIST category 5, whose signature is exactly 4,627 bytes and whose public key
is exactly 2,592 bytes. Nothing else is inspected. In particular this file does not
establish that the signer was authorised, that the amounts balance, or that the key
belongs to the party you have in mind, and the PASS block says so rather than leaving a
reader to assume otherwise.

WHY IT IMPORTS NOTHING FROM HARMOS
==================================
A verifier that calls our own verification routine answers a narrower question than an
auditor is asking, because it establishes only that our code agrees with our code. The
trust argument here is the absence of our code from the path. This file imports the
standard library, one exception class and one key class from the `cryptography` package,
and nothing else. A reader who trusts the Python runtime and `cryptography` can trust the
verdict without trusting HARMOS in any respect.

WHY `InvalidSignature` IS IMPORTED
==================================
`cryptography.hazmat.primitives.asymmetric.mldsa` signals a failed check by raising
`cryptography.exceptions.InvalidSignature`, and there is no other way to distinguish that
outcome from a genuine malfunction. Catching `ValueError` instead would swallow real
defects; catching `Exception` would swallow everything. The import is therefore a
necessity of the library's interface rather than a widening of the trust boundary, and it
is the only import outside the standard library besides the key class itself.

WHAT A FAIL MEANS
=================
A FAIL is the finding that the signature in this file does not verify under the public key
in this file over the message in this file, and the receipt must not be trusted on the
strength of that signature. A FAIL is a legitimate result rather than a malfunction, so it
is reported as one line and exits 1. Malformed input also exits non-zero, but it never
renders a verdict at all, because a file that could not be read has not been judged and
must never be presented as though it had been.

THE NEGATIVE CONTROL
====================
This script proves it can reject, not merely accept. After a PASS it mutates exactly one
hexadecimal character of the signature, at a fixed position, to a different hexadecimal
digit of the same string length, and re-verifies. The modified signature must fail. A
verifier that accepted the modified signature would invalidate every PASS it has ever
printed, so that outcome exits 6 and prints a line that says the verifier is broken rather
than a line that says the check passed.

Only the signature is mutated. The message and the public key are left exactly as they
were, because changing either would exercise a different failure mode, and a control that
tests the wrong mechanism overstates the demonstration without lying about any single
number.

EXIT CODES
==========
0  the original signature verified AND the mutated signature was rejected
1  the original signature did not verify
2  the file could not be judged, so no verdict was reached
6  the mutated signature verified, which means this verifier cannot be trusted

DETERMINISM
===========
Two runs over the same file at the same path produce byte-identical output. There are no
timestamps, no random values, no environment reads, no network calls, and no file writes.
Every line printed is printable ASCII except the em dash inside the required catastrophic
verdict line, which is reproduced exactly as specified.
"""

import hashlib
import json
import sys
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA87PublicKey

# --------------------------------------------------------------------------------------
# Fixed sizes.
#
# These are properties of ML-DSA-87 at category 5, not configuration. They are written as
# literals so a reader can compare them against FIPS 204 without running anything, and
# they are cross-checked against each other at start-up so a typo in one of them cannot
# silently narrow a check. They are never derived at run time and never relaxed.
# --------------------------------------------------------------------------------------

SIGNATURE_BYTES: int = 4627
SIGNATURE_HEX_CHARS: int = 9254
PUBLIC_KEY_BYTES: int = 2592
PUBLIC_KEY_HEX_CHARS: int = 5184

# --------------------------------------------------------------------------------------
# Input contract.
# --------------------------------------------------------------------------------------

FIELD_RECEIPT_ID: str = "receipt_id"
FIELD_MESSAGE: str = "message"
FIELD_SIGNATURE_HEX: str = "signature_hex"
FIELD_PUBLIC_KEY_HEX: str = "public_key_hex"

REQUIRED_FIELDS: tuple[str, ...] = (
    FIELD_RECEIPT_ID,
    FIELD_MESSAGE,
    FIELD_SIGNATURE_HEX,
    FIELD_PUBLIC_KEY_HEX,
)

# --------------------------------------------------------------------------------------
# Exit codes.
#
# 0, 1 and 6 are verdicts. 2 is the absence of a verdict, and the distinction is load
# bearing: an unreadable file must never be cited as evidence against a receipt.
# --------------------------------------------------------------------------------------

EXIT_PASS: int = 0
EXIT_FAIL: int = 1
EXIT_INPUT: int = 2
EXIT_BROKEN: int = 6

# --------------------------------------------------------------------------------------
# Error codes.
#
# Every rejection carries a stable code so a transcript can be grepped, an escalation can
# name the exact failure, and a future tool can map the failure to a remedy without
# parsing English.
# --------------------------------------------------------------------------------------

CODE_USAGE: str = "USAGE-ARGC"
CODE_FILE_MISSING: str = "INPUT-NOT-FOUND"
CODE_FILE_DENIED: str = "INPUT-PERMISSION"
CODE_FILE_DIRECTORY: str = "INPUT-IS-DIRECTORY"
CODE_FILE_UNREADABLE: str = "INPUT-UNREADABLE"
CODE_FILE_EMPTY: str = "INPUT-EMPTY"
CODE_ENCODING: str = "INPUT-UTF8"
CODE_JSON_SYNTAX: str = "INPUT-JSON-SYNTAX"
CODE_JSON_DUPLICATE: str = "INPUT-JSON-DUPLICATE-KEY"
CODE_JSON_CONSTANT: str = "INPUT-JSON-CONSTANT"
CODE_JSON_SHAPE: str = "INPUT-JSON-SHAPE"
CODE_FIELD_MISSING: str = "FIELD-MISSING"
CODE_FIELD_TYPE: str = "FIELD-TYPE"
CODE_FIELD_EMPTY: str = "FIELD-EMPTY"
CODE_HEX_LENGTH: str = "HEX-LENGTH"
CODE_HEX_ALPHABET: str = "HEX-ALPHABET"
CODE_MESSAGE_ENCODING: str = "MESSAGE-UTF8"
CODE_KEY_IMPORT: str = "KEY-IMPORT"

# --------------------------------------------------------------------------------------
# Verdict lines.
#
# The two control lines are fixed strings because a transcript is evidence. The em dash in
# the catastrophic line is written as a \u escape so that this source file stays ASCII
# while the printed line matches the specified text character for character.
# --------------------------------------------------------------------------------------

VERDICT_PASS: str = "PASS"
VERDICT_FAIL: str = "FAIL"

CONTROL_REJECTED: str = "NEGATIVE CONTROL: REJECTED (correct)"
CONTROL_BROKEN: str = "NEGATIVE CONTROL: ACCEPTED \u2014 VERIFIER IS BROKEN"

PROGRAM_NAME: str = "verify_receipt_signature.py"

UTF8_BOM: bytes = b"\xef\xbb\xbf"

# How many offending hex positions are quoted in one diagnostic. A hostile file can carry
# thousands; the first few locate the problem and the rest add only noise.
MAX_REPORTED_OFFENDERS: int = 8

HEX_CYCLE_LOWER: str = "0123456789abcdef"
HEX_CYCLE_UPPER: str = "0123456789ABCDEF"
HEX_DIGITS: frozenset[str] = frozenset(HEX_CYCLE_LOWER) | frozenset(HEX_CYCLE_UPPER)

# --------------------------------------------------------------------------------------
# Failure.
# --------------------------------------------------------------------------------------


class InputError(Exception):
    """A refusal to judge a file, carrying a stable code and any lines of context.

    Every instance of this class means the same thing to a caller: no verdict was produced.
    It is raised for usage mistakes, unreadable files, invalid JSON, absent or ill-typed
    fields, malformed hex, and public key bytes that the ML-DSA parser rejects. It is never
    raised for a signature that simply does not verify, because that is a finding rather
    than a failure to judge.
    """

    __slots__ = ("code", "message", "context")

    def __init__(self, code: str, message: str, context: tuple[str, ...] = ()) -> None:
        """Record the code, the one-line message, and any context lines to print beneath it."""
        super().__init__(message)
        self.code: str = code
        self.message: str = message
        self.context: tuple[str, ...] = context


class DuplicateKeyFound(Exception):
    """Raised by the pairs hook when one object repeats a key; carries the key."""

    __slots__ = ("key",)

    def __init__(self, key: str) -> None:
        """Record the repeated key."""
        super().__init__(key)
        self.key: str = key


class NonFiniteConstantFound(Exception):
    """Raised by the constants hook when the parser meets NaN or an infinity literal."""

    __slots__ = ("literal",)

    def __init__(self, literal: str) -> None:
        """Record the literal that was met."""
        super().__init__(literal)
        self.literal: str = literal


# --------------------------------------------------------------------------------------
# Text rendering.
#
# Everything that reaches a terminal passes through `quoted`, which JSON-escapes the value
# with ensure_ascii, so a receipt_id containing a newline, a control character, or a
# right-to-left override can never forge or reorder a line of this report. That escaping
# is the whole defence: an id is escaped and printed, never escaped and then refused,
# because refusing a printable-but-odd id would reject receipts for a fault they do not
# have.
# --------------------------------------------------------------------------------------


def quoted(value: str) -> str:
    """Return the value as an ASCII-only double-quoted literal with escapes applied."""
    return json.dumps(value, ensure_ascii=True)


def codepoint_label(codepoint: int) -> str:
    """Return a codepoint in the conventional U+XXXX form."""
    return f"U+{codepoint:04X}"


def classify_character(character: str) -> str:
    """Name the class of a character, with the lookalikes a human eye will not catch.

    The interesting cases are not arbitrary Unicode. They are characters that resemble
    hexadecimal digits closely enough to survive a visual inspection during a paste: the
    fullwidth forms, the Arabic-Indic forms, and the subscript digits. Naming them turns an
    opaque "invalid character" into a diagnosis a person can act on.
    """
    codepoint: int = ord(character)
    if character in HEX_DIGITS:
        return "hexadecimal digit"
    if character.isspace():
        return "whitespace"
    if codepoint < 0x20 or codepoint == 0x7F:
        return "ASCII control character"
    if 0xFF10 <= codepoint <= 0xFF19:
        return "fullwidth digit, a lookalike no hexadecimal parser accepts"
    if 0xFF21 <= codepoint <= 0xFF26 or 0xFF41 <= codepoint <= 0xFF46:
        return "fullwidth letter, a lookalike no hexadecimal parser accepts"
    if 0x0660 <= codepoint <= 0x0669:
        return "Arabic-Indic digit, a lookalike no hexadecimal parser accepts"
    if 0x06F0 <= codepoint <= 0x06F9:
        return "Extended Arabic-Indic digit, a lookalike no hexadecimal parser accepts"
    if 0x2080 <= codepoint <= 0x2089:
        return "subscript digit, a lookalike no hexadecimal parser accepts"
    if codepoint > 0x7F:
        return "non-ASCII character, which a hexadecimal field must not contain"
    return "ASCII character outside the hexadecimal alphabet"


def describe_character(character: str) -> str:
    """Return a character quoted, with its codepoint and a plain description of its class."""
    return (
        f"{quoted(character)} ({codepoint_label(ord(character))}, "
        f"{classify_character(character)})"
    )


def line_is_printable(line: str) -> bool:
    """True when a line is ASCII, or is the one required line that carries a non-ASCII dash."""
    return line.isascii() or line == CONTROL_BROKEN


def emit(lines: list[str]) -> None:
    """Write one block of lines to stdout in a single call and flush, so blocks cannot interleave."""
    if not lines:
        return
    for line in lines:
        if not line_is_printable(line):
            raise RuntimeError("internal defect: refusing to print a non-ASCII line")
    sys.stdout.write("\n".join(lines) + "\n")
    sys.stdout.flush()


def emit_error(lines: list[str]) -> None:
    """Write one block of lines to stderr and flush, after flushing stdout so ordering survives."""
    if not lines:
        return
    sys.stdout.flush()
    for line in lines:
        if not line_is_printable(line):
            raise RuntimeError("internal defect: refusing to print a non-ASCII line")
    sys.stderr.write("\n".join(lines) + "\n")
    sys.stderr.flush()


# --------------------------------------------------------------------------------------
# Start-up invariants.
#
# A size typo is the one bug in this file that would weaken a check silently: a shorter
# required length would accept a truncated signature as well formed and then blame the
# signer when verification failed. The relationships below are asserted before any file is
# opened. A violation is a defect in this script rather than a finding about a receipt, so
# it raises and leaves a traceback on purpose: a silent clean exit would disguise a broken
# tool as a broken receipt.
# --------------------------------------------------------------------------------------


def check_module_invariants() -> None:
    """Assert that the hard-coded sizes agree with each other, or raise RuntimeError."""
    if SIGNATURE_HEX_CHARS != SIGNATURE_BYTES * 2:
        raise RuntimeError(
            "module invariant broken: SIGNATURE_HEX_CHARS is not twice SIGNATURE_BYTES"
        )
    if PUBLIC_KEY_HEX_CHARS != PUBLIC_KEY_BYTES * 2:
        raise RuntimeError(
            "module invariant broken: PUBLIC_KEY_HEX_CHARS is not twice PUBLIC_KEY_BYTES"
        )
    if SIGNATURE_BYTES != 4627 or PUBLIC_KEY_BYTES != 2592:
        raise RuntimeError(
            "module invariant broken: the ML-DSA-87 sizes were altered from 4627 and 2592"
        )
    if set(REQUIRED_FIELDS) != {
        FIELD_RECEIPT_ID,
        FIELD_MESSAGE,
        FIELD_SIGNATURE_HEX,
        FIELD_PUBLIC_KEY_HEX,
    }:
        raise RuntimeError("module invariant broken: REQUIRED_FIELDS drifted from the contract")
    if len(set(REQUIRED_FIELDS)) != len(REQUIRED_FIELDS):
        raise RuntimeError("module invariant broken: REQUIRED_FIELDS contains a duplicate")
    if MAX_REPORTED_OFFENDERS < 1:
        raise RuntimeError("module invariant broken: MAX_REPORTED_OFFENDERS must be positive")
    if len(HEX_CYCLE_LOWER) != 16 or len(HEX_CYCLE_UPPER) != 16:
        raise RuntimeError("module invariant broken: a hex cycle is not sixteen characters")
    if len(set(HEX_CYCLE_LOWER)) != 16 or len(set(HEX_CYCLE_UPPER)) != 16:
        raise RuntimeError("module invariant broken: a hex cycle repeats a character")


# --------------------------------------------------------------------------------------
# Reading the file.
# --------------------------------------------------------------------------------------


def read_receipt_bytes(path: Path) -> bytes:
    """Read the receipt file as raw bytes, or raise InputError naming the failure.

    No size cap is imposed. A receipt whose message is a whole order document is a
    legitimate receipt, and this script has no basis for declaring a particular length
    unacceptable. The caller chose the path, and the operating system chose the bound.
    """
    try:
        with path.open("rb") as handle:
            return handle.read()
    except FileNotFoundError:
        raise InputError(
            CODE_FILE_MISSING,
            f"no such file: {quoted(str(path))}",
            (
                "The path is used exactly as given on the command line; check it for a",
                "typo, and check that the shell did not expand a character in it.",
            ),
        ) from None
    except PermissionError:
        raise InputError(
            CODE_FILE_DENIED,
            f"permission denied: {quoted(str(path))}",
            ("The file exists but this process may not read it.",),
        ) from None
    except IsADirectoryError:
        raise InputError(
            CODE_FILE_DIRECTORY,
            f"path is a directory, not a file: {quoted(str(path))}",
            ("Pass the path of the receipt JSON file itself.",),
        ) from None
    except OSError as error:
        raise InputError(
            CODE_FILE_UNREADABLE,
            f"could not read {quoted(str(path))}: {type(error).__name__}: {error}",
        ) from None


def decode_receipt_text(raw: bytes, path: Path) -> tuple[str, bool]:
    """Decode the file as UTF-8, returning the text and whether a byte order mark was removed.

    The byte order mark is stripped rather than rejected, and the reason is worth being
    precise about. The signed object is the `message` field, not the enclosing file, so a
    mark before the opening brace changes no byte that any signature covers. It does,
    however, break `json.loads`, and failing a good receipt over an editor's habit would be
    a false negative. The removal is recorded in the check list so a reader is never left
    guessing which bytes were parsed.
    """
    if not raw:
        raise InputError(
            CODE_FILE_EMPTY,
            f"file is empty: {quoted(str(path))}",
            ("An empty file is not a receipt and carries no signature to check.",),
        )
    had_bom: bool = raw.startswith(UTF8_BOM)
    body: bytes = raw[len(UTF8_BOM):] if had_bom else raw
    try:
        return body.decode("utf-8"), had_bom
    except UnicodeDecodeError as error:
        raise InputError(
            CODE_ENCODING,
            f"file is not valid UTF-8: {quoted(str(path))}: {error.reason} "
            f"at byte {error.start}",
            (
                "A file saved as UTF-16 by some editors decodes as alternating zero bytes",
                "and fails here. Re-save the receipt as UTF-8 and run the check again.",
            ),
        ) from None


# --------------------------------------------------------------------------------------
# Parsing the JSON.
#
# Two parser hooks carry real weight. The pairs hook refuses duplicate keys, because a
# document with two `signature_hex` entries means the verifier and the signer may have read
# different values from the same file, which is a confusion worth failing rather than
# resolving by an unwritten convention. The constants hook refuses NaN, Infinity and
# -Infinity, which are not JSON and which no receipt has any use for.
# --------------------------------------------------------------------------------------


def pairs_to_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    """Build one JSON object from its pairs, refusing a repeated key anywhere in the file."""
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKeyFound(key)
        result[key] = value
    return result


def reject_constant(literal: str) -> object:
    """Refuse a JSON constant that the standard does not admit, such as NaN or Infinity."""
    raise NonFiniteConstantFound(literal)


def parse_receipt_object(text: str, path: Path) -> dict[str, object]:
    """Parse the file text into a top-level JSON object, or raise InputError naming the failure."""
    try:
        document: object = json.loads(
            text,
            object_pairs_hook=pairs_to_object,
            parse_constant=reject_constant,
        )
    except DuplicateKeyFound as error:
        raise InputError(
            CODE_JSON_DUPLICATE,
            f"file repeats the key {quoted(error.key)} in one object: {quoted(str(path))}",
            (
                "Two parsers may keep different values for a repeated key, and a receipt",
                "whose fields depend on which parser read it cannot be judged. Remove the",
                "duplicate and issue the file again from the source that produced it.",
            ),
        ) from None
    except NonFiniteConstantFound as error:
        raise InputError(
            CODE_JSON_CONSTANT,
            f"file contains the non-JSON literal {quoted(error.literal)}: "
            f"{quoted(str(path))}",
            ("JSON admits no NaN and no infinity. A receipt does not need either.",),
        ) from None
    except json.JSONDecodeError as error:
        raise InputError(
            CODE_JSON_SYNTAX,
            f"file is not valid JSON: {quoted(str(path))}: {error.msg} "
            f"at line {error.lineno} column {error.colno}",
            (
                "This usually means the file was truncated by a copy, or that a screenshot",
                "or a chat message was pasted instead of the file itself.",
            ),
        ) from None

    if not isinstance(document, dict):
        raise InputError(
            CODE_JSON_SHAPE,
            f"file must contain a JSON object at the top level, found "
            f"{type(document).__name__}: {quoted(str(path))}",
            ("The four required fields are read from the object itself, not from a list.",),
        )
    return {str(key): value for key, value in document.items()}


def unknown_fields(document: dict[str, object]) -> tuple[str, ...]:
    """Return the top-level keys outside the input contract, in sorted order.

    Extra keys are noted and ignored rather than refused. The bytes a signature covers are
    the `message` field, so a field beside it cannot alter the verdict, and refusing them
    would reject real receipts that carry issue metadata this tool does not model.
    """
    return tuple(sorted(key for key in document if key not in REQUIRED_FIELDS))


# --------------------------------------------------------------------------------------
# Reading the declared fields.
# --------------------------------------------------------------------------------------


def require_string(document: dict[str, object], field: str) -> str:
    """Return the named field as a non-empty string, or raise InputError naming the problem."""
    if field not in document:
        raise InputError(
            CODE_FIELD_MISSING,
            f"required key is missing: {quoted(field)}",
            (f"The file must carry these keys: {', '.join(REQUIRED_FIELDS)}.",),
        )
    value: object = document[field]
    if not isinstance(value, str):
        raise InputError(
            CODE_FIELD_TYPE,
            f"required key {quoted(field)} must be a JSON string, found "
            f"{type(value).__name__}",
            (
                "A number, a list, or a nested object in this position has no defined",
                "meaning here, so the file is refused rather than coerced.",
            ),
        )
    if value == "":
        raise InputError(
            CODE_FIELD_EMPTY,
            f"required key {quoted(field)} is an empty string",
            ("An empty value cannot be verified and cannot be told apart from a mistake.",),
        )
    return value


# --------------------------------------------------------------------------------------
# Hex.
#
# Every hex field is checked twice, once for length and once for alphabet, before any
# decode is attempted. The order matters for the diagnosis a caller receives: a string of
# the right length with a wrong character and a string of the wrong length with the right
# characters have different causes, and reporting the wrong one sends a person looking in
# the wrong place.
# --------------------------------------------------------------------------------------


def hex_field_bytes(text: str, label: str, required_hex_chars: int) -> bytes:
    """Validate a hex field's length and alphabet, then decode it, or raise InputError."""
    received: int = len(text)

    if received != required_hex_chars:
        raise InputError(
            CODE_HEX_LENGTH,
            f"{label}: expected {required_hex_chars} hex characters, got {received}",
            (
                f"A {label} of {required_hex_chars // 2} bytes is exactly "
                f"{required_hex_chars} hex characters. Nothing here is truncated to fit "
                f"and nothing is padded to fill.",
            ),
        )

    offenders: list[tuple[int, str]] = []
    for index, character in enumerate(text):
        if character not in HEX_DIGITS and len(offenders) < MAX_REPORTED_OFFENDERS:
            offenders.append((index, character))

    if offenders:
        raise InputError(
            CODE_HEX_ALPHABET,
            f"{label}: expected {required_hex_chars} hex characters, got {received} "
            f"of which at least {len(offenders)} are not hexadecimal characters",
            (f"The {label} field must contain only 0-9, a-f and A-F.",)
            + tuple(
                f"position {index}: {describe_character(character)}"
                for index, character in offenders
            )
            + (
                "A field that is otherwise correct but carries a pasted line break or a",
                "fullwidth digit is the usual cause. Re-copy the value from its source.",
            ),
        )

    raw: bytes = bytes.fromhex(text)
    if len(raw) != required_hex_chars // 2:
        raise RuntimeError(
            "internal defect: a hex field decoded to a length that its characters forbid"
        )
    return raw


# --------------------------------------------------------------------------------------
# The message.
# --------------------------------------------------------------------------------------


def encode_message(value: str) -> bytes:
    """Encode the signed message as UTF-8, or raise InputError naming the offending position.

    The text is encoded exactly as it stands. It is not normalised to any Unicode form, not
    trimmed, and not case-folded, because the signer committed to a byte string and any
    transformation here would verify a different string than the one that was signed.
    """
    try:
        return value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise InputError(
            CODE_MESSAGE_ENCODING,
            f"required key {quoted(FIELD_MESSAGE)} cannot be encoded as UTF-8: "
            f"{error.reason} at character {error.start}",
            (
                "A JSON escape such as a lone surrogate decodes to a character that has no",
                "UTF-8 encoding, so no byte string exists for a signer to have signed.",
            ),
        ) from None


# --------------------------------------------------------------------------------------
# The key and the verification.
# --------------------------------------------------------------------------------------


def load_public_key(raw: bytes) -> MLDSA87PublicKey:
    """Import raw public key bytes as an ML-DSA-87 public key, or raise InputError."""
    try:
        return MLDSA87PublicKey.from_public_bytes(raw)
    except ValueError as error:
        raise InputError(
            CODE_KEY_IMPORT,
            f"{FIELD_PUBLIC_KEY_HEX} decoded to {len(raw)} bytes but is not an acceptable "
            f"ML-DSA-87 public key: {error}",
            (
                "The bytes are the right length, so this is not a truncation. The parser",
                "rejects the encoding itself, which means the value is not a key rather",
                "than a key that failed a check.",
            ),
        ) from None


def verify_signature(
    public_key: MLDSA87PublicKey, signature: bytes, message: bytes
) -> bool:
    """Return True when the signature verifies over the message, and False when it does not."""
    try:
        public_key.verify(signature, message)
    except InvalidSignature:
        return False
    return True


# --------------------------------------------------------------------------------------
# The negative control.
#
# One hexadecimal character of the signature is advanced by one place around the
# hexadecimal cycle. Advancing is preferred to reversing because it never produces a
# character whose case differs from the original, and preferring a case-preserving change
# keeps the mutation to exactly one nibble rather than a nibble and a case bit. The cycle
# has sixteen distinct members and the step is one, so the new character is always
# different from the old one; that is checked rather than assumed.
#
# The position is the midpoint of the string, chosen because it is fixed, reproducible by
# hand from the receipt alone, and far from both ends, where an encoding error would
# produce a different symptom.
# --------------------------------------------------------------------------------------


def successor_hex_digit(character: str) -> str:
    """Return the next hexadecimal digit after this one, in the same case, never the same digit."""
    cycle: str = HEX_CYCLE_UPPER if character.isupper() else HEX_CYCLE_LOWER
    index: int = cycle.find(character)
    if index < 0:
        raise RuntimeError(
            "internal defect: asked for the successor of a character that is not hex"
        )
    return cycle[(index + 1) % len(cycle)]


class Mutation:
    """One single-character change to a hex string, with everything a reader needs to reproduce it."""

    __slots__ = ("position", "old_character", "new_character", "mutated_hex")

    def __init__(
        self, position: int, old_character: str, new_character: str, mutated_hex: str
    ) -> None:
        """Record the position, the two characters, and the resulting string."""
        self.position: int = position
        self.old_character: str = old_character
        self.new_character: str = new_character
        self.mutated_hex: str = mutated_hex

    def describe(self) -> str:
        """Return the reproduction line: which position, and which character became which."""
        return (
            f"changed one character of the signature at position {self.position} "
            f"(0-based): {quoted(self.old_character)} -> {quoted(self.new_character)}"
        )


def mutate_signature_hex(signature_hex: str) -> Mutation:
    """Change exactly one hexadecimal character at the midpoint, preserving length and changing the digit."""
    position: int = len(signature_hex) // 2
    if position >= len(signature_hex):
        raise RuntimeError("internal defect: the mutation position falls outside the string")
    old_character: str = signature_hex[position]
    new_character: str = successor_hex_digit(old_character)
    if new_character == old_character:
        raise RuntimeError("internal defect: the mutation did not change the character")
    mutated_hex: str = (
        signature_hex[:position] + new_character + signature_hex[position + 1:]
    )
    if len(mutated_hex) != len(signature_hex):
        raise RuntimeError("internal defect: the mutation changed the string length")
    return Mutation(position, old_character, new_character, mutated_hex)


def control_bytes(mutation: Mutation) -> bytes:
    """Decode the mutated hex string to bytes, guarding the two invariants the control rests on."""
    raw: bytes = bytes.fromhex(mutation.mutated_hex)
    if len(raw) != SIGNATURE_BYTES:
        raise RuntimeError("internal defect: the mutated signature is not 4,627 bytes")
    return raw


# --------------------------------------------------------------------------------------
# The report.
# --------------------------------------------------------------------------------------


def program_name(argv: list[str]) -> str:
    """Return the program name as invoked, for use in the usage line."""
    if not argv:
        return PROGRAM_NAME
    candidate: str = Path(argv[0]).name
    return candidate if candidate else PROGRAM_NAME


def render_evidence(
    receipt_id: str, message_digest: str, signature_bytes: int, public_key_bytes: int
) -> list[str]:
    """Return the four evidence values as labelled lines, identical wherever they appear."""
    return [
        f"  receipt_id: {quoted(receipt_id)}",
        f"  message sha512: {message_digest}",
        f"  signature length: {signature_bytes * 2} hex characters "
        f"({signature_bytes} bytes)",
        f"  public key length: {public_key_bytes * 2} hex characters "
        f"({public_key_bytes} bytes)",
    ]


def render_checks(checks: list[str]) -> list[str]:
    """Return the ledger of completed checks, each of which could have ended the run."""
    return [f"  - {check}" for check in checks]


def render_verdict(
    verdict: str,
    receipt_id: str,
    message_digest: str,
    signature_bytes: int,
    public_key_bytes: int,
) -> list[str]:
    """Return the verdict block: the token on its own line, then the four values again."""
    return [verdict] + render_evidence(
        receipt_id, message_digest, signature_bytes, public_key_bytes
    )


def render_not_established() -> list[str]:
    """Return the block naming what a PASS does not establish, in the same breath as the PASS."""
    return [
        "what this verdict does not establish:",
        "  That the signer was authorised to sign. A stolen key signs exactly as well as its owner.",
        "  That the content is true. This establishes who signed which bytes, and nothing else.",
        "  That the key belongs to the party you have in mind. Compare it with a second source.",
        "  That any arithmetic over the amounts balances. That is a separate proof, not read here.",
    ]


def render_fail_meaning() -> list[str]:
    """Return the block explaining a FAIL and what to do about it."""
    return [
        "what this verdict means:",
        "  The signature does not verify under this public key over this message.",
        "  Do not treat this receipt as sealed by the key it names.",
        "  A file altered after signing, a key from another receipt, or a message whose",
        "  bytes changed in transit all produce exactly this result.",
    ]


# --------------------------------------------------------------------------------------
# The run.
# --------------------------------------------------------------------------------------


def run(argv: list[str]) -> int:
    """Judge one receipt file, run the negative control, and return the exit code."""
    program: str = program_name(argv)

    if len(argv) != 2:
        raise InputError(
            CODE_USAGE,
            f"usage: {program} <receipt.json> "
            f"(received {max(len(argv) - 1, 0)} arguments)",
        )

    path: Path = Path(argv[1])

    # Everything below judges the file. Nothing is printed until the public key has been
    # accepted, because a transcript must never show a column of completed checks beneath
    # a file that was then refused.
    raw: bytes = read_receipt_bytes(path)
    text, had_bom = decode_receipt_text(raw, path)
    document: dict[str, object] = parse_receipt_object(text, path)
    extras: tuple[str, ...] = unknown_fields(document)

    receipt_id: str = require_string(document, FIELD_RECEIPT_ID)
    message: str = require_string(document, FIELD_MESSAGE)
    signature_hex: str = require_string(document, FIELD_SIGNATURE_HEX)
    public_key_hex: str = require_string(document, FIELD_PUBLIC_KEY_HEX)

    signature: bytes = hex_field_bytes(signature_hex, "signature", SIGNATURE_HEX_CHARS)
    public_key_raw: bytes = hex_field_bytes(
        public_key_hex, "public key", PUBLIC_KEY_HEX_CHARS
    )

    message_bytes: bytes = encode_message(message)
    message_digest: str = hashlib.sha512(message_bytes).hexdigest()

    public_key: MLDSA87PublicKey = load_public_key(public_key_raw)

    signature_bytes: int = len(signature)
    public_key_bytes: int = len(public_key_raw)

    checks: list[str] = [
        f"file read: {len(raw)} bytes",
        (
            "file decoded as UTF-8 with no byte order mark"
            if not had_bom
            else "file decoded as UTF-8 after removing a leading byte order mark, "
            "which sits outside every signed field"
        ),
        "file parsed as JSON, duplicate keys and non-finite literals refused",
        (
            "no top-level keys outside the contract"
            if not extras
            else "top-level keys outside the contract, noted and ignored: "
            + ", ".join(extras)
        ),
        f"{FIELD_RECEIPT_ID}: present, a JSON string, not empty",
        f"{FIELD_MESSAGE}: present, a JSON string, not empty",
        f"{FIELD_SIGNATURE_HEX}: present, a JSON string, not empty",
        f"{FIELD_PUBLIC_KEY_HEX}: present, a JSON string, not empty",
        f"signature: {SIGNATURE_HEX_CHARS} hex characters, every one hexadecimal",
        f"signature: decoded to {signature_bytes} bytes",
        f"public key: {PUBLIC_KEY_HEX_CHARS} hex characters, every one hexadecimal",
        f"public key: decoded to {public_key_bytes} bytes",
        f"message: encoded as UTF-8 to {len(message_bytes)} bytes, without normalisation",
        "public key: accepted by the ML-DSA-87 parser",
    ]

    # Inputs first, verdict second. Everything printed to this point is a statement about
    # the file, and every one of those statements has already been established.
    emit(
        [
            "HARMOS receipt signature verification",
            "tool: this file, which imports nothing from HARMOS",
            f"input: {quoted(str(path))}",
            "",
            "evidence, recorded before verification:",
            *render_evidence(
                receipt_id, message_digest, signature_bytes, public_key_bytes
            ),
            "",
            "checks completed before verification, each of which could have ended this run:",
            *render_checks(checks),
            "",
        ]
    )

    verified: bool = verify_signature(public_key, signature, message_bytes)

    if not verified:
        emit(
            [
                *render_verdict(
                    VERDICT_FAIL,
                    receipt_id,
                    message_digest,
                    signature_bytes,
                    public_key_bytes,
                ),
                "",
                *render_fail_meaning(),
                "",
                "the negative control was not run: a verifier that has just rejected the",
                "original signature has already shown that it can reject, so a second",
                "rejection would establish nothing beyond the first.",
                "",
                f"exit status {EXIT_FAIL}",
            ]
        )
        return EXIT_FAIL

    mutation: Mutation = mutate_signature_hex(signature_hex)
    mutated: bytes = control_bytes(mutation)
    if mutated == signature:
        raise RuntimeError(
            "internal defect: the negative control produced the original signature"
        )

    control_accepted: bool = verify_signature(public_key, mutated, message_bytes)

    emit(
        [
            *render_verdict(
                VERDICT_PASS,
                receipt_id,
                message_digest,
                signature_bytes,
                public_key_bytes,
            ),
            "",
            *render_not_established(),
            "",
        ]
    )

    if control_accepted:
        emit(
            [
                CONTROL_BROKEN,
                f"  {mutation.describe()}",
                "  this verifier accepted a signature whose single changed character cannot",
                "  have been produced by the signer, so every PASS it has printed is void,",
                "  including the one above.",
                "",
                f"exit status {EXIT_BROKEN}",
            ]
        )
        return EXIT_BROKEN

    emit(
        [
            CONTROL_REJECTED,
            f"  {mutation.describe()}",
            "  the mutated signature was rejected by the same key over the same message,",
            "  so this verifier distinguishes a signature from a near copy of one.",
            "",
            f"exit status {EXIT_PASS}",
        ]
    )
    return EXIT_PASS


def main(argv: list[str]) -> int:
    """Run the check and return an exit status: 0 PASS plus control, 1 FAIL, 2 no verdict, 6 broken."""
    check_module_invariants()
    try:
        return run(argv)
    except InputError as error:
        emit_error(
            [f"ERROR [{error.code}] {error.message}"]
            + [f"       {line}" for line in error.context]
        )
        return EXIT_INPUT


if __name__ == "__main__":
    sys.exit(main(sys.argv))