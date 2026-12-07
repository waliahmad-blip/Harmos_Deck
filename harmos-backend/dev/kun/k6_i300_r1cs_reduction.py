"""Bounded Section 2 R1CS-to-polynomial research experiment.

The verifier receives the complete witness and reconstructs every row.
There is no committed oracle, succinct proof, FRI theorem, zero knowledge,
or deployed verifier here.
"""

from pathlib import Path
from runpy import run_path

_POWER = run_path(str(Path(__file__).with_name("k6_i300_power_sums.py")))
_ALGEBRAIC = _POWER["_ALGEBRAIC"]
_FIELD = _ALGEBRAIC["_FIELD"]
P = _POWER["P"]
DEGREE = _POWER["DEGREE"]
MAX_DIMENSION = 2
RELATION_ID = "kun-section2-r1cs-quotient-field-v1"


def _trim(values):
    result = list(values) or [0]
    while len(result) > 1 and result[-1] == 0:
        result.pop()
    return tuple(result)


def _add(left, right):
    size = max(len(left), len(right))
    return _trim(
        (
            (left[i] if i < len(left) else 0)
            + (right[i] if i < len(right) else 0)
        ) % P
        for i in range(size)
    )


def _negative(values):
    return _trim((-value) % P for value in values)


def _multiply(left, right):
    result = [0] * (len(left) + len(right) - 1)
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            result[i + j] = (result[i + j] + a * b) % P
    return _trim(result)


def _evaluate(values, point):
    result = 0
    for coefficient in reversed(values):
        result = (result * point + coefficient) % P
    return result


def _divide_by_linear(polynomial, root):
    """Divide a monic vanishing polynomial by X - root."""
    degree = len(polynomial) - 1
    if degree < 1:
        raise ValueError("linear division requires positive degree")
    quotient = [0] * degree
    quotient[-1] = polynomial[-1]
    for index in range(degree - 2, -1, -1):
        quotient[index] = (polynomial[index + 1] + root * quotient[index + 1]) % P
    if (polynomial[0] + root * quotient[0]) % P:
        raise RuntimeError("domain point is not a root of the vanishing polynomial")
    return _trim(quotient)


def _divide_monic(dividend, divisor):
    """Return quotient and remainder for a monic base-field divisor."""
    dividend = list(_trim(dividend))
    divisor = _trim(divisor)
    if divisor == (0,) or divisor[-1] != 1:
        raise ValueError("divisor must be nonzero and monic")
    quotient = [0] * max(1, len(dividend) - len(divisor) + 1)

    while dividend != [0] and len(dividend) >= len(divisor):
        shift = len(dividend) - len(divisor)
        factor = dividend[-1]
        quotient[shift] = factor
        for index, coefficient in enumerate(divisor):
            dividend[shift + index] = (
                dividend[shift + index] - factor * coefficient
            ) % P
        dividend = list(_trim(dividend))

    return _trim(quotient), _trim(dividend)


def _prepare(statement, witness):
    dimension = _POWER["_dimension"](statement)
    if dimension is None or not 1 <= dimension <= MAX_DIMENSION:
        return None
    residuals = _POWER["_residuals"](statement, witness)
    if residuals is None:
        return None
    system, _, _, _ = _POWER["_compile"](statement, dimension)
    count = system.num_constraints()
    if count < 1 or count >= P or len(residuals) != count:
        raise RuntimeError("unexpected Section 2 constraint count")

    # Domain H consists of the distinct base-field values 0 through count-1.
    vanishing = (1,)
    for point in range(count):
        vanishing = _multiply(vanishing, ((-point) % P, 1))

    polynomials = [[0] * count for _ in range(3)]
    for point, row in enumerate(system.constraints):
        basis = _divide_by_linear(vanishing, point)
        denominator = _evaluate(basis, point)
        if denominator == 0:
            raise RuntimeError("interpolation denominator is zero")
        inverse = pow(denominator, -1, P)
        values = (row.a.eval(witness), row.b.eval(witness), row.c.eval(witness))
        for column, value in enumerate(values):
            scale = value * inverse % P
            for index, coefficient in enumerate(basis):
                polynomials[column][index] = (
                    polynomials[column][index] + scale * coefficient
                ) % P

    a, b, c = (_trim(polynomial) for polynomial in polynomials)
    return a, b, c, vanishing, residuals, count


