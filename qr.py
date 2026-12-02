"""Minimal ISO/IEC 18004 QR code encoder (byte mode, ECC-L, versions 1-10) using only stdlib."""

# ECC Level L tables for versions 1..10:
# (total_codewords, ec_per_block, group1_blocks, group1_data, group2_blocks, group2_data)
_VERSION_L = {
    1: (26, 7, 1, 19, 0, 0),
    2: (44, 10, 1, 34, 0, 0),
    3: (70, 15, 1, 55, 0, 0),
    4: (100, 20, 1, 80, 0, 0),
    5: (134, 26, 1, 108, 0, 0),
    6: (172, 18, 2, 68, 0, 0),
    7: (196, 20, 2, 78, 0, 0),
    8: (242, 24, 2, 97, 0, 0),
    9: (292, 30, 2, 116, 0, 0),
    10: (346, 18, 2, 68, 2, 69),
}

_ALIGNMENT_CENTERS = {
    1: (),
    2: (6, 18),
    3: (6, 22),
    4: (6, 26),
    5: (6, 30),
    6: (6, 34),
    7: (6, 22, 38),
    8: (6, 24, 42),
    9: (6, 26, 46),
    10: (6, 28, 50),
}

_GF_EXP = [0] * 512
_GF_LOG = [0] * 256


def _init_gf():
    value = 1
    for i in range(255):
        _GF_EXP[i] = value
        _GF_LOG[value] = i
        value <<= 1
        if value & 0x100:
            value ^= 0x11D
    for i in range(255, 512):
        _GF_EXP[i] = _GF_EXP[i - 255]


_init_gf()


def _gf_mul(a, b):
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator(degree):
    poly = [1]
    for i in range(degree):
        root = _GF_EXP[i]
        next_poly = [0] * (len(poly) + 1)
        for j, coef in enumerate(poly):
            next_poly[j] ^= coef
            next_poly[j + 1] ^= _gf_mul(coef, root)
        poly = next_poly
    return poly


def _rs_remainder(data, degree):
    gen = _rs_generator(degree)
    rem = [0] * degree
    for byte in data:
        factor = byte ^ rem[0]
        rem = rem[1:] + [0]
        if factor:
            for i in range(degree):
                rem[i] ^= _gf_mul(gen[i + 1], factor)
    return rem


def _select_version(byte_len):
    for version in range(1, 11):
        _, _, g1b, g1d, g2b, g2d = _VERSION_L[version]
        capacity_bytes = g1b * g1d + g2b * g2d
        count_bits = 8 if version <= 9 else 16
        # 4-bit mode indicator + count_bits + data bits must fit in capacity_bytes * 8
        if 4 + count_bits + byte_len * 8 <= capacity_bytes * 8:
            return version
    raise ValueError(f"Payload too long for QR versions 1-10 ({byte_len} bytes)")


def _encode_codewords(payload, version):
    _, ec_len, g1b, g1d, g2b, g2d = _VERSION_L[version]
    total_data = g1b * g1d + g2b * g2d
    count_bits = 8 if version <= 9 else 16

    bits = []
    def push(val, width):
        for shift in range(width - 1, -1, -1):
            bits.append((val >> shift) & 1)

    push(0b0100, 4)  # Byte mode
    push(len(payload), count_bits)
    for byte in payload:
        push(byte, 8)

    # Terminator (up to 4 zero bits) and byte alignment
    cap_bits = total_data * 8
    push(0, min(4, cap_bits - len(bits)))
    while len(bits) % 8:
        bits.append(0)

    data = []
    for i in range(0, len(bits), 8):
        byte = 0
        for b in bits[i:i + 8]:
            byte = (byte << 1) | b
        data.append(byte)

    pad_bytes = (0xEC, 0x11)
    pad_idx = 0
    while len(data) < total_data:
        data.append(pad_bytes[pad_idx])
        pad_idx ^= 1

    # Split into RS blocks and interleave
    blocks = []
    ec_blocks = []
    offset = 0
    for count, size in ((g1b, g1d), (g2b, g2d)):
        for _ in range(count):
            block = data[offset:offset + size]
            offset += size
            blocks.append(block)
            ec_blocks.append(_rs_remainder(block, ec_len))

    result = []
    max_data = max(len(b) for b in blocks)
    for i in range(max_data):
        for b in blocks:
            if i < len(b):
                result.append(b[i])
    for i in range(ec_len):
        for e in ec_blocks:
            result.append(e[i])
    return result


