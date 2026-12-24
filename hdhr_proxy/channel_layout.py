"""Persist virtual ATSC assignments; never reuse an absent service's slot."""
import collections
import hashlib
import json
import logging
import os
import tempfile

logger = logging.getLogger(__name__)
MAX_MINOR = 99  # TVCT source_id = major * 100 + minor in this upstream version.


def _hash(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, separators=(',', ':')).encode('utf-8')).hexdigest()


def _identity(ch):
    # Names/IDs/group are more stable than signed stream URLs. Include name and
    # group because providers can reuse tvg-id across different stations.
    return _hash([str(getattr(ch, k, '') or '').strip() for k in ('name', 'tvg_id', 'tvg_name', 'group_title', 'tvg_chno')])


def _url(ch):
    return _hash(str(ch.url or ''))


def _atomic(path, data):
    directory = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix='.layout-', suffix='.tmp', dir=directory)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as out:
            json.dump(data, out, indent=2, ensure_ascii=True)
            out.write('\n')
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def resolve_layout(channels, initial_slots, plan, mapping, path, device_id, pool=None, full_pool=None):
    if not channels:
        raise RuntimeError('Empty playlist; persistent layout not changed.')
    first, last = plan.first_physical_channel, plan.last_physical_channel
    signature = {'device_id': str(device_id), 'type': plan.tuner_type, 'first': first, 'last': last,
                 'frequencies': [plan.frequency_for_physical_channel(p) for p in range(first, last+1)]}
    base_pool = list(range(first, last+1))
    pool = list(pool or base_pool)
    full_pool = list(full_pool or base_pool)
    old_pool = base_pool
    exists = os.path.exists(path)
    entries = []
    if exists:
        with open(path, encoding='utf-8') as f:
            saved = json.load(f)
        if saved.get('version') not in (1, 2) or saved.get('plan') != signature:
            raise RuntimeError('Saved channel layout belongs to a different tuner plan/device. Do not delete it unless you intend to rescan.')
        if saved['version'] == 2:
            if saved.get('pool') != full_pool or full_pool == base_pool:
                raise RuntimeError('Invalid saved expanded RF pool; refusing to renumber channels.')
            old_pool = full_pool
            pool = full_pool  # expansion survives lineup shrink and config changes
        entries = saved['entries']
        if not isinstance(entries, list):
            raise RuntimeError('Invalid saved layout entries.')
    used_slots, used_guides = set(), set()
    old_groups = collections.defaultdict(list)
    for e in entries:
        slot = (e['physical'], e['minor'])
        guide = e['guide']
        if (type(slot[0]) is not int or type(slot[1]) is not int or slot[0] not in old_pool or not 1 <= slot[1] <= MAX_MINOR
                or not isinstance(guide, str) or not guide or slot in used_slots or guide in used_guides
                or not isinstance(e['identity'], str) or not isinstance(e['url_hash'], str)):
            raise RuntimeError('Corrupt or conflicting saved layout; refusing to renumber channels.')
        used_slots.add(slot); used_guides.add(guide)
        old_groups[e['identity']].append(e)
    current_groups = collections.defaultdict(list)
    for i, ch in enumerate(channels):
        current_groups[_identity(ch)].append(i)
    assigned = {}
    # Exact stream hash first, then allow URL renewal only for a genuinely
    # unique metadata identity. Ambiguous variants never inherit another slot.
    for key, indices in current_groups.items():
        old = old_groups.get(key, [])
        by_url = collections.defaultdict(collections.deque)
        for e in old:
            by_url[e['url_hash']].append(e)
        for i in indices:
            queue = by_url[_url(channels[i])]
            if queue:
                assigned[i] = queue.popleft()
        if len(old) == len(indices) == 1 and indices[0] not in assigned:
            assigned[indices[0]] = old[0]
            old[0]['url_hash'] = _url(channels[indices[0]])
    # New slots spread across RFs without changing any existing slot.
    free_slots = ((p, m) for m in range(1, MAX_MINOR+1) for p in pool)
    def guide_for(ch, slot):
        return str(ch.tvg_chno or mapping.get(ch.name, '') or '{}.{}'.format(2+full_pool.index(slot[0]), slot[1]))
    new_count = 0
    for i, ch in enumerate(channels):
        if i in assigned:
            continue
        if not exists:
            slot = initial_slots[i]
            guide = guide_for(ch, slot)
            if slot in used_slots or guide in used_guides or slot[0] not in pool or not 1 <= slot[1] <= MAX_MINOR:
                raise RuntimeError('Initial lineup has duplicate guide/RF assignments or exceeds supported slot capacity.')
        else:
            explicit = ch.tvg_chno or mapping.get(ch.name, '')
            if explicit and str(explicit) in used_guides:
                raise RuntimeError('New channel requests an already reserved guide number; layout not changed.')
            for slot in free_slots:
                guide = guide_for(ch, slot)
                if slot not in used_slots and guide not in used_guides:
                    break
            else:
                raise RuntimeError('No free stable channel slots; layout not changed. Keep existing assignments and review capacity.')
        e = {'identity': _identity(ch), 'url_hash': _url(ch), 'physical': slot[0], 'minor': slot[1], 'guide': guide}
        entries.append(e); assigned[i] = e
        used_slots.add(slot); used_guides.add(guide); new_count += 1
    state = {'version': 2 if pool != base_pool else 1, 'plan': signature, 'entries': entries}
    if state['version'] == 2:
        state['pool'] = pool
    _atomic(path, state)
    logger.info('Stable ATSC layout V%s: %s active, %s new, %s reserved absent; path=%s', state['version'], len(assigned), new_count, len(entries)-len(assigned), path)
    return [(assigned[i]['physical'], assigned[i]['minor'], assigned[i]['guide']) for i in range(len(channels))]