def constraint_polynomials(statement, witness):
    """Return interpolated A, B, C and the domain vanishing polynomial."""
    prepared = _prepare(statement, witness)
    if prepared is None:
        raise ValueError("invalid or unsupported Section 2 statement or witness")
    return prepared[:4]


def honest_quotient(statement, witness):
    """Construct a quotient only for a witness satisfying every source row."""
    prepared = _prepare(statement, witness)
    if prepared is None:
        raise ValueError("invalid or unsupported Section 2 statement or witness")
    a, b, c, vanishing, residuals, _ = prepared
    if any(residuals):
        raise ValueError("witness does not satisfy every Section 2 constraint")
    numerator = _add(_multiply(a, b), _negative(c))
    quotient, remainder = _divide_monic(numerator, vanishing)
    if remainder != (0,):
        raise RuntimeError("satisfied rows produced a nonzero quotient remainder")
    return quotient


def _valid_quotient(quotient, count):
    if type(quotient) is not tuple or not quotient:
        return False
    if any(type(value) is not int or not 0 <= value < P for value in quotient):
        return False
    if len(quotient) > 1 and quotient[-1] == 0:
        return False
    if count == 1:
        return quotient == (0,)
    return len(quotient) <= count - 1


def verify(statement, witness, quotient):
    """Check the fixed quotient identity at a fresh extension-field point."""
    prepared = _prepare(statement, witness)
    if prepared is None:
        return False
    a, b, c, vanishing, _, count = prepared
    if not _valid_quotient(quotient, count):
        return False

    try:
        challenge = _ALGEBRAIC["sample_challenge"]()
    except RuntimeError:
        return False

    evaluate = _ALGEBRAIC["evaluate_base_polynomial"]
    a_at = evaluate(a, challenge)
    b_at = evaluate(b, challenge)
    c_at = evaluate(c, challenge)
    z_at = evaluate(vanishing, challenge)
    q_at = evaluate(quotient, challenge)
    negative_c = tuple((-value) % P for value in c_at)
    left = _FIELD["add"](_FIELD["multiply"](a_at, b_at), negative_c)
    right = _FIELD["multiply"](z_at, q_at)
    return left == right

def conditional_row_error_bound(statement):
    """Root bound for fixed inputs with at least one violated source row.

    If the degree-11 construction is a field and the challenge is fresh
    and uniform after the witness and permitted quotient are fixed, the
    nonzero quotient-identity polynomial has degree at most 2*m - 2.
    This does not establish event coverage or a complete protocol bound.
    """
    from fractions import Fraction

    dimension = _POWER["_dimension"](statement)
    if dimension is None or not 1 <= dimension <= MAX_DIMENSION:
        raise ValueError("invalid or unsupported Section 2 statement")
    system, _, _, _ = _POWER["_compile"](statement, dimension)
    count = system.num_constraints()
    if count < 1 or count >= P:
        raise RuntimeError("unexpected Section 2 constraint count")
    return Fraction(2 * count - 2, P**DEGREE)


# Scratch research limits, not selected FRI parameters.
KOALABEAR_TWO_ADICITY = 24
MAX_EVALUATION_LOG_SIZE = 12
MAX_COSET_SHIFT_ATTEMPTS = 4096