def _format_bits(mask):
    # ECC L = 01
    data = (0b01 << 3) | mask
    rem = data << 10
    for shift in range(4, -1, -1):
        if rem & (1 << (shift + 10)):
            rem ^= 0x537 << shift
    return ((data << 10) | rem) ^ 0x5412


def _version_bits(version):
    rem = version << 12
    for shift in range(5, -1, -1):
        if rem & (1 << (shift + 12)):
            rem ^= 0x1F25 << shift
    return (version << 12) | rem


def _build_base_matrix(version):
    size = 17 + 4 * version
    modules = [[False] * size for _ in range(size)]
    is_func = [[False] * size for _ in range(size)]

    def set_func(r, c, dark):
        if 0 <= r < size and 0 <= c < size:
            modules[r][c] = dark
            is_func[r][c] = True

    # Finder patterns + 1-module white separators
    for fr, fc in ((0, 0), (0, size - 7), (size - 7, 0)):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = fr + dr, fc + dc
                if 0 <= r < size and 0 <= c < size:
                    in_outer = 0 <= dr <= 6 and 0 <= dc <= 6
                    on_border = dr in (0, 6) or dc in (0, 6)
                    in_core = 2 <= dr <= 4 and 2 <= dc <= 4
                    set_func(r, c, in_outer and (on_border or in_core))

    # Timing patterns
    for i in range(8, size - 8):
        dark = (i % 2 == 0)
        set_func(6, i, dark)
        set_func(i, 6, dark)

    # Alignment patterns
    centers = _ALIGNMENT_CENTERS[version]
    for cr in centers:
        for cc in centers:
            if is_func[cr][cc]:
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    dark = max(abs(dr), abs(dc)) != 1
                    set_func(cr + dr, cc + dc, dark)

    # Reserve format info areas and fixed dark module
    for i in range(9):
        if not is_func[8][i]:
            set_func(8, i, False)
        if not is_func[i][8]:
            set_func(i, 8, False)
    for i in range(8):
        set_func(8, size - 1 - i, False)
        set_func(size - 1 - i, 8, False)
    set_func(4 * version + 9, 8, True)

    # Version info for version >= 7
    if version >= 7:
        vbits = _version_bits(version)
        for i in range(18):
            dark = bool((vbits >> i) & 1)
            a = size - 11 + (i % 3)
            b = i // 3
            set_func(a, b, dark)
            set_func(b, a, dark)

    return modules, is_func


def _place_format(modules, mask):
    size = len(modules)
    bits = _format_bits(mask)
    for i in range(6):
        dark = bool((bits >> i) & 1)
        modules[i][8] = dark
        modules[8][size - 1 - i] = dark
    modules[7][8] = bool((bits >> 6) & 1)
    modules[8][size - 7] = bool((bits >> 6) & 1)
    modules[8][8] = bool((bits >> 7) & 1)
    modules[8][size - 8] = bool((bits >> 7) & 1)
    modules[8][7] = bool((bits >> 8) & 1)
    modules[size - 7][8] = bool((bits >> 8) & 1)
    for i in range(9, 15):
        dark = bool((bits >> i) & 1)
        modules[8][14 - i] = dark
        modules[size - 15 + i][8] = dark


