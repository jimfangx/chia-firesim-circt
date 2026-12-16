"""Recognize over-capacity LoadMem requests for pinned small-board baselines."""

import json


# These base configs have one fixed-size physical memory channel. Other
# profiles and boards continue through the normal compiler path.
CAPACITY = {
    'BaseCorigineMimicTurboGTConfig': 8 << 30,
    'BaseNitefuryConfig': 1 << 30,
}


def baseline_over_capacity(argv, annotation_path):
    if argv.count('--platform-config') != 1 or argv.count('--compile-baseline') != 1:
        return None
    config_at = argv.index('--platform-config') + 1
    if config_at == len(argv):
        return None
    profile = argv[config_at]
    limit = CAPACITY.get(profile)
    if limit is None:
        return None

    # HostMemoryAllocation.h merges all AddressSets with the same region name
    # into one virtual span, then rounds each region to a 4 KiB page. Require
    # explicit, valid metadata here so unknown forms still reach the compiler.
    try:
        annotations = json.loads(annotation_path.read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(annotations, list):
        return None
    regions = {}
    for row in annotations:
        if not isinstance(row, dict):
            return None
        if row.get('widgetClass') != 'midas.models.FASEDMemoryTimingModel':
            continue
        key = row.get('widgetConstructorKey')
        if not isinstance(key, dict):
            return None
        name = key.get('memoryRegionName')
        widths, edge = key.get('axi4Widths'), key.get('axi4Edge')
        if not isinstance(name, str) or not name or not isinstance(widths, dict) or not isinstance(edge, dict):
            return None
        bits, sets = widths.get('addrBits'), edge.get('address')
        if type(bits) is not int or not 1 <= bits <= 62 or not isinstance(sets, list) or not sets:
            return None
        low, high = regions.get(name, (1 << bits, -1))
        for item in sets:
            if not isinstance(item, dict):
                return None
            base, mask = item.get('base'), item.get('mask')
            if (type(base) is not int or type(mask) is not int or base < 0 or mask < 0
                    or (base & mask) or (base | mask) >= (1 << bits)):
                return None
            low, high = min(low, base), max(high, base | mask)
        regions[name] = (low, high)
    required = sum((high - low + 4096) // 4096 * 4096 for low, high in regions.values())
    if required <= limit:
        return None
    return {'profile': profile, 'required_bytes': required, 'capacity_bytes': limit}