def _maximum_two_adic_root():
    """Find an element of exact order 2**24 using a bounded search."""
    order = 1 << KOALABEAR_TWO_ADICITY
    if (P - 1) % order or (P - 1) % (order << 1) == 0:
        raise RuntimeError("unexpected KoalaBear two-adicity")
    exponent = (P - 1) // order
    for candidate in range(2, 257):
        root = pow(candidate, exponent, P)
        if pow(root, order, P) == 1 and pow(root, order // 2, P) != 1:
            return root
    raise RuntimeError("no maximum-order root found in the bounded search")


def koalabear_subgroup_root(log_size):
    """Return nested power-of-two roots derived from one maximum-order root."""
    if type(log_size) is not int or not 0 <= log_size <= KOALABEAR_TWO_ADICITY:
        raise ValueError("unsupported subgroup logarithm")
    if log_size == 0:
        return 1
    root = _maximum_two_adic_root()
    result = pow(root, 1 << (KOALABEAR_TWO_ADICITY - log_size), P)
    order = 1 << log_size
    if pow(result, order, P) != 1 or pow(result, order // 2, P) == 1:
        raise RuntimeError("derived root does not have the requested order")
    return result


def koalabear_coset_points(log_size, offset):
    """Return a bounded nonzero multiplicative coset."""
    if type(log_size) is not int or not 1 <= log_size <= MAX_EVALUATION_LOG_SIZE:
        raise ValueError("unsupported evaluation-domain logarithm")
    if type(offset) is not int or not 1 <= offset < P:
        raise ValueError("coset offset must be a canonical nonzero field element")

    size = 1 << log_size
    root = koalabear_subgroup_root(log_size)
    points = []
    value = offset
    for _ in range(size):
        points.append(value)
        value = value * root % P
    if value != offset or len(set(points)) != size:
        raise RuntimeError("candidate coset did not have the requested order")
    return tuple(points)


def candidate_evaluation_domain(statement, max_shift_attempts=256):
    """Choose a bounded coset disjoint from the current row domain.

    The size exceeds the quotient-identity degree bound. This is not a
    selected FRI rate, a proximity theorem, or a query-count derivation.
    """
    dimension = _POWER["_dimension"](statement)
    if dimension is None or not 1 <= dimension <= MAX_DIMENSION:
        raise ValueError("invalid or unsupported Section 2 statement")
    if (
        type(max_shift_attempts) is not int
        or not 1 <= max_shift_attempts <= MAX_COSET_SHIFT_ATTEMPTS
    ):
        raise ValueError("invalid coset-shift search limit")

    system, _, _, _ = _POWER["_compile"](statement, dimension)
    row_count = system.num_constraints()
    if row_count < 1 or row_count >= P:
        raise RuntimeError("unexpected Section 2 constraint count")

    degree_bound = 2 * row_count - 2
    required_size = max(2, degree_bound + 1)
    log_size = (required_size - 1).bit_length()
    if log_size > MAX_EVALUATION_LOG_SIZE:
        raise ValueError("required domain exceeds the research size limit")

    row_domain = set(range(row_count))
    stop = min(P, row_count + max_shift_attempts)
    for offset in range(row_count, stop):
        points = koalabear_coset_points(log_size, offset)
        if row_domain.isdisjoint(points):
            return {
                "row_count": row_count,
                "identity_degree_bound": degree_bound,
                "log_size": log_size,
                "offset": offset,
                "points": points,
            }
    raise ValueError("no disjoint coset found within the search limit")


def evaluate_identity_on_points(statement, witness, quotient, points):
    """Evaluate the bounded quotient identity on supplied base-field points."""
    prepared = _prepare(statement, witness)
    if prepared is None:
        raise ValueError("invalid or unsupported Section 2 statement or witness")
    a, b, c, vanishing, _, count = prepared
    if not _valid_quotient(quotient, count):
        raise ValueError("invalid quotient")
    if (
        type(points) is not tuple
        or not 1 <= len(points) <= (1 << MAX_EVALUATION_LOG_SIZE)
        or any(type(point) is not int or not 0 <= point < P for point in points)
        or len(set(points)) != len(points)
    ):
        raise ValueError("points must be distinct canonical base-field elements")

    return tuple(
        (
            _evaluate(a, point) * _evaluate(b, point)
            - _evaluate(c, point)
            - _evaluate(vanishing, point) * _evaluate(quotient, point)
        ) % P
        for point in points
    )


def _canonical_extension_element(value):
    return (
        type(value) is tuple
        and len(value) == DEGREE
        and all(type(coefficient) is int and 0 <= coefficient < P for coefficient in value)
    )


def _scale_extension(value, scalar):
    return tuple(coefficient * scalar % P for coefficient in value)


def fold_coset_layer(points, values, alpha):
    """Fold one canonical coset layer using a degree-11 field challenge.

    This is an algebra experiment. It has no commitment, query protocol,
    Fiat-Shamir transcript, FRI theorem, or end-to-end security claim.
    """
    if (
        type(points) is not tuple
        or len(points) < 2
        or len(points) > (1 << MAX_EVALUATION_LOG_SIZE)
        or len(points) & (len(points) - 1)
        or any(type(point) is not int or not 0 < point < P for point in points)
        or len(set(points)) != len(points)
    ):
        raise ValueError("invalid coset points")
    if type(values) is not tuple or len(values) != len(points):
        raise ValueError("invalid coset values")
    if not all(_canonical_extension_element(value) for value in values):
        raise ValueError("coset values must be canonical extension elements")
    if not _canonical_extension_element(alpha):
        raise ValueError("challenge must be a canonical extension element")

    log_size = len(points).bit_length() - 1
    if points != koalabear_coset_points(log_size, points[0]):
        raise ValueError("coset points are not in the canonical research order")

    half = len(points) // 2
    inverse_two = pow(2, -1, P)
    next_points = []
    next_values = []
    for index in range(half):
        x = points[index]
        if points[index + half] != (-x) % P:
            raise RuntimeError("coset pair is not x and minus x")
        left = values[index]
        right = values[index + half]
        negative_right = tuple((-coefficient) % P for coefficient in right)
        even = _scale_extension(_FIELD["add"](left, right), inverse_two)
        odd_scale = inverse_two * pow(x, -1, P) % P
        odd = _scale_extension(_FIELD["add"](left, negative_right), odd_scale)
        next_points.append(x * x % P)
        next_values.append(_FIELD["add"](even, _FIELD["multiply"](alpha, odd)))

    if len(set(next_points)) != half:
        raise RuntimeError("squared coset points are not distinct")
    return tuple(next_points), tuple(next_values)

class FullLayerFoldingReference:
    """Full-data reference for staged folding, not a committed-oracle proof.

    The witness and quotient are checked before any challenge is drawn.
    Each complete layer is fixed before its challenge. Verification reads
    every layer and performs every fold; it is not succinct or zero knowledge.
    """

    def __init__(self, statement, witness, quotient):
        prepared = _prepare(statement, witness)
        if prepared is None:
            raise ValueError("invalid or unsupported Section 2 statement or witness")
        a, b, c, vanishing, _, count = prepared
        if not _valid_quotient(quotient, count):
            raise ValueError("invalid quotient")

        numerator = _add(_multiply(a, b), _negative(c))
        if numerator != _multiply(vanishing, quotient):
            raise ValueError("quotient identity does not hold exactly")

        domain = candidate_evaluation_domain(statement)
        points = domain["points"]
        bound = max(1, count - 1)
        if bound >= len(points):
            raise RuntimeError("coefficient bound must be smaller than the domain")

        self._initial_points = points
        self._next_points = points
        self._degree_bound = bound
        self._expected_first = tuple(
            (_evaluate(quotient, point),) + (0,) * (DEGREE - 1)
            for point in points
        )
        self._layers = []
        self._alphas = []
        self._terminal = False
        self._failed = False
        self._result = None

    def commit_layer(self, values):
        """Fix a complete layer and then draw its challenge when required."""
        if self._failed or self._terminal:
            raise RuntimeError("reference is closed")
        if (
            type(values) is not tuple
            or len(values) != len(self._next_points)
            or not all(_canonical_extension_element(value) for value in values)
        ):
            raise ValueError("layer must contain canonical extension elements")

        if not self._layers and values != self._expected_first:
            self._failed = True
            raise ValueError("initial layer does not match the supplied quotient")

        self._layers.append(values)
        if self._degree_bound == 1:
            self._terminal = True
            return None

        if len(self._next_points) < 2:
            self._failed = True
            raise RuntimeError("domain exhausted before reaching the terminal bound")
        try:
            alpha = _ALGEBRAIC["sample_challenge"]()
        except Exception as error:
            self._failed = True
            raise RuntimeError("challenge sampling failed") from error
        if not _canonical_extension_element(alpha):
            self._failed = True
            raise RuntimeError("challenge sampler returned a noncanonical element")

        self._alphas.append(alpha)
        half = len(self._next_points) // 2
        self._next_points = tuple(
            point * point % P for point in self._next_points[:half]
        )
        self._degree_bound = (self._degree_bound + 1) // 2
        return alpha

    def verify(self):
        """Recompute every fold and check the complete terminal layer."""
        if self._result is not None:
            return self._result
        if self._failed or not self._terminal:
            return False

        points = self._initial_points
        for index, alpha in enumerate(self._alphas):
            next_points, next_values = fold_coset_layer(
                points, self._layers[index], alpha
            )
            if next_values != self._layers[index + 1]:
                self._result = False
                return False
            points = next_points

        terminal = self._layers[-1]
        self._result = bool(terminal) and all(
            value == terminal[0] for value in terminal
        )
        return self._result

import secrets as _i300_query_secrets


class SampledFoldingReference(FullLayerFoldingReference):
    """Bounded in-process simulation of sampled folding checks.

    Complete layers remain in memory. The query count is a trusted
    experiment parameter, not a theorem-derived security parameter.
    Python-private state is not a cryptographic commitment.
    """

    MAX_QUERIES = 64

    def __init__(self, statement, witness, quotient, query_count):
        if type(query_count) is not int or not 1 <= query_count <= self.MAX_QUERIES:
            raise ValueError("invalid trusted query count")
        super().__init__(statement, witness, quotient)
        self._query_count = query_count
        self._queries = None

    def verify(self):
        """Sample after the terminal layer, then check selected fold chains."""
        if self._result is not None:
            return self._result
        if self._failed or not self._terminal:
            return False

        initial_size = len(self._initial_points)
        queries = []
        try:
            for _ in range(self._query_count):
                index = _i300_query_secrets.randbelow(initial_size)
                if type(index) is not int or not 0 <= index < initial_size:
                    self._failed = True
                    return False
                queries.append(index)
        except Exception:
            self._failed = True
            return False
        self._queries = tuple(queries)

        terminal = self._layers[-1]
        if not terminal or any(value != terminal[0] for value in terminal):
            self._result = False
            return False

        inverse_two = pow(2, -1, P)
        for initial_index in self._queries:
            points = self._initial_points
            index = initial_index
            for round_index, alpha in enumerate(self._alphas):
                half = len(points) // 2
                if half < 1:
                    self._result = False
                    return False
                low = index % half
                x = points[low]
                if points[low + half] != (-x) % P:
                    self._result = False
                    return False

                layer = self._layers[round_index]
                left = layer[low]
                right = layer[low + half]
                negative_right = tuple((-coefficient) % P for coefficient in right)
                even = _scale_extension(_FIELD["add"](left, right), inverse_two)
                odd_scale = inverse_two * pow(x, -1, P) % P
                odd = _scale_extension(_FIELD["add"](left, negative_right), odd_scale)
                expected = _FIELD["add"](even, _FIELD["multiply"](alpha, odd))

                if expected != self._layers[round_index + 1][low]:
                    self._result = False
                    return False
                index = low
                points = tuple(point * point % P for point in points[:half])

        self._result = True
        return True

from dataclasses import dataclass as _i300_dataclass
import hashlib as _i300_hashlib
import hmac as _i300_hmac

_I300_MERKLE_LEAF = b"HARMOS-KUN-I300-MERKLE-LEAF\x00"
_I300_MERKLE_NODE = b"HARMOS-KUN-I300-MERKLE-NODE\x00"
_I300_MERKLE_DIGEST_BYTES = 64
_I300_MERKLE_MAX_LAYER = 32


def _i300_merkle_u32(value):
    if type(value) is not int or not 0 <= value < (1 << 32):
        raise ValueError("value must be a canonical unsigned 32-bit integer")
    return value.to_bytes(4, "big")


def _i300_merkle_leaf(layer, count, index, value):
    if not _canonical_extension_element(value):
        raise ValueError("leaf must be a canonical extension element")
    frame = (
        _I300_MERKLE_LEAF
        + _i300_merkle_u32(layer)
        + _i300_merkle_u32(count)
        + _i300_merkle_u32(index)
        + _FIELD["encode"](value)
    )
    return _i300_hashlib.sha512(frame).digest()


def _i300_merkle_node(layer, count, depth, left, right):
    if (
        type(left) is not bytes
        or type(right) is not bytes
        or len(left) != _I300_MERKLE_DIGEST_BYTES
        or len(right) != _I300_MERKLE_DIGEST_BYTES
    ):
        raise ValueError("Merkle child digests must be canonical bytes")
    frame = (
        _I300_MERKLE_NODE
        + _i300_merkle_u32(layer)
        + _i300_merkle_u32(count)
        + _i300_merkle_u32(depth)
        + left
        + right
    )
    return _i300_hashlib.sha512(frame).digest()


@_i300_dataclass(frozen=True, slots=True)
class I300MerkleOpening:
    value: tuple
    path: tuple


class I300MerkleLayer:
    """Full in-memory layer tree for research; not a production commitment."""

    def __init__(self, layer, values):
        if type(layer) is not int or not 0 <= layer <= _I300_MERKLE_MAX_LAYER:
            raise ValueError("invalid layer identifier")
        if (
            type(values) is not tuple
            or not values
            or len(values) > (1 << MAX_EVALUATION_LOG_SIZE)
            or len(values) & (len(values) - 1)
            or not all(_canonical_extension_element(value) for value in values)
        ):
            raise ValueError("layer values must be canonical and power-of-two sized")

        count = len(values)
        levels = [tuple(
            _i300_merkle_leaf(layer, count, index, value)
            for index, value in enumerate(values)
        )]
        depth = 0
        while len(levels[-1]) > 1:
            previous = levels[-1]
            levels.append(tuple(
                _i300_merkle_node(
                    layer, count, depth, previous[index], previous[index + 1]
                )
                for index in range(0, len(previous), 2)
            ))
            depth += 1

        self._layer = layer
        self._values = values
        self._levels = tuple(levels)

    @property
    def root(self):
        return self._levels[-1][0]

    @property
    def count(self):
        return len(self._values)

    def open(self, index):
        if type(index) is not int or not 0 <= index < self.count:
            raise ValueError("opening index outside the layer")
        position = index
        path = []
        for level in self._levels[:-1]:
            path.append(level[position ^ 1])
            position //= 2
        return I300MerkleOpening(self._values[index], tuple(path))


def verify_i300_merkle_opening(root, layer, count, index, opening):
    """Verify against the caller-supplied root, layer, count, and index."""
    if (
        type(root) is not bytes
        or len(root) != _I300_MERKLE_DIGEST_BYTES
        or type(layer) is not int
        or not 0 <= layer <= _I300_MERKLE_MAX_LAYER
        or type(count) is not int
        or not 1 <= count <= (1 << MAX_EVALUATION_LOG_SIZE)
        or count & (count - 1)
        or type(index) is not int
        or not 0 <= index < count
        or type(opening) is not I300MerkleOpening
        or not _canonical_extension_element(opening.value)
        or type(opening.path) is not tuple
        or len(opening.path) != count.bit_length() - 1
        or any(
            type(sibling) is not bytes
            or len(sibling) != _I300_MERKLE_DIGEST_BYTES
            for sibling in opening.path
        )
    ):
        return False

    digest = _i300_merkle_leaf(layer, count, index, opening.value)
    position = index
    for depth, sibling in enumerate(opening.path):
        if position & 1:
            digest = _i300_merkle_node(layer, count, depth, sibling, digest)
        else:
            digest = _i300_merkle_node(layer, count, depth, digest, sibling)
        position //= 2
    return _i300_hmac.compare_digest(digest, root)


class MerkleCommittedFoldingReference(SampledFoldingReference):
    """In-process folding reference with locally recorded layer roots.

    This is not a serialized proof protocol. Roots, full trees, and layers
    are held locally; no end-to-end commitment or FRI theorem is claimed.
    """

    def __init__(self, statement, witness, quotient, query_count):
        super().__init__(statement, witness, quotient, query_count)
        self._trees = []
        self._roots = []

    def commit_layer(self, values):
        if self._failed or self._terminal:
            raise RuntimeError("reference is closed")
        tree = I300MerkleLayer(len(self._trees), values)
        self._trees.append(tree)
        self._roots.append(tree.root)
        try:
            return super().commit_layer(values)
        except Exception:
            self._trees.pop()
            self._roots.pop()
            raise

    def verify(self):
        if self._result is not None:
            return self._result
        if (
            self._failed
            or not self._terminal
            or len(self._trees) != len(self._alphas) + 1
            or len(self._roots) != len(self._trees)
        ):
            return False

        initial_size = len(self._initial_points)
        queries = []
        try:
            for _ in range(self._query_count):
                index = _i300_query_secrets.randbelow(initial_size)
                if type(index) is not int or not 0 <= index < initial_size:
                    self._failed = True
                    return False
                queries.append(index)
        except Exception:
            self._failed = True
            return False
        self._queries = tuple(queries)

        terminal_tree = self._trees[-1]
        terminal_value = None
        for index in range(terminal_tree.count):
            opening = terminal_tree.open(index)
            if not verify_i300_merkle_opening(
                self._roots[-1], len(self._trees) - 1,
                terminal_tree.count, index, opening
            ):
                self._result = False
                return False
            if terminal_value is None:
                terminal_value = opening.value
            elif opening.value != terminal_value:
                self._result = False
                return False
        if terminal_value is None:
            self._result = False
            return False

        inverse_two = pow(2, -1, P)
        for initial_index in self._queries:
            points = self._initial_points
            index = initial_index
            for layer, alpha in enumerate(self._alphas):
                tree = self._trees[layer]
                next_tree = self._trees[layer + 1]
                half = len(points) // 2
                if half < 1 or tree.count != len(points) or next_tree.count != half:
                    self._result = False
                    return False

                low = index % half
                high = low + half
                x = points[low]
                if points[high] != (-x) % P:
                    self._result = False
                    return False

                left = tree.open(low)
                right = tree.open(high)
                next_opening = next_tree.open(low)
                if not (
                    verify_i300_merkle_opening(self._roots[layer], layer, tree.count, low, left)
                    and verify_i300_merkle_opening(self._roots[layer], layer, tree.count, high, right)
                    and verify_i300_merkle_opening(
                        self._roots[layer + 1], layer + 1, next_tree.count, low, next_opening
                    )
                ):
                    self._result = False
                    return False

                negative_right = tuple((-coefficient) % P for coefficient in right.value)
                even = _scale_extension(_FIELD["add"](left.value, right.value), inverse_two)
                odd_scale = inverse_two * pow(x, -1, P) % P
                odd = _scale_extension(_FIELD["add"](left.value, negative_right), odd_scale)
                expected = _FIELD["add"](even, _FIELD["multiply"](alpha, odd))
                if expected != next_opening.value:
                    self._result = False
                    return False

                index = low
                points = tuple(point * point % P for point in points[:half])

        self._result = True
        return True