def _mask_bit(mask, r, c):
    if mask == 0:
        return (r + c) % 2 == 0
    if mask == 1:
        return r % 2 == 0
    if mask == 2:
        return c % 3 == 0
    if mask == 3:
        return (r + c) % 3 == 0
    if mask == 4:
        return (r // 2 + c // 3) % 2 == 0
    if mask == 5:
        return ((r * c) % 2 + (r * c) % 3) == 0
    if mask == 6:
        return (((r * c) % 2 + (r * c) % 3) % 2) == 0
    return (((r + c) % 2 + (r * c) % 3) % 2) == 0


def _penalty(modules):
    size = len(modules)
    score = 0

    # Rule 1: runs of 5+ same-colored modules in rows and columns
    for line in modules:
        run = 1
        for i in range(1, size):
            if line[i] == line[i - 1]:
                run += 1
            else:
                if run >= 5:
                    score += run - 2
                run = 1
        if run >= 5:
            score += run - 2
    for c in range(size):
        run = 1
        for r in range(1, size):
            if modules[r][c] == modules[r - 1][c]:
                run += 1
            else:
                if run >= 5:
                    score += run - 2
                run = 1
        if run >= 5:
            score += run - 2

    # Rule 2: 2x2 blocks of same color
    for r in range(size - 1):
        for c in range(size - 1):
            v = modules[r][c]
            if v == modules[r][c + 1] == modules[r + 1][c] == modules[r + 1][c + 1]:
                score += 3

    # Rule 3: finder-like patterns in rows/columns
    p1 = (True, False, True, True, True, False, True, False, False, False, False)
    p2 = (False, False, False, False, True, False, True, True, True, False, True)
    for r in range(size):
        row = tuple(modules[r])
        for c in range(size - 10):
            seg = row[c:c + 11]
            if seg == p1 or seg == p2:
                score += 40
    for c in range(size):
        col = tuple(modules[r][c] for r in range(size))
        for r in range(size - 10):
            seg = col[r:r + 11]
            if seg == p1 or seg == p2:
                score += 40

    # Rule 4: dark ratio balance
    dark_count = sum(1 for row in modules for cell in row if cell)
    percent = (dark_count * 100) // (size * size)
    k = min(abs(percent - 50) // 5, abs(percent + 1 - 50) // 5)
    score += k * 10
    return score


def encode_matrix(text):
    """Return a square 2D boolean matrix (True = dark module) for `text`."""
    payload = text.encode("utf-8")
    version = _select_version(len(payload))
    codewords = _encode_codewords(payload, version)
    bits = [(byte >> shift) & 1 for byte in codewords for shift in range(7, -1, -1)]

    base, is_func = _build_base_matrix(version)
    size = len(base)

    # Place data bits in upward/downward two-column zig-zag
    bit_idx = 0
    upward = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        rows_iter = range(size - 1, -1, -1) if upward else range(size)
        for row in rows_iter:
            for dc in (0, -1):
                c = col + dc
                if not is_func[row][c]:
                    base[row][c] = bool(bits[bit_idx]) if bit_idx < len(bits) else False
                    bit_idx += 1
        upward = not upward
        col -= 2

    best_mask = 0
    best_matrix = None
    best_score = 10**9
    for mask in range(8):
        cand = [row[:] for row in base]
        for r in range(size):
            for c in range(size):
                if not is_func[r][c] and _mask_bit(mask, r, c):
                    cand[r][c] = not cand[r][c]
        _place_format(cand, mask)
        score = _penalty(cand)
        if score < best_score:
            best_score = score
            best_mask = mask
            best_matrix = cand
    return best_matrix


def render_svg(text, quiet_zone=3):
    """Render `text` as a compact, crisp inline SVG QR code with accented finder cores."""
    matrix = encode_matrix(text)
    size = len(matrix)
    total = size + 2 * quiet_zone

    def is_finder_core(r, c):
        return (
            (2 <= r <= 4 and 2 <= c <= 4)
            or (2 <= r <= 4 and size - 5 <= c <= size - 3)
            or (size - 5 <= r <= size - 3 and 2 <= c <= 4)
        )

    main_cmds = []
    eye_cmds = []
    for r in range(size):
        c = 0
        while c < size:
            if not matrix[r][c]:
                c += 1
                continue
            core = is_finder_core(r, c)
            start = c
            while c < size and matrix[r][c] and is_finder_core(r, c) == core:
                c += 1
            run = c - start
            cmd = f"M{start + quiet_zone} {r + quiet_zone}h{run}v1h-{run}z"
            if core:
                eye_cmds.append(cmd)
            else:
                main_cmds.append(cmd)

    return (
        f'<svg class="article-qr" viewBox="0 0 {total} {total}" '
        'shape-rendering="crispEdges" aria-hidden="true">'
        f'<path class="article-qr-body" d="{"".join(main_cmds)}"/>'
        f'<path class="article-qr-eye" d="{"".join(eye_cmds)}"/>'
        '</svg>'
    )
