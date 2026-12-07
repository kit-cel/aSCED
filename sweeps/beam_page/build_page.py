#!/usr/bin/env python3
"""Build the "Beam Search Study" results page (index.html, next to this script).

Input (read-only): beam_results.json written by the beam_search worktree's inventory
(sweeps/plot_data/beam_results.json), plus result.json files read directly from RESULTS/beam_scan, RESULTS/ec_split,
RESULTS/beam_tc (stopping-rule sweep; points without result.json show as "running") and the README tables of
RESULTS/beam_earlystop. Every ratio, pooled curve, figure and verdict number on the page is computed here; the page
itself only renders (inline figures: DATA.figs, drawn by the same plotting code as the explorer).

Usage:  python3 build_page.py [path/to/beam_results.json]
"""
import collections
import html
import json
import math
import os
import sys
import time

SRC = (sys.argv[1] if len(sys.argv) > 1 else
       '/home/pj9034/aSCED/.claude/worktrees/beam_search/sweeps/plot_data/beam_results.json')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'index.html')

D = json.load(open(SRC))
POINTS = D['points']
REFS = D['references']
TEXT_ONLY = D['text_only_diagnostics']

E = html.escape

# ---------------------------------------------------------------- result dirs read directly (not in the inventory)
WT = '/home/pj9034/aSCED/.claude/worktrees/beam_search'
RES = os.path.join(WT, 'RESULTS')
MIN_FE = 200


def load_res(sub, name_glob):
    """result.json of the one RESULTS/<sub>/<dir> matching name_glob; returns (relative dir, dict)."""
    import glob
    hits = sorted(glob.glob(os.path.join(RES, sub, name_glob, 'result.json')))
    assert len(hits) == 1, (sub, name_glob, hits)
    with open(hits[0]) as fh:
        r = json.load(fh)
    return os.path.relpath(os.path.dirname(hits[0]), WT), r


# RESULTS/beam_scan (job 593562, lib 5bfd6e1): CCSDS tasks 0081-0104, added as ordinary run points (same fields as the
# inventory's beam_rules points) so they appear in the explorer. The 5G tasks 0001-0080 are only summarised in the
# "Next" list (not on the page yet).
SCAN_LIB = dict(lib_branch='feature/beam-split-rules', lib_commit='5bfd6e1', lib_epoch='B', venv='.venv-bsr',
                lib_evidence='sweeps/beamscan_array.sbatch uses .venv-bsr (lib feature/beam-split-rules @5bfd6e1); SLURM 593562')
SCAN_CODE = {'CCSDS128': 'CCSDS(128,64)', 'CCSDS256': 'CCSDS(256,128)'}
N_INVENTORY_POINTS = len(POINTS)
scan_ccsds_low = []
for task in range(81, 105):
    sdir, r = load_res('beam_scan', '%04d_CCSDS*' % task)
    cd = r['pcm']
    assert cd in SCAN_CODE and r['code'] == SCAN_CODE[cd], (sdir, r['code'])
    rec, bo = r['oracle_recorded_options'], r['beam_options']
    assert bo['split_policy'] == r['split_policy'] == rec['split_policy'] and r['forbidden_splits'] == 0, sdir
    cnt = r['split_counts_by_vn_type']
    tot = sum(cnt)
    p = {k: None for k in POINTS[0]}
    p.update(source_dir=sdir, row=task, tag=r['tag'], code=SCAN_CODE[cd], pcm='H', num_ad_blocks=None, n_ext=r['n'],
             k=r['k'], snr=r['snr'], beam_width=int(r['beam_width']), prune_timing=r['prune_timing'],
             score_policy=r['score_policy'], split_policy=r['split_policy'], split_percentile=None,
             split_top_k=int(r['split_top_k']), split_mask=bo['mask'], split_priority=None,
             beam_initial_iters=int(rec['beam_initial_iters']), first_prune_width=int(rec['first_prune_width']),
             split_counts_by_vn_type=dict(zip(('normal', 'state', 'ir'), cnt)),
             split_share_by_vn_type=dict(zip(('normal', 'state', 'ir'), [c / tot for c in cnt])),
             forbidden_splits=r['forbidden_splits'], target_converged=1, keep_alive=False, max_split_rounds=None,
             clamp_llr=30.0, hard_clamps=False, iters_per_round=int(rec['iters_per_round']), max_iterations=1000,
             warm_start=True, cn_update=r['cn_update'], norm_factor=r['norm_factor'], scheduling='flooding',
             early_stopping=True, eligible_vns='all', frame_error_scope="all n positions (Simulation_Env 'all')",
             oracle_trace=True, fer=r['fer'], errors=r['errors'], trials=r['trials'],
             effort=r['average_beam_search_effort'], latency=r['average_beam_search_latency'],
             wall_seconds=r['wall_seconds'], num_threads=r['num_threads'], target_errors=r['target_errors'],
             max_transmissions=r['max_transmissions'], slurm_job='593562', date=None,
             comparable_group='%s|H|msa0.75|ipr5' % cd, smoke=False, below_200_fe=r['errors'] < MIN_FE,
             duplicate_of=None, notes='beam-width scan (sweeps/beamscan_task_runner.py), CCSDS rows; read by build_page.py '
                                      'directly from result.json (not in beam_results.json)', **SCAN_LIB)
    assert r['cn_update'] == 'msa' and abs(r['norm_factor'] - 0.75) < 1e-12 and p['iters_per_round'] == 5, sdir
    p['date'] = time.strftime('%Y-%m-%d %H:%M', time.localtime(os.path.getmtime(os.path.join(WT, sdir, 'result.json'))))
    if r['errors'] < MIN_FE:
        scan_ccsds_low.append('%s (%d FE)' % (sdir, r['errors']))
    # same config as an inventory point (split_pct q=0 at one SNR): cross-link both ways, as the inventory does
    for q in POINTS[:N_INVENTORY_POINTS]:
        if (not q['smoke'] and q['code'] == p['code'] and q['snr'] == p['snr'] and q['beam_width'] == p['beam_width']
                and q['prune_timing'] == p['prune_timing'] and q['score_policy'] == p['score_policy']
                and not (q['split_percentile'] or 0) and p['split_policy'] == 'min_abs_llr'
                and q['first_prune_width'] == p['first_prune_width']):
            p['duplicate_of'] = (p['duplicate_of'] or []) + [q['source_dir']]
            q['duplicate_of'] = (q['duplicate_of'] or []) + [sdir]
    POINTS.append(p)
assert not scan_ccsds_low, scan_ccsds_low   # every CCSDS scan point has >= 200 FE (the page has no flag path for them)


def code_short(c):
    if c.startswith('5G'):
        return '5G'
    if c.startswith('CCSDS(128'):
        return 'CCSDS128'
    if c.startswith('CCSDS(256'):
        return 'CCSDS256'
    raise ValueError(c)


CODE_LABEL = {'5G': '5G BG2 Zc=11', 'CCSDS128': 'CCSDS(128,64)', 'CCSDS256': 'CCSDS(256,128)'}


def score_norm(s):
    return 'channel_llr' if s.startswith('channel_llr') else s


def q_norm(p):
    return float(p['split_percentile'] or 0.0)


def sweep_of(p):
    return p['source_dir'].split('/')[1]


CFG_FIELDS = ('pcm', 'num_ad_blocks', 'beam_width', 'prune_timing', 'split_top_k', 'target_converged',
              'keep_alive', 'max_split_rounds', 'clamp_llr', 'hard_clamps', 'iters_per_round', 'max_iterations',
              'warm_start', 'cn_update', 'norm_factor', 'scheduling')


def rule_norm(p):
    """split rule: max_unsat* as recorded; min_abs_llr and abs_llr_percentile are one family (q carries the rank)."""
    sp = p.get('split_policy') or 'min_abs_llr'
    return sp if sp.startswith('max_unsat') else 'min_abs_llr'


def cfg_key(p):
    return (code_short(p['code']),) + tuple(p[f] for f in CFG_FIELDS) + (score_norm(p['score_policy']), q_norm(p)) + (
        rule_norm(p), p['split_mask'], p['beam_initial_iters'], p['first_prune_width'])


def describe(p):
    """Short label: beam width plus every option that differs from the default config."""
    parts = ['bw%d' % p['beam_width']]
    if p['prune_timing'] != 'split_time':
        parts.append(p['prune_timing'])
    sc = score_norm(p['score_policy'])
    if sc != 'channel_llr':
        parts.append(sc)
    if p['keep_alive']:
        parts.append('keep-alive R=%d' % p['max_split_rounds'])
    elif p['target_converged'] != 1:
        parts.append('tc%d' % p['target_converged'])
    if p['max_iterations'] != 1000:
        parts.append('max_it %d' % p['max_iterations'])
    if p['clamp_llr'] != 30.0:
        parts.append('clamp 1e6')
    if p['split_top_k'] != 1:
        parts.append('stk%d' % p['split_top_k'])
    if q_norm(p) > 0:
        parts.append('q=%g' % q_norm(p))
    if rule_norm(p) != 'min_abs_llr':
        parts.append(rule_norm(p))
    if p['split_mask'] != 'all':
        parts.append('mask ' + p['split_mask'])
    if p['beam_initial_iters'] != p['iters_per_round']:
        parts.append('init%d' % p['beam_initial_iters'])
    if p['first_prune_width'] != p['beam_width']:
        parts.append('fpw%d' % p['first_prune_width'])
    if p['pcm'] == 'H' and code_short(p['code']) == '5G':
        parts.append('plain H')
    if p['num_ad_blocks'] not in (2, None):
        parts.append('nb%d' % p['num_ad_blocks'])
    if len(parts) == 1:
        parts.append('default')
    cs = code_short(p['code'])
    pre = '' if cs == '5G' else CODE_LABEL[cs] + ' '
    return pre + ' '.join(parts)


# ---------------------------------------------------------------- run curves
issues = []
curves = collections.OrderedDict()   # id -> curve dict
pt_index = {}
for i, p in enumerate(POINTS):
    pt_index[id(p)] = i
    cs = code_short(p['code'])
    sw = sweep_of(p)
    cid = '%s:%s:%s' % (sw, p['tag'], cs)
    c = curves.get(cid)
    if c is None:
        c = curves[cid] = dict(id=cid, kind='smoke' if p['smoke'] else 'run', sweep=sw, tag=p['tag'], code=cs,
                               pcm=p['pcm'], cg=p['comparable_group'], label=describe(p) + ' [' + sw + ']',
                               desc=describe(p), cfg=cfg_key(p), pts=[], epochs=set(), commits=set())
    if c['cfg'] != cfg_key(p):
        issues.append('config differs inside curve %s at %.1f dB' % (cid, p['snr']))
    if any(q['x'] == p['snr'] for q in c['pts']):
        issues.append('two points at %.1f dB in curve %s' % (p['snr'], cid))
    if p['fer'] is None or p['errors'] is None or p['trials'] is None:
        issues.append('missing fer/errors/trials: %s' % p['source_dir'])
        continue
    if abs(p['fer'] - p['errors'] / p['trials']) > 1e-9 * max(1.0, p['fer']):
        issues.append('fer != errors/trials: %s' % p['source_dir'])
    if (p['errors'] < 200) != bool(p['below_200_fe']):
        issues.append('below_200_fe flag inconsistent: %s' % p['source_dir'])
    c['pts'].append(dict(x=p['snr'], fer=p['fer'], fe=p['errors'], n=p['trials'], eff=p['effort'], lat=p['latency'],
                         pi=i))
    c['epochs'].add(p['lib_epoch'])
    c['commits'].add(p['lib_commit'])
for c in curves.values():
    c['pts'].sort(key=lambda q: q['x'])
    if len(c['commits']) > 1:
        issues.append('curve %s mixes lib commits %s (per point: %s)' % (
            c['id'], ', '.join(sorted(c['commits'])),
            ', '.join('%.1f dB %s' % (q['x'], POINTS[q['pi']]['lib_commit']) for q in c['pts'])))

# ---------------------------------------------------------------- pooled curves (identical config, >= 2 runs)
by_cfg = collections.defaultdict(list)
for c in curves.values():
    if c['kind'] == 'run':
        by_cfg[c['cfg']].append(c)
pool_of = {}
for key, members in by_cfg.items():
    if len(members) < 2:
        continue
    first = POINTS[members[0]['pts'][0]['pi']]
    pid = 'pool:' + members[0]['desc'] + ':' + members[0]['code'] + ':' + str(first['pcm']) + str(first['num_ad_blocks'])
    snrs = sorted({q['x'] for m in members for q in m['pts']})
    pts = []
    for s in snrs:
        ms = [q for m in members for q in m['pts'] if q['x'] == s]
        fe = sum(q['fe'] for q in ms)
        n = sum(q['n'] for q in ms)
        we = [(q['eff'], q['n']) for q in ms if q['eff'] is not None]
        eff = sum(a * b for a, b in we) / sum(b for a, b in we) if we else None
        wl = [(q['lat'], q['n']) for q in ms if q['lat'] is not None]
        lat = sum(a * b for a, b in wl) / sum(b for a, b in wl) if wl else None
        pts.append(dict(x=s, fer=fe / n, fe=fe, n=n, eff=eff, lat=lat, members=[q['pi'] for q in ms]))
    cgs = {m['cg'] for m in members}
    assert len(cgs) == 1, cgs
    curves[pid] = dict(id=pid, kind='pool', sweep='pooled', tag=pid, code=members[0]['code'], pcm=members[0]['pcm'],
                       cg=members[0]['cg'], label=members[0]['desc'] + ' (pooled, %d runs)' % len(members),
                       desc=members[0]['desc'], cfg=key, pts=pts,
                       epochs=set().union(*[m['epochs'] for m in members]),
                       commits=set().union(*[m['commits'] for m in members]),
                       runs=[m['id'] for m in members])
    for m in members:
        pool_of[m['id']] = pid

# ---------------------------------------------------------------- reference curves
REF_IDS = collections.OrderedDict()
ref_groups = collections.OrderedDict()
for r in REFS:
    ref_groups.setdefault((r['label'], code_short(r['code']), r['pcm']), []).append(r)


def ref_id(label, code, pcm):
    lab = label.lower()
    if code == '5G':
        if lab.startswith('ascbed'):
            pass
        if 'asced-48 (fixed_sequential, mpg16, tc6' in lab:
            return 'ref:asced48'
        if 'asced-48 (fixed_sequential, mpg16, tc1' in lab:
            return 'ref:asced48_tc1'
        if 'tcom paper run, full_parallel' in lab:
            return 'ref:asced48_paper'
        if lab.startswith('plain bp') and 'fresh' in lab:
            return 'ref:bp_fresh'
        if lab.startswith('plain bp'):
            return 'ref:bp_paper'
        if 'best ec' in lab and pcm == 'H':
            return 'ref:ec_best_H'
        if 'best ec' in lab:
            return 'ref:ec_best'
        if lab.startswith('ec r8 + gate'):
            return 'ref:ec_r8gate'
    slug = ''.join(ch if ch.isalnum() else '_' for ch in lab)[:40]
    return 'ref:%s:%s' % (code, slug)


SHORT_REF = {'ref:asced48': 'aSCED-48 (no BP first stage)', 'ref:asced48_tc1': 'aSCED-48 tc1 (no BP first stage)',
             'ref:asced48_paper': 'aSCED-48 (TCOM paper run)', 'ref:bp_fresh': 'plain BP, NMSA-32 (fresh)',
             'ref:bp_paper': 'plain BP, NMSA-32 (TCOM paper run)', 'ref:ec_best': 'best EC (H_ext)',
             'ref:ec_best_H': 'best EC (plain H)', 'ref:ec_r8gate': 'EC R8 + gate (H_ext)'}

for (label, code, pcm), rs in ref_groups.items():
    rid = ref_id(label, code, pcm)
    assert rid not in curves, rid
    pts = []
    for s in sorted({r['snr'] for r in rs}):
        ms = [r for r in rs if r['snr'] == s]
        if len(ms) == 1 or any(r['errors'] is None or r['trials'] is None for r in ms):
            if len(ms) > 1:
                issues.append('reference %s has %d unpoolable points at %.1f dB' % (label, len(ms), s))
            r = ms[0]
            pts.append(dict(x=s, fer=r['fer'], fe=r['errors'], n=r['trials'], eff=r['effort'], lat=r['latency'],
                            ref=[REFS.index(r)]))
        else:
            fe = sum(r['errors'] for r in ms)
            n = sum(r['trials'] for r in ms)
            we = [(r['effort'], r['trials']) for r in ms if r['effort'] is not None]
            eff = sum(a * b for a, b in we) / sum(b for a, b in we) if we else None
            pts.append(dict(x=s, fer=fe / n, fe=fe, n=n, eff=eff, lat=None, ref=[REFS.index(r) for r in ms]))
    curves[rid] = dict(id=rid, kind='ref', sweep='references', tag=rid, code=code, pcm=pcm, cg=None,
                       label=SHORT_REF.get(rid, label), desc=label, cfg=None, pts=pts, epochs=set(), commits=set())
    REF_IDS[rid] = label


def C(sweep, tag, code='5G'):
    cid = '%s:%s:%s' % (sweep, tag, code)
    assert cid in curves, cid
    return cid


def POOL(sweep, tag, code='5G'):
    return pool_of[C(sweep, tag, code)]


def pt(cid, snr):
    for q in curves[cid]['pts']:
        if abs(q['x'] - snr) < 1e-9:
            return q
    return None


def ratio(v, b, snr):
    a, c = pt(v, snr), pt(b, snr)
    if a is None or c is None:
        return None
    r = a['fer'] / c['fer']
    s = r * math.sqrt(1.0 / a['fe'] + 1.0 / c['fe']) if a['fe'] and c['fe'] else None
    er = a['eff'] / c['eff'] if a['eff'] is not None and c['eff'] else None
    return dict(r=r, s=s, er=er, fev=a['fe'], feb=c['fe'], lowv=bool(a['fe'] is not None and a['fe'] < 200),
                lowb=bool(c['fe'] is not None and c['fe'] < 200))


# ---------------------------------------------------------------- number formatting (Python side)
def f2(x):
    return '%.2f' % x


def fx(x):
    """ratio as '×0.41'"""
    return '×%.2f' % x


def fe_(x):
    m, e = ('%.2e' % x).split('e')
    return '%s×10<sup>%d</sup>' % (m, int(e))


def fer_txt(x):
    return '%.3g' % x if x >= 1e-2 else '%.2e' % x


def eff_txt(x):
    if x is None:
        return '–'
    return '%.0f' % x if x >= 100 else ('%.1f' % x if x >= 10 else '%.2f' % x)


def er_txt(x):
    if x is None:
        return '–'
    return '%.2f' % x if x < 10 else '%.0f' % x


def R(v, b, snr):
    r = ratio(v, b, snr)
    assert r is not None, (v, b, snr)
    return r


def rs(v, b, snr):
    r = R(v, b, snr)
    return '%s±%.2f' % (fx(r['r']), r['s'])


def times_lower(v, b, snr):
    return '%.1f×' % (1.0 / R(v, b, snr)['r'])


def rng(v, b, snrs, key='r'):
    vals = [R(v, b, s)[key] for s in snrs]
    return min(vals), max(vals)


def rng_txt(v, b, snrs, key='r'):
    lo, hi = rng(v, b, snrs, key)
    if key == 'er':
        return '%s–%s' % (er_txt(lo), er_txt(hi))
    return '%s–%s' % (f2(lo), f2(hi))


# ---------------------------------------------------------------- measured aSCED with a plain-BP first stage (effort)
# Read-only from the hungry-benz-b765c0 worktree: RESULTS/soft_asced_gated/{5g/asced48_b0, ccsds/asced31_b0}/snr<X>.json.
# First stage = NMS 0.75 flooding, 32 iterations (its iterations are included). Each run stops after 5024 frames have
# passed the 8-iteration gate, so the effort is measured but the FER is not (far fewer than 200 frame errors).
#   BP-fail gate: ensemble only when BP fails after 32 it -> mean_bp_iters + ens_effort_bpfail / frames
#   8-it gate (EC's rule): ensemble when BP fails or needs > 8 it -> gated_cost = (bp_effort + ens_effort) / frames
import glob
GATED_ROOT = '/home/pj9034/aSCED/.claude/worktrees/hungry-benz-b765c0'
GATED_DIR = os.path.join(GATED_ROOT, 'RESULTS', 'soft_asced_gated')
GATES = ('bpfail', 'it8')


def load_gated(sub, scheme):
    out = {}
    for f in sorted(glob.glob(os.path.join(GATED_DIR, sub, 'snr*.json'))):
        with open(f) as fh:
            r = json.load(fh)
        assert r['scheme'] == scheme and r['bias'] == 0.0 and r['gate'] == 8.0, f
        assert abs(r['bp_effort'] / r['frames'] - r['mean_bp_iters']) < 1e-9, f
        assert abs((r['bp_effort'] + r['ens_effort']) / r['frames'] - r['gated_cost']) < 1e-6, f
        # bp_fail = frames where BP did not return the transmitted codeword (incl. quick_wrong, which are not gated)
        assert r['gated'] == r['bp_fail'] - r['quick_wrong'] + r['slow_bp_ok'] and r['ens_effort_bpfail'] <= r['ens_effort'], f
        out[round(r['snr_db'], 1)] = dict(
            src=os.path.relpath(f, GATED_ROOT), frames=r['frames'], gated=r['gated'], bp_fail=r['bp_fail'],
            mbp=r['mean_bp_iters'], qw=r['quick_wrong'], ens_wrong=r['ens_wrong'],
            bpfail=r['mean_bp_iters'] + r['ens_effort_bpfail'] / r['frames'], it8=r['gated_cost'],
            cond=r['ens_effort_bpfail'] / (r['bp_fail'] - r['quick_wrong']), pfail=r['bp_fail'] / r['frames'])
    return out


GW = {'5G': load_gated('5g/asced48_b0', 'asced48'), 'CCSDS256': load_gated('ccsds/asced31_b0', 'asced31')}
assert sorted(GW['5G']) == [1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5] and sorted(GW['CCSDS256']) == [2.0, 2.5, 3.0, 3.5, 4.0, 4.5]
for cd_, gate_, want in (('5G', 'bpfail', (36.8, 11.4, 5.1, 3.6)), ('5G', 'it8', (160.4, 56.5, 16.9, 5.9)),
                         ('CCSDS256', 'bpfail', (25.5, 6.5, 3.0, 2.3)), ('CCSDS256', 'it8', (64.5, 16.4, 4.5, 2.4))):
    for s_, w_ in zip((3.0, 3.5, 4.0, 4.5), want):   # the numbers quoted by the requesting session (1 decimal)
        assert abs(GW[cd_][s_][gate_] - w_) < 0.051, (cd_, gate_, s_, GW[cd_][s_][gate_])
GATED = {}   # (code, gate) -> curve id
G_NAME = {'5G': 'aSCED-48', 'CCSDS256': 'aSCED-31'}
G_LAB = {'bpfail': 'BP-fail gate', 'it8': '8-it gate'}
G_RULE = {'bpfail': 'ensemble only when plain BP fails after 32 iterations',
          'it8': 'ensemble when plain BP fails or needs more than 8 iterations (the gate EC uses)'}
for cd_ in GW:
    for gate_ in GATES:
        gid = 'gated:%s:%s' % (cd_, gate_)
        pts = []
        for s_, g in sorted(GW[cd_].items()):
            fer_ = None
            if cd_ == '5G':   # FER drawn at the ungated own-sim aSCED-48 value (the gated runs have no FER to 200 FE)
                a_ = pt('ref:asced48', s_)
                if a_ is None:
                    continue
                fer_ = a_['fer']
            pts.append(dict(x=s_, fer=fer_, fe=None, n=None, eff=g[gate_], lat=None, src=g['src'], info=(
                '%s frames, %d of them gated by the 8-iteration rule, %d BP failures; plain-BP stage %.2f it/frame; '
                'ensemble %.0f it per BP-failure frame; BP converged to a wrong codeword in %d frames (counted under the '
                '8-it gate). %s' % ('{:,}'.format(g['frames']), g['gated'], g['bp_fail'], g['mbp'], g['cond'], g['qw'],
                                    'FER drawn = ungated aSCED-48 (own simulator, pooled) at this SNR; the gated run '
                                    'does not measure FER to 200 frame errors.' if cd_ == '5G' else
                                    'Effort only: the gated run does not measure FER to 200 frame errors.'))))
        curves[gid] = dict(
            id=gid, kind='gated', sweep='references', tag=gid, code=cd_, pcm='H', cg=None,
            label='%s, %s (measured)' % (G_NAME[cd_], G_LAB[gate_]),
            desc='%s with a plain-BP first stage (NMS 0.75 flooding, 32 iterations, included in the effort): %s. '
                 'Measured effort; Simulation_Env with FullParallel ML selection (a different simulator from the own-sim '
                 'aSCED-48 reference; FER agrees). hungry-benz-b765c0 RESULTS/soft_asced_gated/%s.' % (
                     G_NAME[cd_], G_RULE[gate_], '5g/asced48_b0' if cd_ == '5G' else 'ccsds/asced31_b0 (CCSDS(256,128))'),
            cfg=None, pts=pts, epochs=set(), commits=set())
        GATED[cd_, gate_] = gid
GB, G8 = GATED['5G', 'bpfail'], GATED['5G', 'it8']


def gq(cd, s):
    return GW[cd][round(s, 1)]


# ---------------------------------------------------------------- key curve ids
P16 = POOL('oracle', 'bw16')
P32 = POOL('beam_search_ir_vn_waterfall', 'beam32_generous')
P16TC6 = POOL('diversity', 'sc_channel_llr_clamp30_tc6')
P16M32 = POOL('phase3', 'mpg_beam16_max32_tc1')
OR16 = C('oracle', 'bw16')
OR64 = C('oracle', 'bw64')
BW48 = C('beam_search_ir_vn_waterfall', 'beam48_generous')
BW48M32 = C('beam_search_ir_vn_waterfall', 'beam48_capped32')
BW32M32 = C('beam_search_ir_vn_waterfall', 'beam32_capped32')
AC = {(s, w): C('oracle_prune_timing', 'ac_%s_bw%d' % (s, w)) for s in ('chllr', 'totllr', 'unsat') for w in (16, 64)}
NOIR_H = C('noir', 'H_beam_bw16')
NOIR_HEXT = C('noir', 'Hext_beam_bw16')
ASCED = 'ref:asced48'
EC = 'ref:ec_best'
BP = 'ref:bp_fresh'
for k in (P16, P32, P16TC6, P16M32):
    pass
assert len(curves[P16]['runs']) == 7, curves[P16]['runs']   # 6 earlier runs + RESULTS/beam_rules Hext_bw16_std_minllr_all
assert len(curves[P32]['runs']) == 3, curves[P32]['runs']
assert len(curves[P16TC6]['runs']) == 3, curves[P16TC6]['runs']

# nicer labels for the curves the text talks about
curves[P16]['label'] = 'bw16 default (pooled, %d runs)' % len(curves[P16]['runs'])
curves[P32]['label'] = 'bw32 default (pooled, 3 runs)'
curves[P16TC6]['label'] = 'bw16 tc6 (pooled, 3 runs)'
curves[P16M32]['label'] = 'bw16 max_it 32 (pooled, 2 runs)'
curves[OR16]['label'] = 'bw16 split_time [oracle run]'
curves[OR64]['label'] = 'bw64 split_time [oracle run]'
for (s, w), cid in AC.items():
    curves[cid]['label'] = 'bw%d after_chunk %s' % (w, {'chllr': 'channel_llr', 'totllr': 'total_llr',
                                                        'unsat': 'unsat_checks'}[s])
curves[NOIR_H]['label'] = 'bw16 plain H [noir]'
curves[NOIR_HEXT]['label'] = 'bw16 H_ext [noir, same job]'

# ---------------------------------------------------------------- dimensions for the explorer + sections
DIMS = []


def dim(id_, title, curve_ids, pairs, verdict, note='', baselines=None, param=None, view='snr', cross=False,
        code='5G', refs=True, sub='', styles=None, card=None, also=None, param_only=None, ref_ids=None):
    """verdict=None: no card of its own (another dim's card links to it via also=[(dim id, button text)])."""
    for v, b in pairs:
        assert v in curves and b in curves, (v, b)
    bl = baselines if baselines is not None else sorted({b for _, b in pairs}, key=curve_ids.index)
    snrs = sorted({q['x'] for cid in curve_ids for q in curves[cid]['pts']})
    rows = []
    for v, b in pairs:
        cells = {}
        for s in snrs:
            r = ratio(v, b, s)
            if r is not None:
                cells['%.1f' % s] = r
        rows.append(dict(v=v, b=b, cells=cells))
    used = {k for row in rows for k in row['cells']}
    groups = sorted({curves[c]['cg'] for c in curve_ids})
    if len(groups) > 1 and not cross:
        issues.append('dimension %s mixes comparable groups without the cross flag: %s' % (id_, groups))
    params = {}
    if param:
        for cid in curve_ids:
            p0 = POINTS[(curves[cid]['pts'][0].get('pi') if 'pi' in curves[cid]['pts'][0]
                         else curves[cid]['pts'][0]['members'][0])]
            params[cid] = q_norm(p0) if param == 'split_percentile' else p0[param]
    DIMS.append(dict(id=id_, title=title, curves=curve_ids, baselines=bl, rows=rows, snrs=['%.1f' % s for s in snrs if '%.1f' % s in used],
                     verdict=verdict, note=note, param=param, params=params, view=view, cross=cross, code=code,
                     refs=refs, groups=groups, sub=sub, paramOnly=(code != '5G') if param_only is None else param_only,
                     styles=styles or {}, card=card or title, also=also or [], refIds=ref_ids))


# 1 beam width
s3 = (3.0, 3.5, 4.0)
dim('width', 'Beam width', [P16, P32, BW48, OR64, OR16],
    [(P32, P16), (BW48, P16), (OR64, P16), (OR64, OR16)],
    sub='split_time, channel_llr, tc1, max_it 1000, H_ext nb2',
    verdict=(
        'A wider beam helps at every SNR, and the gain grows with SNR. bw32 (pooled, 3 runs) is at %s of the pooled '
        'bw16 FER from 2.0 to 4.0 dB (%s at 4.0 dB) for eff×%s. bw64 (one run, RESULTS/oracle) is at %s, %s and %s '
        'of pooled bw16 at 3.0, 3.5 and 4.0 dB for eff×%s; against bw16 from the same oracle job it is at %s, %s and %s. '
        'bw48 exists only in the epoch-A waterfall (%s at 4.0 dB), which has no effort counter. At bw64 the split_time '
        'beam is still %s above aSCED-48 at 4.0 dB.') % (
        rng_txt(P32, P16, (2.0, 2.5, 3.0, 3.5, 4.0)), rs(P32, P16, 4.0),
        rng_txt(P32, P16, (2.0, 2.5, 3.0, 3.5, 4.0), 'er'),
        rs(OR64, P16, 3.0), rs(OR64, P16, 3.5), rs(OR64, P16, 4.0), rng_txt(OR64, P16, s3, 'er'),
        fx(R(OR64, OR16, 3.0)['r']), fx(R(OR64, OR16, 3.5)['r']), fx(R(OR64, OR16, 4.0)['r']),
        rs(BW48, P16, 4.0), '%.1f×' % R(OR64, ASCED, 4.0)['r']),
    note='bw48 has no effort data (lib 4636e7b did not count it). The text-only bw256 diagnostic (tc6, about 1000 '
         'trials, no files) is listed in the diagnostics table.')

# 2 prune timing x score, bw16
dim('prune16', 'Prune timing × score, bw16',
    [OR16, P16, P32, AC['chllr', 16], AC['totllr', 16], AC['unsat', 16]],
    [(AC['chllr', 16], OR16), (AC['totllr', 16], OR16), (AC['unsat', 16], OR16),
     (AC['chllr', 16], P16), (AC['totllr', 16], P16), (AC['unsat', 16], P16), (AC['unsat', 16], P32)],
    baselines=[OR16, P16, P32],
    sub='tc1, max_it 1000, H_ext nb2; after_chunk runs from RESULTS/oracle_prune_timing (lib 97a2dd8), split_time from RESULTS/oracle (lib 5e84be4) and the pooled runs',
    verdict=(
        'after_chunk + unsat_checks is the best bw16 beam variant we have. It cuts FER to %s (2.5 dB), %s (3.0), '
        '%s (3.5) and %s (4.0) of the split_time oracle run, at eff×%s. The oracle bw16 run is a low outlier at '
        '3.5 dB (%s vs the pooled %s), so the gain looks smaller against it: at 3.5 dB the ratio is %s (%s lower FER) '
        'against the oracle run and %s (%s lower) against the pooled %d-run curve. At 4.0 dB the two agree: %s vs %s. '
        'after_chunk with channel_llr gives %s of the pooled curve at eff×%s. Scoring by total_llr after the chunk is '
        'worse than channel_llr from the same job (%s). after_chunk briefly runs up to 2×bw paths per chunk, so bw16 '
        'after_chunk is closer to bw32 split_time in paths per round; against pooled bw32 the unsat_checks variant '
        'is still at %s.') % (
        fx(R(AC['unsat', 16], OR16, 2.5)['r']), fx(R(AC['unsat', 16], OR16, 3.0)['r']),
        fx(R(AC['unsat', 16], OR16, 3.5)['r']), fx(R(AC['unsat', 16], OR16, 4.0)['r']),
        rng_txt(AC['unsat', 16], OR16, (2.5, 3.0, 3.5, 4.0), 'er'),
        fer_txt(pt(OR16, 3.5)['fer']), fer_txt(pt(P16, 3.5)['fer']),
        rs(AC['unsat', 16], OR16, 3.5), times_lower(AC['unsat', 16], OR16, 3.5),
        rs(AC['unsat', 16], P16, 3.5), times_lower(AC['unsat', 16], P16, 3.5), len(curves[P16]['runs']),
        rs(AC['unsat', 16], OR16, 4.0), rs(AC['unsat', 16], P16, 4.0),
        rng_txt(AC['chllr', 16], P16, (2.5, 3.0, 3.5, 4.0)), rng_txt(AC['chllr', 16], P16, (2.5, 3.0, 3.5, 4.0), 'er'),
        rng_txt(AC['totllr', 16], AC['chllr', 16], (2.5, 3.0, 3.5, 4.0)),
        rng_txt(AC['unsat', 16], P32, (2.5, 3.0, 3.5, 4.0))),
    note='Same code, PCM and runner (sweeps/oracle_task_runner.py); the lib differs by one commit (97a2dd8 adds '
         'after_chunk and unsat_checks; split_time is documented bit-identical). Rows are given against the oracle '
         'run and against the pooled curve.')

# 3 prune timing x score, bw64
dim('prune64', 'Prune timing × score, bw64',
    [OR64, AC['chllr', 64], AC['totllr', 64], AC['unsat', 64], AC['unsat', 16]],
    [(AC['chllr', 64], OR64), (AC['totllr', 64], OR64), (AC['unsat', 64], OR64), (AC['unsat', 64], AC['unsat', 16]),
     (AC['chllr', 64], AC['chllr', 16]), (AC['totllr', 64], AC['totllr', 16])],
    baselines=[OR64, AC['unsat', 16]],
    sub='tc1, max_it 1000, H_ext nb2; one run per config (no pooled bw64 curve exists)',
    verdict=(
        'At bw64 the picture repeats. after_chunk + unsat_checks is at %s of the bw64 split_time run from 2.5 to '
        '4.0 dB at eff×%s, and it is the lowest-FER beam point we have at every SNR it was run at. Going from bw16 to '
        'bw64 within after_chunk + unsat_checks gives %s for nearly the same effort from 3.0 dB up (eff×%s). Its 4.0 dB '
        'point has %d frame errors, the fewest of this sweep. There is no second bw64 split_time run, so the '
        'baseline-outlier check of the bw16 case cannot be repeated here.') % (
        rng_txt(AC['unsat', 64], OR64, (2.5, 3.0, 3.5, 4.0)), rng_txt(AC['unsat', 64], OR64, (2.5, 3.0, 3.5, 4.0), 'er'),
        rng_txt(AC['unsat', 64], AC['unsat', 16], (2.5, 3.0, 3.5, 4.0)),
        rng_txt(AC['unsat', 64], AC['unsat', 16], (3.0, 3.5, 4.0), 'er'), pt(AC['unsat', 64], 4.0)['fe']),
    note='All curves from RESULTS/oracle (split_time) and RESULTS/oracle_prune_timing (after_chunk), same runner.')

# 4 score at split_time (tc6)
SCC30, SCC1e6 = C('diversity', 'sc_channel_llr_clamp30_tc6'), C('diversity', 'sc_channel_llr_clamp1e+06_tc6')
SCT30, SCT1e6 = C('diversity', 'sc_total_llr_clamp30_tc6'), C('diversity', 'sc_total_llr_clamp1e+06_tc6')
dim('score', 'Score policy at split_time (tc6)', [SCC30, SCT30, SCC1e6, SCT1e6],
    [(SCT30, SCC30), (SCT1e6, SCC1e6)],
    sub='bw16, tc6, max_it 1000, same job (RESULTS/diversity, lib 719d4fb)',
    verdict=(
        'Scoring the children at split time by total_llr is much worse than channel_llr: %s at 3.0 dB and %s at '
        '4.0 dB with clamp 30, and %s at 4.0 dB with clamp 1e6. unsat_checks was never run at split_time.') % (
        rs(SCT30, SCC30, 3.0), rs(SCT30, SCC30, 4.0), rs(SCT1e6, SCC1e6, 4.0)),
    note='The earlier total_llr numbers from before the lineage fix (719d4fb) are invalid; they are in the '
         'diagnostics table only.')

# 5 max iterations
M32TC6 = C('phase3', 'mpg_beam16_max32_tc6')
dim('maxit', 'Iteration budget (max_iterations 32 vs 1000)',
    [P16, P16M32, P32, BW32M32, BW48, BW48M32, P16TC6, M32TC6],
    [(P16M32, P16), (BW32M32, P32), (BW48M32, BW48), (M32TC6, P16TC6)],
    sub='split_time, channel_llr; max_iterations is the total BP depth per path',
    verdict=(
        'Capping the depth at 32 iterations costs nothing at low SNR and a little at high SNR: bw16 max_it 32 is at '
        '%s, %s and %s of max_it 1000 at 2.0, 3.0 and 4.0 dB, for eff×%s, %s and %s. With wider beams the cap hurts '
        'more at 4.0 dB (bw32 %s, bw48 %s; epoch-A waterfall runs, one each).') % (
        rs(P16M32, P16, 2.0), rs(P16M32, P16, 3.0), rs(P16M32, P16, 4.0),
        er_txt(R(P16M32, P16, 2.0)['er']), er_txt(R(P16M32, P16, 3.0)['er']), er_txt(R(P16M32, P16, 4.0)['er']),
        rs(BW32M32, P32, 4.0), rs(BW48M32, BW48, 4.0)),
    note='The max_it 32 waterfall curves (bw32, bw48) have no effort counter.')

# 6 target_converged
TC6_RUNS = [C('phase3', 'mpg_beam16_max1000_tc6'), C('phase3', 'quad_bw16_stk1_tc6'), SCC30]
B32TC6 = C('phase3', 'quad_bw32_stk1_tc6')
STK2 = {(w, t): C('phase3', 'quad_bw%d_stk2_tc%d' % (w, t)) for w in (16, 32) for t in (1, 6)}
P16M32_tc1 = P16M32
dim('tc', 'target_converged (1 vs 6)',
    [P16, P16TC6] + TC6_RUNS + [P32, B32TC6, P16M32, M32TC6, STK2[16, 1], STK2[16, 6]],
    [(P16TC6, P16)] + [(c, P16) for c in TC6_RUNS] + [(B32TC6, P32), (M32TC6, P16M32), (STK2[16, 6], STK2[16, 1]),
                                                     (STK2[32, 6], STK2[32, 1])],
    baselines=[P16, P32, P16M32, STK2[16, 1]],
    sub='stop after tc frozen (converged) paths and return the lowest-score one',
    verdict=(
        'Waiting for 6 converged paths instead of 1 buys almost nothing. Pooled over 3 runs, tc6 is at %s, %s and '
        '%s of tc1 at 3.0, 3.5 and 4.0 dB while the effort grows eff×%s, %s and %s. The only significant gain is at '
        '4.0 dB, where the three runs give %s, %s and %s (phase3 mpg, phase3 quad, diversity).') % (
        rs(P16TC6, P16, 3.0), rs(P16TC6, P16, 3.5), rs(P16TC6, P16, 4.0),
        er_txt(R(P16TC6, P16, 3.0)['er']), er_txt(R(P16TC6, P16, 3.5)['er']), er_txt(R(P16TC6, P16, 4.0)['er']),
        fx(R(TC6_RUNS[0], P16, 4.0)['r']), fx(R(TC6_RUNS[1], P16, 4.0)['r']), fx(R(TC6_RUNS[2], P16, 4.0)['r'])),
    note='stk2 rows compare tc6 with tc1 inside the quad-split job. The text-only bw16/64/256 tc6 diagnostic is in '
         'the diagnostics table.')

# 7 keep-alive
KA = {r: C('diversity', 'ka_rounds%d_clamp30' % r) for r in (3, 5, 10, 20, 40)}
dim('keepalive', 'Keep-alive after convergence (max_split_rounds R)',
    [P16, P16TC6] + [KA[r] for r in (3, 5, 10, 20, 40)],
    [(KA[r], P16) for r in (3, 5, 10, 20, 40)] + [(KA[10], P16TC6)],
    baselines=[P16, P16TC6], param=None,
    sub='bw16, channel_llr, split_time, clamp 30 (RESULTS/diversity, lib 719d4fb); no keep-alive-off control in that job',
    verdict=(
        'Keep-alive keeps converged paths in the beam and stops after R split rounds. Short budgets lose FER: R=3 is '
        '%s of the pooled tc1 curve at 4.0 dB and R=5 is %s. From R=10 on the FER is back at the tc1 level (R=10: %s, '
        '%s, %s at 3.0, 3.5, 4.0 dB) while the effort is eff×%s, %s and %s, since the decoder no longer stops at the first converged path. '
        'The baseline comes from other jobs (pooled tc1), since the keep-alive job had no keep-alive-off control.') % (
        rs(KA[3], P16, 4.0), rs(KA[5], P16, 4.0), fx(R(KA[10], P16, 3.0)['r']), fx(R(KA[10], P16, 3.5)['r']),
        fx(R(KA[10], P16, 4.0)['r']), er_txt(R(KA[10], P16, 3.0)['er']), er_txt(R(KA[10], P16, 3.5)['er']),
        er_txt(R(KA[10], P16, 4.0)['er'])))

# 8 clamp
KA5H, KA20H = C('diversity', 'ka_rounds5_clamp1e+06'), C('diversity', 'ka_rounds20_clamp1e+06')
dim('clamp', 'Clamp strength (clamp_llr 30 vs 1e6)', [SCC30, SCC1e6, SCT30, SCT1e6, KA[5], KA5H, KA[20], KA20H],
    [(SCC1e6, SCC30), (SCT1e6, SCT30), (KA5H, KA[5]), (KA20H, KA[20])],
    sub='all in one job (RESULTS/diversity, lib 719d4fb); 1e6 is not a truly hard clamp under min-sum',
    verdict=(
        'A stronger clamp does not help the useful configurations. With channel_llr at tc6, clamp 1e6 is at %s at '
        '3.0 dB and %s at 4.0 dB. With keep-alive R=5 it ties (%s at 4.0 dB). It only helps total_llr at split '
        'time (%s at 4.0 dB), which stays far worse than channel_llr either way. Under min-sum a 1e6 clamp is '
        'still not a hard clamp, since min-sum is scale invariant.') % (
        rs(SCC1e6, SCC30, 3.0), rs(SCC1e6, SCC30, 4.0), rs(KA5H, KA[5], 4.0), rs(SCT1e6, SCT30, 4.0)))

# 9 split_top_k
STK1 = {(16, 1): C('phase3', 'quad_bw16_stk1_tc1'), (16, 6): C('phase3', 'quad_bw16_stk1_tc6'),
        (32, 1): C('phase3', 'quad_bw32_stk1_tc1'), (32, 6): C('phase3', 'quad_bw32_stk1_tc6')}
dim('stk', 'Quad split (split_top_k 2 vs 1)', [STK1[k] for k in sorted(STK1)] + [STK2[k] for k in sorted(STK2)],
    [(STK2[k], STK1[k]) for k in sorted(STK1)],
    sub='split on the 2 lowest-|L| VNs at once (4 children); same phase3 job for each pair (lib 95a687a)',
    verdict=(
        'Splitting on two VNs at once is worse everywhere, and more so at high SNR: bw16 tc1 is at %s at 2.0 dB and '
        '%s at 4.0 dB for eff×%s at 4.0 dB. bw32 tc1 reaches %s at 4.0 dB, and the tc6 pairs show the same '
        'trend.') % (
        rs(STK2[16, 1], STK1[16, 1], 2.0), rs(STK2[16, 1], STK1[16, 1], 4.0), er_txt(R(STK2[16, 1], STK1[16, 1], 4.0)['er']),
        rs(STK2[32, 1], STK1[32, 1], 4.0)))

# 10 num_ad_blocks (cross group)
NB = {n: C('phase3', 'numblocks_%d' % n) for n in range(1, 11)}
nb_curves = [P32] + [NB[n] for n in range(1, 11) if n != 2]
dim('nb', 'Number of IR blocks (num_ad_blocks)', nb_curves, [(NB[n], P32) for n in range(1, 11) if n != 2],
    param='num_ad_blocks', view='param', cross=True,
    sub='bw32, tc1, max_it 1000 (RESULTS/phase3); each nb is a different decoder PCM, so each is its own comparable group',
    verdict=(
        'More IR blocks do not help. nb1 is slightly better than nb2 from 3.0 dB up (%s at 3.5 dB, eff×%s). nb3 to nb10 '
        'are flat to slightly worse: their ratios to nb2 lie in %s over 2.0 to 4.0 dB. Every nb is a different PCM, so these curves cross '
        'comparable groups on purpose; the transmitted code (n=132) is the same for all of them.') % (
        rs(NB[1], P32, 3.5), er_txt(R(NB[1], P32, 3.5)['er']),
        '%.2f–%.2f' % (min(R(NB[n], P32, s)['r'] for n in range(3, 11) for s in (2.0, 2.5, 3.0, 3.5, 4.0)),
                       max(R(NB[n], P32, s)['r'] for n in range(3, 11) for s in (2.0, 2.5, 3.0, 3.5, 4.0)))),
    note='Cross-group comparison (marked): H_ext with nb blocks of IR VNs vs nb2. nb7–9 and nb10 at 2.0 dB ran on '
         'lib a2c7aec (epoch B), the rest on 95a687a (epoch A).')

# 11 IR VNs (H vs H_ext; cross group)
dim('ir', 'IR VNs at all (plain H vs H_ext)', [NOIR_HEXT, P16, NOIR_H], [(NOIR_H, NOIR_HEXT), (NOIR_H, P16)],
    cross=True, sub='bw16 defaults; RESULTS/noir (job 589072, lib 03f759c); plain H = 88×154, H_ext = 110×176',
    verdict=(
        'Beam search is better on plain H than on H_ext: %s, %s, %s and %s of H_ext from the same job at 3.0, 3.5, '
        '4.0 and 4.5 dB, with less effort (eff×%s). On H the split candidates are the 154 VNs including the 22 '
        'punctured state VNs; on H_ext the 22 degree-1 IR VNs are candidates too. Plain H was run only at bw16 '
        'with the default config.') % (
        rs(NOIR_H, NOIR_HEXT, 3.0), rs(NOIR_H, NOIR_HEXT, 3.5), rs(NOIR_H, NOIR_HEXT, 4.0), rs(NOIR_H, NOIR_HEXT, 4.5),
        rng_txt(NOIR_H, NOIR_HEXT, (3.0, 3.5, 4.0, 4.5), 'er')),
    note='Cross-group comparison (marked): different PCMs for the same transmitted code. The frame error on H is '
         'counted over 154 positions, on H_ext over 176.')

# 12 split percentile (5G)
QS = (0.0, 0.01, 0.02, 0.05, 0.075, 0.1, 0.2)
PCT = {q: C('split_pct', 'beam_bw16_q%g' % q) for q in QS}
dim('pct', 'Split percentile q (5G)', [PCT[q] for q in QS], [(PCT[q], PCT[0.0]) for q in QS[1:]],
    param='split_percentile', view='param',
    sub='bw16 defaults; split on the VN at rank q·(N−1) of the eligible VNs sorted by |L| (q=0 = min |L|); RESULTS/split_pct, lib 55185f3',
    verdict=(
        'On the 5G code the split rank does not matter up to q=0.2: all ratios to q=0 lie in %s at 3.5 dB and %s '
        'at 4.0 dB, within about 1σ of 1. The smallest |L| stays the right default.') % (
        '%.2f–%.2f' % (min(R(PCT[q], PCT[0.0], 3.5)['r'] for q in QS[1:]), max(R(PCT[q], PCT[0.0], 3.5)['r'] for q in QS[1:])),
        '%.2f–%.2f' % (min(R(PCT[q], PCT[0.0], 4.0)['r'] for q in QS[1:]), max(R(PCT[q], PCT[0.0], 4.0)['r'] for q in QS[1:]))))

# 13 split percentile (CCSDS)
PCTC = {(cd, q): C('split_pct', 'beam_bw16_q%g' % q, cd) for cd in ('CCSDS256', 'CCSDS128') for q in QS}
dim('pct_ccsds', 'Split percentile q (CCSDS)', [PCTC['CCSDS256', q] for q in QS] + [PCTC['CCSDS128', q] for q in QS],
    [(PCTC[cd, q], PCTC[cd, 0.0]) for cd in ('CCSDS256', 'CCSDS128') for q in QS[1:]],
    param='split_percentile', view='param', cross=True, code='CCSDS', refs=False,
    sub='bw16, MSA 0.75; one SNR per code: (256,128) at 3.5 dB, (128,64) at 4.0 dB',
    verdict=(
        'On both CCSDS codes larger q is worse: q=0.2 is at %s on (256,128) and %s on (128,64); q ≤ 0.05 ties with '
        'q=0. Each code is compared only with its own q=0 run.') % (
        rs(PCTC['CCSDS256', 0.2], PCTC['CCSDS256', 0.0], 3.5), rs(PCTC['CCSDS128', 0.2], PCTC['CCSDS128', 0.0], 4.0)),
    note='Two codes in one plot (two comparable groups, marked); every ratio is within one code.')

# 13b CCSDS beam scan over SNR (RESULTS/beam_scan CCSDS rows, job 593562); no card of its own, the CCSDS section links here
CCODES = ('CCSDS256', 'CCSDS128')
CS_SNRS = {'CCSDS256': (2.5, 3.0, 3.5, 4.0), 'CCSDS128': (3.0, 3.5, 4.0, 4.5)}
SCANV = ('std16', 'acu16', 'acu64')
SCAN_TAG = {'std16': 'bw16_std_minllr', 'acu16': 'bw16_acu_maxunsat', 'acu64': 'bw64_acu_maxunsat_fpw256'}
SCAN_LAB = {'std16': 'std · min |L| · bw16', 'acu16': 'acu · max_unsat · bw16', 'acu64': 'acu · max_unsat · bw64 fpw256'}
SCAN = {}
for cd in CCODES:
    for v in SCANV:
        cid = SCAN[cd, v] = C('beam_scan', '%s_%s' % (cd, SCAN_TAG[v]), cd)
        curves[cid]['label'] = '%s · %s' % (CODE_LABEL[cd], SCAN_LAB[v])
        assert [q['x'] for q in curves[cid]['pts']] == list(CS_SNRS[cd]), cid
        assert all(q['fe'] >= MIN_FE for q in curves[cid]['pts']), cid
# CCSDS references: (key, needle in the reference label, short label)
CREF_SPEC = {'CCSDS256': [('EC', 'EC R8 + gate', 'EC R8 + gate (best of 4 settings per SNR)'),
                          ('aSCED', 'aSCED31', 'aSCED-31 (fig_4_random_cw)'), ('AED', 'AED (', 'AED (fig_4_random_cw)'),
                          ('BP', 'SPA', 'SPA BP (fig_4_random_cw)')],
             'CCSDS128': [('EC', 'EC R8 + gate', 'EC R8 + gate (best of 4 settings per SNR)'),
                          ('aSCED', 'aSCED-31', 'aSCED-31 (constructed)'), ('AED', 'AED-16', 'AED-16 (TikZ figure)'),
                          ('BP', 'BP32', 'BP32 (TikZ figure)'), ('ML', 'ML (', 'ML (TikZ figure, 50 FE per point)')]}
CREF = {}
for cd in CCODES:
    for key, needle, short in CREF_SPEC[cd]:
        hits = [k for k, c in curves.items() if c['kind'] == 'ref' and c['code'] == cd and needle in c['desc']]
        assert len(hits) == 1, (cd, needle, hits)
        CREF[cd, key] = hits[0]
        curves[hits[0]]['label'] = short
CREF_SUB = {('CCSDS256', 'EC'): 'RESULTS/ccsds_combo (job 580264), best of 4 EC settings at each SNR',
            ('CCSDS128', 'EC'): 'RESULTS/ccsds_combo (job 580264), best of 4 EC settings at each SNR',
            ('CCSDS256', 'aSCED'): 'main checkout RESULTS/fig_4_random_cw/aSCED31',
            ('CCSDS256', 'AED'): 'main checkout RESULTS/fig_4_random_cw/AED',
            ('CCSDS256', 'BP'): 'main checkout RESULTS/fig_4_random_cw/SPA',
            ('CCSDS128', 'aSCED'): 'RESULTS/ccsds128_asced31 (job 588144)',
            ('CCSDS128', 'AED'): 'user TikZ figure (sweeps/plot_data/ccsds128_baselines.json); FE not recorded',
            ('CCSDS128', 'BP'): 'user TikZ figure (sweeps/plot_data/ccsds128_baselines.json); FE not recorded',
            ('CCSDS128', 'ML'): 'user TikZ figure (sweeps/plot_data/ccsds128_baselines.json); 50 FE per point'}
for k in CREF:   # the source text above must match the inventory's reference source
    src = REFS[curves[CREF[k]]['pts'][0]['ref'][0]]['source']
    assert any(w in src for w in ('ccsds_combo', 'fig_4_random_cw', 'ccsds128_asced31', 'ccsds128_baselines')), (k, src)
    assert src.split('/')[-1 if 'fig_4' in src else 0] in CREF_SUB[k] or 'ccsds_combo' in src or 'ccsds128' in src, (k, src)
REF_STYLES = {}   # explorer line styles of the CCSDS references (the 5G ones are fixed in the page script)
for cd in CCODES:
    REF_STYLES[CREF[cd, 'EC']] = dict(color='--ink-3', dash='2 3', width=1.6)
    REF_STYLES[CREF[cd, 'aSCED']] = dict(color='--c-ref', dash='8 3 2 3', width=2)
    REF_STYLES[CREF[cd, 'AED']] = dict(color='--ink-2', dash='4 3', width=1.4)
    REF_STYLES[CREF[cd, 'BP']] = dict(color='--ink-3', dash='6 4', width=1.4)
REF_STYLES[CREF['CCSDS128', 'ML']] = dict(color='--c-ref', dash='', width=1.2)
for cd_ in GW:   # measured gated aSCED: same color as the ungated aSCED, own dash and marker, hollow
    REF_STYLES[GATED[cd_, 'bpfail']] = dict(color='--c-ref', dash='5 3', width=1.6, shape='square')
    REF_STYLES[GATED[cd_, 'it8']] = dict(color='--c-ref', dash='1.5 3', width=1.8, shape='triangle')
# the CCSDS gated run is the (256,128) code: its ensemble error rate matches the (256,128) aSCED-31 curve, not (128,64)
for s_ in (2.5, 3.0, 3.5):
    g_, a256, a128 = gq('CCSDS256', s_), pt(CREF['CCSDS256', 'aSCED'], s_), pt(CREF['CCSDS128', 'aSCED'], s_)
    f_ = (g_['ens_wrong'] + g_['qw']) / g_['frames']
    assert abs(f_ / a256['fer'] - 1) < 0.25 and (a128 is None or abs(f_ / a128['fer'] - 1) > 0.4), (s_, f_, a256['fer'], a128)
for cd in CCODES:
    s0, s1 = CS_SNRS[cd][0], CS_SNRS[cd][-1]
    dim('ccsds_scan_' + cd.lower(), '%s: beam rules and width over SNR' % CODE_LABEL[cd],
        [SCAN[cd, v] for v in SCANV], [(SCAN[cd, 'acu16'], SCAN[cd, 'std16']), (SCAN[cd, 'acu64'], SCAN[cd, 'std16']),
                                       (SCAN[cd, 'acu64'], SCAN[cd, 'acu16'])],
        None, baselines=[SCAN[cd, 'std16']], code=cd, param_only=False,
        ref_ids=[CREF[cd, k] for k, _, _ in CREF_SPEC[cd]],
        sub='plain H, MSA 0.75, tc1, max_it 1000, %.1f–%.1f dB; RESULTS/beam_scan (job 593562, lib 5bfd6e1); '
            'std = split_time + channel_llr, acu = after_chunk + unsat_checks, fpw = first_prune_width' % (s0, s1),
        note='References are other decoder families, drawn for scale; their ratios are in the CCSDS section. '
             'std · min |L| · bw16 is pooled with the split-percentile q=0 run in the pick-any mode.')


# ---------------------------------------------------------------- split-rule sweep (RESULTS/beam_rules, job 593156)
S4 = (3.0, 3.5, 4.0, 4.5)
PCML = {'H': 'plain H', 'Hext': 'H_ext'}
MASK_LABEL = {'all': 'all VNs', 'normal': 'normal VNs only', 'noState': 'no state VNs', 'irFirst': 'IR first, no state'}
VT = ('normal', 'state', 'ir')
for c in list(curves.values()):
    if c['kind'] != 'run' or c['sweep'] != 'beam_rules':
        continue
    parts = c['tag'].split('_')
    pcm_, prune_, rule_, mask_, extra_ = parts[0], parts[2], parts[3], parts[4], parts[5:]
    c['label'] = '%s · %s · %s · %s%s' % (PCML[pcm_], prune_, 'max_unsat' if rule_ == 'maxunsat' else 'min |L|',
                                          MASK_LABEL[mask_], ''.join(' · ' + e for e in extra_))
    c['share'] = {}
    for q in c['pts']:
        sh = POINTS[q['pi']]['split_share_by_vn_type']
        c['share']['%.1f' % q['x']] = [sh[k] for k in VT]
    assert sorted(q['x'] for q in c['pts']) == list(S4), c['id']
    for q in c['pts']:
        assert q['fe'] >= 300 and POINTS[q['pi']]['forbidden_splits'] == 0, c['id']


def B(pcm, suf):
    return C('beam_rules', '%s_bw16_%s' % (pcm, suf))


def rl(v, b, snrs=S4):
    return ' / '.join('%.2f' % R(v, b, s)['r'] for s in snrs)


def el(v, snrs=S4):
    return ' / '.join(eff_txt(pt(v, s)['eff']) for s in snrs)


def share(cid, snr=3.5, k='state'):
    return curves[cid]['share']['%.1f' % snr][VT.index(k)]


def pct(x):
    return '%.0f%%' % (100 * x)


BR_SUB = ('bw16, tc1, max_it 1000, 300 FE per point; RESULTS/beam_rules, job 593156, lib feature/beam-split-rules @5bfd6e1. '
          'std = split_time + channel_llr; acu = after_chunk + unsat_checks; min |L| = split on the smallest |L|; '
          'max_unsat = split on the VN in the most unsatisfied checks')
BR_NOTE = 'Ratios are against std · min |L| · all VNs of the same PCM from the same job unless the baseline column says otherwise.'
BSTD = {pcm: B(pcm, 'std_minllr_all') for pcm in PCML}
BEST = {pcm: B(pcm, 'acu_maxunsat_all') for pcm in PCML}
for pcm in PCML:
    curves[BSTD[pcm]]['label'] = '%s · std · min |L| · all VNs' % PCML[pcm]
    curves[BEST[pcm]]['label'] = '%s · acu · max_unsat · all VNs' % PCML[pcm]

# 14 split rule x pruning
prod = {pcm: [R(B(pcm, 'std_maxunsat_all'), BSTD[pcm], s)['r'] * R(B(pcm, 'acu_minllr_all'), BSTD[pcm], s)['r'] for s in S4]
        for pcm in PCML}
for pcm in PCML:   # the text says the combination gains less than the product at 4.5 dB on both PCMs
    assert R(BEST[pcm], BSTD[pcm], 4.5)['r'] > prod[pcm][-1], pcm
V_RULES = (
    'Both changes help on both PCMs, and they stack. Ratios are at 3.0 / 3.5 / 4.0 / 4.5 dB against std · min |L| · '
    'all VNs of the same PCM. Splitting on the VN in the most unsatisfied checks (max_unsat) under std pruning gives '
    '%s on plain H and %s on H_ext. after_chunk + unsat_checks pruning with the min-|L| split gives %s on H and %s on '
    'H_ext. Both together (acu + max_unsat) give %s on H and %s on H_ext. Effort is %s (H) and %s (H_ext) BP iterations '
    'per frame, against %s and %s for std. The two gains roughly multiply: the product of the single ratios is %s on H '
    'and %s on H_ext. At 4.5 dB the combination gains less than the product on both PCMs. The H_ext acu · min |L| run '
    'repeats the earlier after_chunk + unsat_checks bw16 run (RESULTS/oracle_prune_timing) at %s.') % (
    rl(B('H', 'std_maxunsat_all'), BSTD['H']), rl(B('Hext', 'std_maxunsat_all'), BSTD['Hext']),
    rl(B('H', 'acu_minllr_all'), BSTD['H']), rl(B('Hext', 'acu_minllr_all'), BSTD['Hext']),
    rl(BEST['H'], BSTD['H']), rl(BEST['Hext'], BSTD['Hext']), el(BEST['H']), el(BEST['Hext']),
    el(BSTD['H']), el(BSTD['Hext']), ' / '.join('%.2f' % x for x in prod['H']), ' / '.join('%.2f' % x for x in prod['Hext']),
    rl(B('Hext', 'acu_minllr_all'), AC['unsat', 16], (3.0, 3.5, 4.0)))
for pcm in PCML:
    cs = [BSTD[pcm], B(pcm, 'std_maxunsat_all'), B(pcm, 'acu_minllr_all'), BEST[pcm]]
    dim('rules_' + pcm.lower(), 'Split rule × pruning (%s)' % PCML[pcm], cs, [(c, BSTD[pcm]) for c in cs[1:]],
        V_RULES if pcm == 'H' else None, card='Split rule × pruning', sub=BR_SUB + '; all VNs may be split',
        note=BR_NOTE, also=[('rules_hext', 'Open H_ext in the explorer')] if pcm == 'H' else None)

# 15 split mask
COMBOS = ('std_minllr', 'std_maxunsat', 'acu_minllr', 'acu_maxunsat')
COMBO_COL = {'std_minllr': '--c-base', 'std_maxunsat': '--s1', 'acu_minllr': '--s2', 'acu_maxunsat': '--s3'}
MASKOF = {'H': 'normal', 'Hext': 'noState'}
mratio = {pcm: {c: [R(B(pcm, c + '_' + MASKOF[pcm]), B(pcm, c + '_all'), s)['r'] for s in S4] for c in COMBOS} for pcm in PCML}
for pcm in PCML:   # "hurts in every combination": the mean masked/all ratio of each combination is above 1
    for c in COMBOS:
        assert sum(mratio[pcm][c]) / 4 > 1.0, (pcm, c)
allm = [x for pcm in PCML for c in COMBOS for x in mratio[pcm][c]]
below1 = [(pcm, c, s, mratio[pcm][c][i]) for pcm in PCML for c in COMBOS for i, s in enumerate(S4) if mratio[pcm][c][i] < 1]
assert len(below1) == 1, below1
b1 = below1[0]


def mr(pcm, cs=COMBOS):
    xs = [x for c in cs for x in mratio[pcm][c]]
    return '%.2f–%.2f' % (min(xs), max(xs))


V_MASK = (
    'Taking the state VNs out of the split set hurts in every rule × pruning combination. The FER ratio masked / all VNs '
    '(same rule and pruning) is %s on plain H (normal VNs only) and %s on H_ext (no state VNs; IR VNs still allowed), '
    'over 3.0–4.5 dB. The loss is largest for acu + max_unsat (%s on H, %s on H_ext), the rule that splits state VNs '
    'most: %s of its splits on H and %s on H_ext at 3.5 dB (%s–%s over 3.0–4.5 dB; fewer at high SNR). Under std + '
    'max_unsat the loss is small (%s on H, %s on H_ext), and it is the only combination with a point below 1 '
    '(%s at %.1f dB on %s). The 22 punctured state VNs are useful split candidates.') % (
    mr('H'), mr('Hext'), mr('H', ('acu_maxunsat',)), mr('Hext', ('acu_maxunsat',)),
    pct(share(BEST['H'])), pct(share(BEST['Hext'])),
    pct(min(share(BEST[pcm], s) for pcm in PCML for s in S4)), pct(max(share(BEST[pcm], s) for pcm in PCML for s in S4)),
    mr('H', ('std_maxunsat',)), mr('Hext', ('std_maxunsat',)),
    rs(B(b1[0], b1[1] + '_' + MASKOF[b1[0]]), B(b1[0], b1[1] + '_all'), b1[2]), b1[2], PCML[b1[0]])
assert b1[1] == 'std_maxunsat'
for pcm in PCML:
    m = MASKOF[pcm]
    cs = [B(pcm, c + '_all') for c in COMBOS] + [B(pcm, c + '_' + m) for c in COMBOS]
    pairs = [(B(pcm, c + '_' + m), B(pcm, c + '_all')) for c in COMBOS] + [(B(pcm, c + '_' + m), BSTD[pcm]) for c in COMBOS[1:]]
    st = {}
    for c in COMBOS:
        st[B(pcm, c + '_all')] = dict(color=COMBO_COL[c], dash='', width=2.4 if c == 'std_minllr' else 1.8, shape='circle')
        st[B(pcm, c + '_' + m)] = dict(color=COMBO_COL[c], dash='6 4', width=1.8, shape='square')
    dim('mask_' + pcm.lower(), 'Split mask (%s)' % PCML[pcm], cs, pairs, V_MASK if pcm == 'H' else None,
        baselines=[BSTD[pcm]], styles=st, card='Split mask: which VNs may be split',
        sub=BR_SUB + '; mask: %s' % ('all VNs vs normal VNs only' if pcm == 'H' else 'all VNs vs no state VNs (normal + IR)'),
        note='Same color = same rule × pruning; solid = all VNs, dashed = masked. The first four rows compare each masked '
             'curve with all VNs under the same rule; the rest are against std · min |L| · all VNs.',
        also=[('mask_hext', 'Open H_ext in the explorer')] if pcm == 'H' else None)

# 16 IR first (H_ext)
IRm, IRx = B('Hext', 'acu_minllr_irFirst_init20'), B('Hext', 'acu_maxunsat_irFirst_init20')
AMa, AXa = B('Hext', 'acu_minllr_all'), B('Hext', 'acu_maxunsat_all')
AMn, AXn = B('Hext', 'acu_minllr_noState'), B('Hext', 'acu_maxunsat_noState')
AI20 = B('Hext', 'acu_minllr_all_init20')
V_IR = (
    'IR-first splitting does not help. With IR VNs split first (no state VNs) and 20 BP iterations before the first '
    'split, H_ext acu gives %s (min |L|) and %s (max_unsat) of std · min |L| · all VNs, against %s and %s for the same '
    'rules on all VNs. That is %s–%s× worse than all VNs with min |L|, and %s–%s× worse than acu + max_unsat on all VNs. '
    'The 20 initial iterations are not the cause: acu · min |L| · all VNs with init20 is at %s of the same config '
    'without it. Against the no-state mask, which allows the same VNs without a priority, IR first is at %s (min |L|) '
    'and %s (max_unsat). With IR first, %s (min |L|) and %s (max_unsat) of all splits land on IR VNs at 3.5 dB.') % (
    rl(IRm, BSTD['Hext']), rl(IRx, BSTD['Hext']), rl(AMa, BSTD['Hext']), rl(AXa, BSTD['Hext']),
    '%.2f' % rng(IRm, AMa, S4)[0], '%.2f' % rng(IRm, AMa, S4)[1], '%.2f' % rng(IRx, AXa, S4)[0], '%.2f' % rng(IRx, AXa, S4)[1],
    rl(AI20, AMa), rl(IRm, AMn), rl(IRx, AXn), pct(share(IRm, k='ir')), pct(share(IRx, k='ir')))
st = {AMa: dict(color='--s1', dash='', width=1.8, shape='circle'), AXa: dict(color='--s2', dash='', width=1.8, shape='circle'),
      AMn: dict(color='--s1', dash='6 4', width=1.8, shape='square'), AXn: dict(color='--s2', dash='6 4', width=1.8, shape='square'),
      IRm: dict(color='--s1', dash='2 3', width=1.8, shape='triangle'), IRx: dict(color='--s2', dash='2 3', width=1.8, shape='triangle'),
      AI20: dict(color='--s3', dash='', width=1.8, shape='diamond')}
dim('irfirst', 'IR first (H_ext, acu)', [BSTD['Hext'], AMa, AXa, AMn, AXn, AI20, IRm, IRx],
    [(c, BSTD['Hext']) for c in (AMa, AXa, AMn, AXn, AI20, IRm, IRx)] + [(IRm, AMa), (IRx, AXa), (IRm, AMn), (IRx, AXn), (AI20, AMa)],
    V_IR, styles=st, sub=BR_SUB + '; IR first = split_priority IR 0 / normal 1 with the state VNs masked, run with beam_initial_iters 20',
    note='Blue = min |L|, orange = max_unsat; solid = all VNs, dashed = no state VNs, dotted = IR first + init20. '
         'The purple curve (acu · min |L| · all VNs · init20) separates the effect of the 20 initial iterations from IR first.')

# 17 BP before the first split / first prune width
V_INIT = (
    'Growing the beam to 64 paths before the first prune helps; more BP before the first split does not. Under acu · '
    'min |L| · all VNs, first_prune_width 64 is at %s (H) and %s (H_ext) of the same config with the default first '
    'prune at 16, at eff× %s–%s. Against std · min |L| · all VNs that is %s on H and %s on H_ext. beam_initial_iters 20 '
    '(default 5) is at %s on H and %s on H_ext, within about 1.5σ of 1 everywhere. first_prune_width with max_unsat '
    'was run later in the beam-width scan (job 593562); see Next under Split rules.') % (
    rl(B('H', 'acu_minllr_all_fpw64'), B('H', 'acu_minllr_all')), rl(B('Hext', 'acu_minllr_all_fpw64'), B('Hext', 'acu_minllr_all')),
    er_txt(min(min(rng(B(pc, 'acu_minllr_all_fpw64'), B(pc, 'acu_minllr_all'), S4, 'er')) for pc in PCML)),
    er_txt(max(max(rng(B(pc, 'acu_minllr_all_fpw64'), B(pc, 'acu_minllr_all'), S4, 'er')) for pc in PCML)),
    rl(B('H', 'acu_minllr_all_fpw64'), BSTD['H']), rl(B('Hext', 'acu_minllr_all_fpw64'), BSTD['Hext']),
    rl(B('H', 'acu_minllr_all_init20'), B('H', 'acu_minllr_all')), rl(B('Hext', 'acu_minllr_all_init20'), B('Hext', 'acu_minllr_all')))
for pc in PCML:   # "within about 1.5 sigma of 1"
    for s_ in S4:
        r_ = R(B(pc, 'acu_minllr_all_init20'), B(pc, 'acu_minllr_all'), s_)
        assert abs(r_['r'] - 1) <= 1.5 * r_['s'], (pc, s_, r_)
for pcm in PCML:
    a = B(pcm, 'acu_minllr_all')
    cs = [BSTD[pcm], a, B(pcm, 'acu_minllr_all_init20'), B(pcm, 'acu_minllr_all_fpw64')]
    dim('initfpw_' + pcm.lower(), 'BP before the first split / first prune width (%s)' % PCML[pcm], cs,
        [(c, BSTD[pcm]) for c in cs[1:]] + [(cs[2], a), (cs[3], a)], V_INIT if pcm == 'H' else None,
        card='BP before the first split / first prune width',
        sub=BR_SUB + '; init20 = beam_initial_iters 20 (default 5); fpw64 = first_prune_width 64 (default = beam width 16)',
        note=BR_NOTE + ' The last two rows are against acu · min |L| · all VNs.',
        also=[('initfpw_hext', 'Open H_ext in the explorer')] if pcm == 'H' else None)

# 18 H vs H_ext under the best rule (cross group)
hv = [R(BEST['H'], BEST['Hext'], s)['r'] for s in S4]
V_HV = (
    'With the better rules the IR VNs cost nothing. Under acu + max_unsat on all VNs, plain H is at %s of H_ext at 3.0 / '
    '3.5 / 4.0 / 4.5 dB (between %.2f and %.2f), with effort %s (H) and %s (H_ext). Under std · min |L| · all VNs in the '
    'same job, plain H is at %s of H_ext, as in the earlier noir run. So the H_ext penalty of the default beam comes from '
    'the default split rule and pruning: with after_chunk + unsat_checks and max_unsat the IR VNs neither help nor hurt. '
    'H FER (acu + max_unsat): %s.') % (
    rl(BEST['H'], BEST['Hext']), min(hv), max(hv), el(BEST['H']), el(BEST['Hext']), rl(BSTD['H'], BSTD['Hext']),
    ' / '.join(fer_txt(pt(BEST['H'], s)['fer']) for s in S4))
dim('hvsext', 'Plain H vs H_ext under the best rule', [BSTD['Hext'], BSTD['H'], BEST['Hext'], BEST['H']],
    [(BEST['H'], BEST['Hext']), (BSTD['H'], BSTD['Hext']), (BEST['Hext'], BSTD['Hext']), (BEST['H'], BSTD['H'])],
    V_HV, cross=True, sub=BR_SUB + '; plain H = 88×154, H_ext = 110×176, same transmitted code',
    note='Cross-group comparison (marked): different PCMs for the same transmitted code; the frame error is counted over '
         '154 positions on H and 176 on H_ext.')

# ---------------------------------------------------------------- leaderboard
LB_SNRS = (2.5, 3.0, 3.5, 4.0, 4.5)
LB_ROWS = [(ASCED, 'ref', ''), (EC, 'ref', ''), (BP, 'ref', ''),
           (BEST['Hext'], 'hl', 'best beam'), (BEST['H'], 'hl', 'best beam, plain H'),
           (AC['unsat', 64], '', 'best before the split-rule sweep'), (AC['unsat', 16], '', ''), (AC['chllr', 64], ''),
           (OR64, '', ''), (AC['chllr', 16], '', ''), (P32, '', ''), (NOIR_H, '', ''), (P16, '', '')]
LB_ROWS = [(r + ('',))[:3] for r in LB_ROWS]


def leaderboard_html():
    out = ['<table class="lb"><thead><tr><th>Decoder</th>']
    for s in LB_SNRS:
        out.append('<th>%.1f dB</th>' % s)
    out.append('</tr></thead><tbody>')
    for cid, cls, pill in LB_ROWS:
        c = curves[cid]
        tag = ''
        if pill:
            tag = ' <span class="pill %s">%s</span>' % ('good' if cls == 'hl' else 'warn', E(pill))
        out.append('<tr class="%s"><td><span class="lbname">%s</span>%s<div class="lbsub">%s</div></td>' % (
            cls, E(c['label']), tag, E(lb_sub(cid))))
        for s in LB_SNRS:
            q = pt(cid, s)
            if q is None:
                out.append('<td class="na">–</td>')
                continue
            if c['kind'] == 'gated':   # measured effort; FER taken as the ungated aSCED-48 FER
                out.append('<td><div class="fer">≈ %s</div><div class="rt">FER ≈ aSCED-48</div><div class="eff">eff %s · '
                           'effort measured</div></td>' % (fer_txt(q['fer']), eff_txt(q['eff'])))
                continue
            r = ratio(cid, ASCED, s)
            rt = ''
            if cid != ASCED and r is not None:
                cl = 'good' if r['r'] < 1 else 'bad'
                rt = '<div class="rt %s">%s±%.2f</div>' % (cl, fx(r['r']), r['s'])
            elif cid == ASCED:
                rt = '<div class="rt">×1</div>'
            low = ' <span class="flag" title="fewer than 200 frame errors">&lt;200 FE</span>' if q['fe'] is not None and q['fe'] < 200 else ''
            out.append('<td><div class="fer">%s</div>%s<div class="eff">eff %s · %s FE%s</div></td>' % (
                fer_txt(q['fer']), rt, eff_txt(q['eff']), q['fe'], low))
        out.append('</tr>')
    # best beam point per SNR
    out.append('<tr class="best"><td><span class="lbname">Lowest-FER beam point at this SNR</span>'
               '<div class="lbsub">all non-smoke 5G beam runs, any PCM, any stop rule</div></td>')
    for s in LB_SNRS:
        cands = [(q['fer'], c) for c in curves.values() if (c['kind'] == 'run' or (c['kind'] == 'fig' and c['beam']))
                 and c['code'] == '5G'
                 for q in c['pts'] if abs(q['x'] - s) < 1e-9]
        if not cands:
            out.append('<td class="na">–</td>')
            continue
        f, c = min(cands, key=lambda t: t[0])
        out.append('<td><div class="fer">%s</div><div class="eff">%s</div></td>' % (fer_txt(f), E(c['label'])))
    out.append('</tr></tbody></table>')
    return ''.join(out)


def lb_sub(cid):
    c = curves[cid]
    if cid == ASCED:
        return ('fixed_sequential, mpg16, tc6 on base H; pooled phase3 + fallback + cross_test runs; runs its ensemble on '
                'every frame (no plain-BP first stage), so its effort is not comparable with the beam\'s')
    if c['kind'] == 'gated':
        return ('plain BP (NMS 0.75, 32 it) first, then the aSCED-48 ensemble %s; effort measured '
                '(RESULTS/soft_asced_gated, Simulation_Env); FER shown = ungated aSCED-48' % (
                    'only if BP fails' if cid == GB else 'if BP fails or needs more than 8 iterations'))
    if cid == EC:
        return 'explore-then-complete R8 + gate + normal-only + degree norm; H_ext'
    if cid == BP:
        return 'NMSA 0.75, 32 iterations, flooding; base H'
    if c['kind'] == 'fig':
        return LB_SUB_FIG[cid]
    if c['kind'] == 'pool':
        return 'split_time, channel_llr; pooled over ' + ', '.join('/'.join(r.split(':')[:2]) for r in c['runs'])
    p0 = POINTS[c['pts'][0]['pi']]
    extra = ''
    if c['sweep'] == 'beam_rules':
        extra = ', split %s, mask %s' % (rule_norm(p0), p0['split_mask'])
    return '%s, %s%s; %s (job %s), lib %s' % (p0['prune_timing'], score_norm(p0['score_policy']), extra, c['sweep'],
                                            p0['slurm_job'], p0['lib_commit'])


# best numbers used in the page text
best64 = AC['unsat', 64]
best16 = AC['unsat', 16]
BX = BEST['Hext']
for s_ in S4:   # the new bw16 best beats the old bw64 best wherever both exist
    if pt(best64, s_) is not None:
        assert R(BX, best64, s_)['r'] < 1 and R(BEST['H'], best64, s_)['r'] < 1
assert R(BX, ASCED, 3.0)['r'] < 1 and abs(R(BX, ASCED, 3.5)['r'] - 1) < R(BX, ASCED, 3.5)['s'] and R(BX, ASCED, 4.0)['r'] > 1
# (the earlier bw16 leaderboard text was replaced by the stopping-rule version below; see lb_text there)

# ---------------------------------------------------------------- fair effort references: gated aSCED-48 (measured)
for s_ in (3.0, 3.5):   # the gated run's ensemble errors agree with the own-sim aSCED-48 FER (same code, same decoder family)
    g_ = gq('5G', s_)
    f_ = (g_['ens_wrong'] + g_['qw']) / g_['frames']
    assert abs(f_ / pt(ASCED, s_)['fer'] - 1) < 0.2, (s_, f_)
# plain BP of the gated runs agrees with the fresh / TCOM plain-BP references (effort and failure rate)
for s_ in S4:
    g_, b_ = gq('5G', s_), pt(BP, s_) or pt('ref:bp_paper', s_)
    assert abs(g_['mbp'] / b_['eff'] - 1) < 0.01 and abs(g_['pfail'] / b_['fer'] - 1) < 0.2, (s_, g_['mbp'], g_['pfail'])
for s_ in S4:   # both gates cost far less than the ungated aSCED-48; the 8-it gate costs more than the BP-fail gate
    assert gq('5G', s_)['bpfail'] < gq('5G', s_)['it8'] < 0.2 * pt(ASCED, s_)['eff'], s_


def gr(v, gate, snrs=S4, cd='5G'):
    """effort of curve v / effort of the gated aSCED at each SNR"""
    return [pt(v, s)['eff'] / gq(cd, s)[gate] for s in snrs]


def gsl(cd, gate, snrs=S4):
    return ' / '.join(eff_txt(gq(cd, s)[gate]) for s in snrs)


def extra_per_fail(v, snrs=S4):
    """(effort of v - plain-BP effort) / plain-BP failure rate, both from the gated run's BP stage"""
    return [(pt(v, s)['eff'] - gq('5G', s)['mbp']) / gq('5G', s)['pfail'] for s in snrs]


def asc_cond(snrs=S4):
    return [gq('5G', s)['cond'] for s in snrs]


def xl(xs, fmt='%.2f'):
    return ' / '.join(fmt % x for x in xs)


# ---------------------------------------------------------------- scatter data (FER vs effort)


def family(p):
    sc = score_norm(p['score_policy'])
    if rule_norm(p) == 'max_unsat':
        return 'after_chunk + unsat_checks, max_unsat split' if p['prune_timing'] == 'after_chunk' else 'split_time, max_unsat split'
    if p['prune_timing'] == 'after_chunk':
        return 'after_chunk + unsat_checks' if sc == 'unsat_checks' else 'after_chunk + channel/total_llr'
    if sc == 'total_llr':
        return 'split_time + total_llr'
    if p['keep_alive']:
        return 'keep-alive'
    if p['target_converged'] > 1:
        return 'split_time, tc6'
    return 'split_time, tc1'


FAMILIES = ['split_time, tc1', 'split_time, tc6', 'keep-alive', 'split_time + total_llr',
            'after_chunk + channel/total_llr', 'after_chunk + unsat_checks', 'split_time, max_unsat split',
            'after_chunk + unsat_checks, max_unsat split']
SC_SNRS = (3.0, 3.5, 4.0)
scatter = {}
no_eff_count = {}
for s in SC_SNRS:
    pts_ = []
    noeff = 0
    for c in curves.values():
        if c['kind'] != 'run' or c['code'] != '5G':
            continue
        q = pt(c['id'], s)
        if q is None:
            continue
        if q['eff'] is None:
            noeff += 1
            continue
        p = POINTS[q['pi']]
        assert family(p) in FAMILIES, family(p)
        pts_.append(dict(cid=c['id'], fam=family(p), bw=p['beam_width'], x=q['eff'], y=q['fer'], pi=q['pi'],
                         h=(p['pcm'] == 'H')))
    # Pareto frontier (lower FER for lower effort)
    srt = sorted(pts_, key=lambda t: (t['x'], t['y']))
    front = []
    best = float('inf')
    for t in srt:
        if t['y'] < best:
            front.append([t['x'], t['y']])
            best = t['y']
    refs_ = []
    for rid in (ASCED, 'ref:asced48_tc1', GB, G8, EC, BP):
        q = pt(rid, s)
        if q is not None and q['eff'] is not None:
            refs_.append(dict(cid=rid, x=q['eff'], y=q['fer']))
    scatter['%.1f' % s] = dict(pts=pts_, front=front, refs=refs_, noeff=noeff,
                               front_ids=[t['cid'] for t in srt if [t['x'], t['y']] in front])
    no_eff_count[s] = noeff

# ---------------------------------------------------------------- CCSDS table


def fsig(x):
    """ratio / sigma with two significant digits below 0.1 (CCSDS ratios reach 0.03)"""
    return '%.1f' % x if x >= 10 else ('%.2f' % x if x >= 0.1 else '%.2g' % x)


def ratio_cell(v, b, snr):
    """explorer-style ratio cell (variant / baseline); baselines without a frame-error count get no sigma."""
    r = ratio(v, b, snr)
    if r is None:
        return '<td class="na">–</td>'
    if r['s'] is not None:
        cls = 'good' if r['r'] < 1 - r['s'] else ('bad' if r['r'] > 1 + r['s'] else '')
        h = '<span class="r %s">×%s</span><span class="m">±%s</span>' % (cls, fsig(r['r']), fsig(r['s']))
    else:
        h = '<span class="r %s">×%s</span><span class="m"> (no σ)</span>' % ('good' if r['r'] < 1 else 'bad', fsig(r['r']))
    h += '<div class="m">eff×%s · FE %s / %s</div>' % ('–' if r['er'] is None else fsig(r['er']), r['fev'], r['feb'] if r['feb'] is not None else 'n/a')
    if r['lowv'] or r['lowb']:
        h += '<span class="flag" title="fewer than 200 frame errors">&lt;200 FE</span>'
    return '<td><div class="ratio-cell">%s</div></td>' % h


def ccsds_scan_tables(cd):
    snrs = CS_SNRS[cd]
    base = SCAN[cd, 'std16']
    out = ['<h3>%s, %.1f–%.1f dB</h3>' % (CODE_LABEL[cd], snrs[0], snrs[-1]), fig_div('ccsds_' + cd.lower())]
    # A: FER / effort / FE per decoder
    out.append('<details><summary>Table: FER, ratio to std · min |L| · bw16, effort and frame errors</summary>'
               '<div class="tablewrap"><table class="lb"><thead><tr><th>Decoder</th>')
    out.extend('<th>%.1f dB</th>' % s for s in snrs)
    out.append('</tr></thead><tbody>')
    for v in SCANV:
        cid = SCAN[cd, v]
        out.append('<tr%s><td><span class="lbname">%s</span><div class="lbsub">%s</div></td>' % (
            ' class="hl"' if v == 'acu64' else '', E(SCAN_LAB[v]),
            E('beam_scan rows %s; FER / std · min |L| · bw16 ± 1σ' % '–'.join(
                '%04d' % POINTS[curves[cid]['pts'][i]['pi']]['row'] for i in (0, -1)))))
        for s in snrs:
            q = pt(cid, s)
            if v == 'std16':
                rt = '<div class="rt">×1</div>'
            else:
                r = R(cid, base, s)
                rt = '<div class="rt %s">×%s±%s</div>' % ('good' if r['r'] < 1 else 'bad', fsig(r['r']), fsig(r['s']))
            out.append('<td><div class="fer">%s</div>%s<div class="eff">eff %s · %d FE</div></td>' % (
                fer_txt(q['fer']), rt, eff_txt(q['eff']), q['fe']))
        out.append('</tr>')
    for key, _, short in CREF_SPEC[cd]:
        rid = CREF[cd, key]
        out.append('<tr class="ref"><td><span class="lbname">%s</span><div class="lbsub">%s</div></td>' % (
            E(short), E(CREF_SUB[cd, key])))
        for s in snrs:
            q = pt(rid, s)
            if q is None:
                out.append('<td class="na">–</td>')
                continue
            fe = ('%d FE' % q['fe']) if q['fe'] is not None else 'FE n/a'
            low = ' <span class="flag" title="fewer than 200 frame errors">&lt;200 FE</span>' if q['fe'] is not None and q['fe'] < 200 else ''
            out.append('<td><div class="fer">%s</div><div class="eff">eff %s · %s%s</div></td>' % (
                fer_txt(q['fer']), eff_txt(q['eff']), fe, low))
        out.append('</tr>')
    for gate in (GATES if cd in GW else ()):
        gid = GATED[cd, gate]
        out.append('<tr class="ref"><td><span class="lbname">%s</span><div class="lbsub">%s</div></td>' % (
            E(curves[gid]['label']), E('plain BP (NMS 0.75, 32 it) first, then the aSCED-31 ensemble %s; effort measured '
                                       '(RESULTS/soft_asced_gated/ccsds/asced31_b0), no FER to 200 FE' % (
                                           'only if BP fails' if gate == 'bpfail' else 'if BP fails or needs > 8 iterations'))))
        for s in snrs:
            q = pt(gid, s)
            out.append('<td class="na">–</td>' if q is None else
                       '<td><div class="fer">FER ≈ aSCED-31</div><div class="eff">eff %s · beam bw64 eff×%s</div></td>' % (
                           eff_txt(q['eff']), fsig(pt(SCAN[cd, 'acu64'], s)['eff'] / q['eff'])))
        out.append('</tr>')
    out.append('</tbody></table></div></details>')
    # B: beam / reference ratios
    out.append('<details><summary>Table: beam / reference FER ratios</summary><p class="smallprint">Beam / reference, FER ratio ± 1σ (Poisson); eff× = effort ratio; FE = frame errors '
               'beam / reference. Green = more than 1σ below 1, red = more than 1σ above. – = no reference point at that SNR. '
               'aSCED-31 and AED run their ensemble on every frame (no plain-BP first stage), while the beam is plain BP until '
               'its first split, so eff× against them is not a like-for-like effort comparison%s; EC has a BP first stage.</p>' % (
                   ' (the measured gated aSCED-31 effort is in the table above)' if cd in GW else ''))
    out.append('<div class="tablewrap"><table><thead><tr><th>Beam</th><th>Reference</th>')
    out.extend('<th>%.1f dB</th>' % s for s in snrs)
    out.append('</tr></thead><tbody>')
    for key, _, short in CREF_SPEC[cd]:
        for v in SCANV:
            out.append('<tr%s><td>%s</td><td>%s</td>' % (' class="hlrow"' if v == 'acu64' else '', E(SCAN_LAB[v]), E(short)))
            out.extend(ratio_cell(SCAN[cd, v], CREF[cd, key], s) for s in snrs)
            out.append('</tr>')
    out.append('</tbody></table></div></details>')
    out.append('<p class="btnrow"><button type="button" class="btn open-dim" data-dim="ccsds_scan_%s">Open %s in the '
               'explorer</button></p>' % (cd.lower(), E(CODE_LABEL[cd])))
    return ''.join(out)


def ccsds_pct_tables():
    out = []
    spec = [('CCSDS256', 3.5, [('ref:CCSDS256', 'EC R8 + gate'), ('ref:CCSDS256', 'aSCED31'),
                               ('ref:CCSDS256', 'AED'), ('ref:CCSDS256', 'SPA')]),
            ('CCSDS128', 4.0, [('ref:CCSDS128', 'EC R8 + gate'), ('ref:CCSDS128', 'aSCED-31'),
                               ('ref:CCSDS128', 'AED-16'), ('ref:CCSDS128', 'BP32'), ('ref:CCSDS128', 'ML')])]
    for cd, s, refspec in spec:
        base = PCTC[cd, 0.0]
        out.append('<h3>%s at %.1f dB</h3><div class="tablewrap"><table><thead><tr><th>Decoder</th><th>FER</th>'
                   '<th>FE / frames</th><th>Effort</th><th>FER / beam q=0</th></tr></thead><tbody>' % (CODE_LABEL[cd], s))
        for q in QS:
            cid = PCTC[cd, q]
            p = pt(cid, s)
            r = ratio(cid, base, s)
            out.append('<tr%s><td>beam bw16 MSA, q=%g</td><td>%s</td><td>%d / %s</td><td>%s</td><td>%s</td></tr>' % (
                ' class="hlrow"' if q == 0 else '', q, fer_txt(p['fer']), p['fe'], '{:,}'.format(p['n']),
                eff_txt(p['eff']), '1' if q == 0 else '%s±%.2f' % (fx(r['r']), r['s'])))
        for pre, key in refspec:
            rid = [k for k in curves if k.startswith(pre) and key.lower().replace('-', '') in curves[k]['desc'].lower().replace('-', '')]
            rid = [k for k in rid if (key != 'EC R8 + gate' or 'ec r8' in curves[k]['desc'].lower())]
            assert len(rid) >= 1, (pre, key)
            rid = rid[0]
            p = pt(rid, s)
            lab = curves[rid]['desc']
            if p is None:
                # nearest lower SNR for the record
                lower = [qq for qq in curves[rid]['pts'] if qq['x'] < s]
                note = ''
                if lower:
                    l = lower[-1]
                    note = 'curve ends at %.1f dB (%s, %s FE); no %.1f dB point' % (l['x'], fer_txt(l['fer']), l['fe'], s)
                out.append('<tr class="ref"><td>%s</td><td colspan="4" class="na">%s</td></tr>' % (E(lab), note))
                continue
            fe = '%s / %s' % (p['fe'] if p['fe'] is not None else 'n/a', '{:,}'.format(p['n']) if p['n'] else 'n/a')
            if p['fe'] is not None and p['fe'] < 200:
                fe += ' <span class="flag">&lt;200 FE</span>'
            r = p['fer'] / pt(base, s)['fer']
            out.append('<tr class="ref"><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
                E(lab), fer_txt(p['fer']), fe, eff_txt(p['eff']), fx(r)))
        out.append('</tbody></table></div>')
    return ''.join(out)


PCT_SNR = {'CCSDS256': 3.5, 'CCSDS128': 4.0}


def ccsds_s1_table(cd):
    snrs = CS1_SNRS[cd]
    out = ['<table class="lb"><thead><tr><th>Decoder (W 64, early stop esD5K5)</th>']
    out.extend('<th>%.1f dB</th>' % s_ for s_ in snrs)
    out.append('</tr></thead><tbody>')
    rows = [(CSC[cd, c_], CS_LAB[c_], 'rows %s; %s' % ('–'.join('%04d' % CSP[cd, c_, s_]['row'] for s_ in (snrs[0], snrs[-1])),
                                                         'S1 with the 5G weights' if CS_CFG[c_][0] == 'S1' else 'unsat_checks'),
             'hl' if c_ == 'A' else '') for c_ in CS_CFG]
    if cd == 'CCSDS256':
        rows += [(CSC[cd, c_], CS_LAB[c_], 'rows %s; S1 with the 5G weights; RESULTS/ccsds_S1_followup (job 595422)' % '–'.join(
            '%04d' % FUP[c_, s_]['row'] for s_ in (snrs[0], snrs[-1])), 'hl' if c_ == 'G' else '') for c_ in FU_CFG]
    rows.append((SCAN[cd, 'acu64'], 'tc1 (first codeword), old score, W0 256', 'RESULTS/beam_scan (job 593562), = E without the early stop', ''))
    rows += [(rid, curves[rid]['label'] if rid not in (CREF[cd, 'aSCED'], CREF[cd, 'EC']) else (
        'aSCED-31 (constructed ensemble, ungated: weak reference)' if (cd == 'CCSDS128' and rid == CREF[cd, 'aSCED']) else
        ('aSCED-31 (TCOM ensemble; FER ungated)' if rid == CREF[cd, 'aSCED'] else 'EC R8 + gate (best of 4 settings per SNR)')),
        'reference', 'ref') for rid in CS_REFS[cd] if curves[rid]['kind'] != 'gated']
    for cid, lab, sub, cls in rows:
        out.append('<tr%s><td><span class="lbname">%s</span><div class="lbsub">%s</div></td>' % (
            (' class="%s"' % cls) if cls else '', E(lab), E(sub)))
        for s_ in snrs:
            q = pt(cid, s_)
            if q is None:
                out.append('<td class="na">–</td>')
                continue
            rt = ''
            if cid != CSC[cd, 'C'] and q['fe'] is not None:
                r_ = R(cid, CSC[cd, 'C'], s_)
                rt = '<div class="rt %s">%s±%s C</div>' % ('good' if r_['r'] + r_['s'] < 1 else ('bad' if r_['r'] - r_['s'] > 1 else ''),
                                                          '×' + fsig(r_['r']), fsig(r_['s']))
            fe = ('%d FE' % q['fe']) if q['fe'] is not None else 'FE n/a'
            out.append('<td><div class="fer">%s</div>%s<div class="eff">eff %s · %s</div></td>' % (
                fer_txt(q['fer']), rt, eff_txt(q['eff']), fe))
        out.append('</tr>')
    for g in (GATES if cd in GW else ()):
        gid = GATED[cd, g]
        out.append('<tr class="ref"><td><span class="lbname">%s</span><div class="lbsub">plain BP (NMS 0.75, 32 it) first; effort '
                   'measured, FER ≈ ungated aSCED-31</div></td>' % E(curves[gid]['label']))
        for s_ in snrs:
            q = pt(gid, s_)
            out.append('<td class="na">–</td>' if q is None else
                       '<td><div class="fer">FER ≈ aSCED-31</div><div class="eff">eff %s · A eff×%s</div></td>' % (
                           eff_txt(q['eff']), fsig(pt(CSC[cd, 'A'], s_)['eff'] / q['eff'])))
        out.append('</tr>')
    out.append('</tbody></table>')
    return ''.join(out)


def ccsds_s1_html():
    pts_ = [
        ('CCSDS(128,64): the 5G result carries over', 'S1 at W0 128 (A) is %s× the old score at W0 1024 (C) at 3.0 / 3.5 / '
         '4.0 / 4.5 / 5.0 dB, at 1/8 of its peak (256 vs 2048 paths) and %s× its effort; S1 at W0 64 (B) is %s×. At the '
         'same W0 128, S1 is %s× the old score (A/D). A is still %s× OSD-4 (near ML) at 3.0–4.5 dB.' % (
             xl(CS_AC['CCSDS128']), xl([csr('CCSDS128', 'A', 'C', s_)['er'] for s_ in CS1_SNRS['CCSDS128']]),
             xl(CS_BC['CCSDS128']), xl(CS_AD['CCSDS128']),
             ' / '.join('%.0f' % R(CSC['CCSDS128', 'A'], CS_OSD['CCSDS128', 'OSD-4'], s_)['r'] for s_ in (3.0, 3.5, 4.0, 4.5)))),
        ('CCSDS(256,128): only partly', 'S1 still helps at equal W0 (A/D = %s at 2.5 / 3.0 / 3.5 / 4.0 dB), but A stays %s× '
         'the old W0 1024 (B: %s×), and the gap grows with SNR. S1 needs a wider first prune on this code: at W0 256 (F) it '
         'is still %s× the old W0 1024, at W0 1024 (G) it is %s×. So S1 reduces the first-prune width needed, by less '
         'than 4× here.' % (xl(CS_AD['CCSDS256']), xl(CS_AC['CCSDS256']), xl(CS_BC['CCSDS256']), xl(CS_FC), xl(CS_GC))),
        ('Why (follow-up, offline on CCSDS(256,128) dumps)', 'not the weights: a robust refit gives pm_ch / bethe_msg = %.2f '
         '(5G 1.89) and no refit or ratio cuts the offline losses by more than 8–9%%. Not candidate generation: the correct '
         'path is among the candidates at every first prune and 100%% of the frame errors are PRUNED. Not the first prune: '
         'S1 at W0 128 loses %d correct paths per 300k frames there (AUC %.2f) against %d for the old score at W0 1024 '
         '(3.0 dB). The loss is at the later prunes: they cause %.0f–%.0f%% of S1\'s errors (W0 64 and 128, 3.0 / 3.5 dB), '
         'and S1\'s later-prune AUC on its own trajectory drops to 0.79–0.83 (first prune 0.86–0.90). W0 1024 hides this by '
         'finishing more frames before any prune. A better later-prune score for long codes is open.' % (
             FU_RF['clogit_w']['S1form']['None']['ratio'],
             FU_OFF['fpw1024_snr3']['res']['F']['128']['scores']['S1']['lost'],
             FU_OFF['fpw1024_snr3']['res']['F']['128']['scores']['S1']['auc'],
             FU_OFF['fpw1024_snr3']['res']['F']['1024']['scores']['unsat_checks']['lost'],
             100 * min(FU_LATER), 100 * max(FU_LATER))),
        ('Against aSCED-31 on (256,128)', 'A has %s× the FER of the TCOM aSCED-31 at %s× (8-iteration gate) and %s× '
         '(BP-fail gate) its measured gated effort: it buys the FER with more effort except at 4.0 dB under the 8-iteration '
         'gate. No ML reference exists for this code: OSD-3 is worse than A from 3.0 dB and OSD-4 (2.5 / 3.0 dB) has 1 '
         'ML-certain frame error in 622.' % (
             xl([R(CSC['CCSDS256', 'A'], CS_A31, s_)['r'] for s_ in CS1_SNRS['CCSDS256']]),
             xl(gr(CSC['CCSDS256', 'A'], 'it8', CS1_SNRS['CCSDS256'], 'CCSDS256')),
             xl(gr(CSC['CCSDS256', 'A'], 'bpfail', CS1_SNRS['CCSDS256'], 'CCSDS256'), '%.1f'))),
        ('Errors are pruning errors; the early stop is neutral', 'the PRUNED share of the frame errors is %.2f–%.2f over all '
         'configurations and SNRs. esD5K5 vs the first-codeword rule (E vs tc1, old W0 256): FER %s× on (128,64) and %s× on '
         '(256,128), at %s× (128,64) and %s× (256,128) the tc1 effort. A paired replay on identical frames loses 0 frames and rescues 0–%d per '
         'point (%d of the %d tc1 errors pooled over all replayed points, %.1f%%); the D ≤ 5 L_c accept fires on the first codeword in %.0f–%.0f%% of tree frames on '
         '(128,64) but only %.0f–%.0f%% on (256,128).' % (
             min(CS_PRUNED), max(CS_PRUNED), xl([x[0] for x in CS_ETC['CCSDS128']]), xl([x[0] for x in CS_ETC['CCSDS256']]),
             xl([x[1] for x in CS_ETC['CCSDS128']]), xl([x[1] for x in CS_ETC['CCSDS256']]), CS_RESC[2], CS_RESC[0],
             CS_RESC[1], 100 * CS_RESC[0] / CS_RESC[1],
             100 * min(CS_R1['CCSDS128']), 100 * max(CS_R1['CCSDS128']), 100 * min(CS_R1['CCSDS256']), 100 * max(CS_R1['CCSDS256']))),
    ]
    h = ['<h3 id="ccsds-s1">S1 prune score and early stop on CCSDS <span class="sub">RESULTS/ccsds_S1, jobs 595302 (FER), '
         '595303 (OSD), 595343 (early-stop replay)</span></h3>',
         '<div class="resultbox"><h3>Results <span class="pill warn">holds on (128,64), partial on (256,128): later-prune ranking</span></h3>'
         '<ul class="plain">%s</ul></div>' % ''.join('<li><strong>%s</strong>: %s</li>' % (E(a), E(b)) for a, b in pts_),
         '<p class="smallprint">Decoder = the best CCSDS beam row of the scan (acu · max_unsat · all VNs, MSA 0.75 flooding, '
         'plain H, no puncturing), W 64, early stop D/L_c ≤ 5 within K = 5 (L_c = 4R·Eb/N0, R = 1/2). A / B use S1 with the '
         '5G weights (not refitted); C / D / E prune by unsat_checks. Lib feature/prune-scores @2b0c7a3 (.venv-psc); with '
         'tc1 options bit-identical to the beam_scan rows. Effort excludes the S1 feature cost. References: aSCED-31 for '
         '(128,64) is a constructed ensemble measured without a BP first stage (weak reference); OSD-4 is near ML for '
         '(128,64); for (256,128) OSD-3 / OSD-4 are far from ML (dashed), and the gated aSCED-31 efforts are in the '
         'effort panel only.</p>',
         fig_div('ccsds_s1')]
    for cd in CS1_SNRS:
        h.append('<details%s><summary>Table: %s, FER, FER / C (old W0 1024) ± 1σ, effort, frame errors</summary>'
                 '<div class="tablewrap">%s</div></details>' % (' open' if cd == 'CCSDS256' else '', E(CODE_LABEL[cd]), ccsds_s1_table(cd)))
    t_ = ['<table><thead><tr><th>Run (CCSDS(256,128))</th><th>FE 3.0 / 3.5 dB</th><th>lost at first prune</th>'
          '<th>lost at a later prune</th><th>later share</th><th>S1 AUC first / later, 3.0 ; 3.5 dB</th></tr></thead><tbody>']
    for k_, dn_ in (('S1 W0 64 (B)', 'S1_fpw64_all'), ('S1 W0 128 (A)', 'S1_fpw128_all'), ('old W0 64', 'old_fpw64_all')):
        a_, b_ = FU_ORIGIN[k_]
        auc = []
        for s_ in ('3', '3.5'):
            sc_ = FU_SC['%s_snr%s' % (dn_, s_)]
            fa = sc_['first']['scores']['S1']['auc'] if 'first' in sc_ else None
            la = sc_['later']['scores']['S1']['auc'] if 'later' in sc_ else None
            auc.append('%s / %s' % ('–' if fa is None else '%.2f' % fa, '–' if la is None else '%.2f' % la))
        t_.append('<tr><td>%s</td><td>%d / %d</td><td>%d / %d</td><td>%d / %d</td><td>%.0f%% / %.0f%%</td><td>%s</td></tr>' % (
            E(k_), a_[0], b_[0], a_[1], b_[1], a_[2], b_[2], 100 * a_[2] / a_[0], 100 * b_[2] / b_[0], ' ; '.join(auc)))
    t_.append('</tbody></table>')
    h.append('<details><summary>Table: where S1\'s errors come from on CCSDS(256,128) (offline replay of each run\'s own '
             'ranking, RESULTS/ccsds_S1_followup)</summary><div class="tablewrap">%s</div><p class="smallprint">Every frame '
             'error attributed by exact replay; 300k frames at 3.0 dB, 3M at 3.5 dB (seed 7373); AUC = within-stage AUC of S1 on '
             'that run\'s candidate sets. A genie run (consistent path kept at every prune, W0 128) gave 0 frame errors in 1e10 '
             'frames at 4.0 dB; it is treated as a probable genie / accounting artifact and not drawn (see Data caveats).</p>'
             '</details>' % ''.join(t_))
    return ''.join(h)


def ccsds_html():
    out = [ccsds_scan_tables(cd) for cd in CCODES]
    rep = ' and '.join('%s at %.1f dB %s' % (CODE_LABEL[cd], PCT_SNR[cd], rs(SCAN[cd, 'std16'], PCTC[cd, 0.0], PCT_SNR[cd]))
                       for cd in CCODES)
    out.append('<h3>Split percentile q at one SNR <span class="sub">RESULTS/split_pct, lib 55185f3, bw16 std</span></h3>'
               '<p class="smallprint">The earlier CCSDS beam points: one SNR per code, q=0 is the default min-|L| split. '
               'The std · min |L| · bw16 scan curve repeats the q=0 run (%s of it), so the two are pooled in the '
               'explorer\'s pick-any mode.</p>' % rep)
    out.append(ccsds_pct_tables())
    return ''.join(out)


# ---------------------------------------------------------------- CCSDS verdict
for cd in CCODES:
    for s in CS_SNRS[cd]:   # claims of the verdict text
        assert R(SCAN[cd, 'acu16'], SCAN[cd, 'std16'], s)['r'] < 1 and R(SCAN[cd, 'acu64'], SCAN[cd, 'acu16'], s)['r'] < 1, (cd, s)
        assert R(SCAN[cd, 'acu64'], CREF[cd, 'EC'], s)['r'] > 1, (cd, s)
        if pt(CREF[cd, 'aSCED'], s) is not None:
            assert R(SCAN[cd, 'acu64'], CREF[cd, 'aSCED'], s)['r'] < 1, (cd, s)
for cd in CCODES:   # "less than on the 5G code at the lowest SNR"
    assert R(SCAN[cd, 'acu16'], SCAN[cd, 'std16'], CS_SNRS[cd][0])['r'] > max(R(BEST['Hext'], BSTD['Hext'], s)['r'] for s in S4), cd
CS_ASC = {cd: [s for s in CS_SNRS[cd] if pt(CREF[cd, 'aSCED'], s) is not None] for cd in CCODES}
CS_ML = [s for s in CS_SNRS['CCSDS128'] if pt(CREF['CCSDS128', 'ML'], s) is not None]


def chain(cd, s):
    return ' → '.join(fer_txt(pt(SCAN[cd, v], s)['fer']) for v in SCANV)


def rl_snr(v, b, snrs):
    return ' / '.join('%.2f' % R(v, b, s)['r'] for s in snrs)


def er_rng(v, b, snrs):
    xs = [R(v, b, s)['er'] for s in snrs]
    return '%s–%s' % (er_txt(min(xs)), er_txt(max(xs)))


CCSDS_VERDICT = (
    'RESULTS/beam_scan (job 593562, lib 5bfd6e1) ran three beam configurations over SNR on both CCSDS codes (plain H, '
    '%d–%d frame errors per point). The rules that won on the 5G code win here too, though by less '
    'at the low end (5G H_ext, same width: acu · max_unsat at %s of std · min |L| at 3.0–4.5 dB). acu · max_unsat at bw16 is at %s of std · min |L| bw16 on (256,128) at 2.5 / 3.0 / 3.5 / 4.0 dB and at %s on (128,64) at 3.0 / 3.5 / 4.0 / '
    '4.5 dB. Going to bw64 with first_prune_width 256 gives a further %s (256,128) and %s (128,64). At the highest SNR the '
    'three curves give %s on (256,128) at 4.0 dB and %s on (128,64) at 4.5 dB. The bw64 beam beats aSCED-31 at every SNR '
    'where aSCED-31 exists (%s on (256,128) at %s dB, %s on (128,64) at %s dB), but EC R8 + gate stays ahead '
    'everywhere: bw64 is at %s of EC on (256,128) and %s on (128,64), at eff× %s (256,128) and %s (128,64) against EC\'s effort '
    '(EC has a plain-BP first stage, so this is like for like). The aSCED-31 curves run their ensemble on every frame; on '
    '(256,128) aSCED-31 was also measured with a plain-BP first stage (NMS 0.75, 32 iterations): the bw64 beam\'s effort '
    '(%s at %s dB) is %s× that of aSCED-31 behind the BP-fail gate (%s) and %s× behind the 8-iteration gate (%s). Against its '
    'own std bw16 baseline the bw64 beam\'s effort is eff× %s on (256,128) and %s on (128,64) at the same SNRs, likely '
    'because it runs more paths per round but fewer frames fail, and failing frames run up to max_it. On (128,64) the bw64 beam is still %s above the ML curve at %s dB (ML from the TikZ figure, 50 '
    'frame errors per point).') % (
    min(q['fe'] for cd in CCODES for v in SCANV for q in curves[SCAN[cd, v]]['pts']),
    max(q['fe'] for cd in CCODES for v in SCANV for q in curves[SCAN[cd, v]]['pts']), rl(BEST['Hext'], BSTD['Hext']),
    rl_snr(SCAN['CCSDS256', 'acu16'], SCAN['CCSDS256', 'std16'], CS_SNRS['CCSDS256']),
    rl_snr(SCAN['CCSDS128', 'acu16'], SCAN['CCSDS128', 'std16'], CS_SNRS['CCSDS128']),
    rl_snr(SCAN['CCSDS256', 'acu64'], SCAN['CCSDS256', 'acu16'], CS_SNRS['CCSDS256']),
    rl_snr(SCAN['CCSDS128', 'acu64'], SCAN['CCSDS128', 'acu16'], CS_SNRS['CCSDS128']),
    chain('CCSDS256', 4.0), chain('CCSDS128', 4.5),
    rl_snr(SCAN['CCSDS256', 'acu64'], CREF['CCSDS256', 'aSCED'], CS_ASC['CCSDS256']),
    ' / '.join('%.1f' % s for s in CS_ASC['CCSDS256']),
    rl_snr(SCAN['CCSDS128', 'acu64'], CREF['CCSDS128', 'aSCED'], CS_ASC['CCSDS128']),
    ' / '.join('%.1f' % s for s in CS_ASC['CCSDS128']),
    ' / '.join('%.1f×' % R(SCAN['CCSDS256', 'acu64'], CREF['CCSDS256', 'EC'], s)['r'] for s in CS_SNRS['CCSDS256']),
    ' / '.join('%.1f×' % R(SCAN['CCSDS128', 'acu64'], CREF['CCSDS128', 'EC'], s)['r'] for s in CS_SNRS['CCSDS128']),
    er_rng(SCAN['CCSDS256', 'acu64'], CREF['CCSDS256', 'EC'], CS_SNRS['CCSDS256']),
    er_rng(SCAN['CCSDS128', 'acu64'], CREF['CCSDS128', 'EC'], CS_SNRS['CCSDS128']),
    ' / '.join(eff_txt(pt(SCAN['CCSDS256', 'acu64'], s)['eff']) for s in CS_SNRS['CCSDS256']),
    ' / '.join('%.1f' % s for s in CS_SNRS['CCSDS256']),
    ' / '.join(er_txt(x) for x in gr(SCAN['CCSDS256', 'acu64'], 'bpfail', CS_SNRS['CCSDS256'], 'CCSDS256')), gsl('CCSDS256', 'bpfail', CS_SNRS['CCSDS256']),
    ' / '.join(er_txt(x) for x in gr(SCAN['CCSDS256', 'acu64'], 'it8', CS_SNRS['CCSDS256'], 'CCSDS256')), gsl('CCSDS256', 'it8', CS_SNRS['CCSDS256']),
    ' / '.join(er_txt(R(SCAN['CCSDS256', 'acu64'], SCAN['CCSDS256', 'std16'], s)['er']) for s in CS_SNRS['CCSDS256']),
    ' / '.join(er_txt(R(SCAN['CCSDS128', 'acu64'], SCAN['CCSDS128', 'std16'], s)['er']) for s in CS_SNRS['CCSDS128']),
    ' / '.join('%.0f×' % R(SCAN['CCSDS128', 'acu64'], CREF['CCSDS128', 'ML'], s)['r'] for s in CS_ML),
    ' / '.join('%.1f' % s for s in CS_ML))


# ---------------------------------------------------------------- EC exploration split rule (RESULTS/ec_split, job 593666)
EC_SNRS = (3.5, 4.0, 4.5)
EC_PCMS = ('H', 'Hext')
EC_COMPS = ('dflt', 'normonly')
EC_SPLITS = ('minllr', 'maxunsat', 'stateFirst')   # minllr = the reference runs (default min-|L| exploration split)
EC_COMP_LAB = {'dflt': 'max |L| completion', 'normonly': 'normal-only completion'}
EC_SPLIT_LAB = {'minllr': 'min |L| split (reference)', 'maxunsat': 'max_unsat split', 'stateFirst': 'state VNs first'}
EC_REF_DIRS = {('H', 'dflt'): ('noir', ('0002', '0003', '0004')), ('H', 'normonly'): ('noir', ('0006', '0007', '0008')),
               ('Hext', 'dflt'): ('oracle_ec_combo', ('0001', '0002', '0003')),
               ('Hext', 'normonly'): ('oracle_ec_combo', ('0014', '0015', '0016'))}
EC_REF_JOB = {'noir': 'noir, job 589072, lib 03f759c', 'oracle_ec_combo': 'oracle_ec_combo, job 577110, lib 03f759c'}
EC_CFG_KEYS = ('ec_explore_rounds', 'ec_chunks', 'ec_decim_iters', 'ec_initial_iters', 'ec_max_retries', 'ec_hard_decimation',
               'ec_settle_iters', 'ec_decim_schedule', 'ec_decim_first_step', 'ec_decim_growth', 'ec_explore_after_initial',
               'ec_initial_gate', 'ec_initial_gate_threshold', 'ec_explore_start', 'decimation_policy',
               'ec_decim_degree_alpha', 'ec_decim_degree_norm', 'beam_width')
ECP = {}   # (pcm, comp, split, snr) -> dict(src, fer, fe, n, eff, share)
for pcm in EC_PCMS:
    for comp in EC_COMPS:
        sub, tasks = EC_REF_DIRS[pcm, comp]
        mid = '_normonly_a0.5_extr' if comp == 'normonly' else ''
        for i, snr in enumerate(EC_SNRS):
            for split in EC_SPLITS:
                if split == 'minllr':
                    src, r = load_res(sub, tasks[i] + '_*')
                    assert r['tag'].endswith('ec_R8_sg_gi8' + mid) and (sub == 'oracle_ec_combo' or r['pcm'] == 'H'), src
                else:
                    src, r = load_res('ec_split', '*_%s_ec_R8_sg_gi8%s_%s_snr%g' % (pcm, mid, split, snr))
                    assert r['pcm'] == ('H' if pcm == 'H' else 'H_ext') and r['architecture'] == 'explore_complete', src
                    want = ('max_unsat', 'none', False) if split == 'maxunsat' else ('min_abs_llr', 'stateFirst', True)
                    assert (r['split_policy'], r['split_mask'], r['split_options']['split_priority_set']) == want, src
                assert abs(r['snr'] - snr) < 1e-9 and abs(r['fer'] - r['errors'] / r['trials']) < 1e-12, src
                assert r['errors'] >= MIN_FE, src   # page policy: only >= 200 FE points are results
                cnt = (r.get('oracle') or {}).get('all_splits_by_vn_type')
                ECP[pcm, comp, split, snr] = dict(src=src, fer=r['fer'], fe=r['errors'], n=r['trials'],
                                                  eff=r['average_beam_search_effort'], cfg=tuple(r.get(k) for k in EC_CFG_KEYS),
                                                  share=[c / sum(cnt) for c in cnt] if cnt and sum(cnt) else None)
# same EC config apart from the split rule (completion differs only between dflt and normonly)
for pcm in EC_PCMS:
    for comp in EC_COMPS:
        assert len({ECP[pcm, comp, sp, s]['cfg'] for sp in EC_SPLITS for s in EC_SNRS}) == 1, (pcm, comp)
assert min(ECP[k]['fe'] for k in ECP if k[2] != 'minllr') >= 300


def ecr(pcm, comp, split, snr, bpcm=None, bcomp=None, bsplit='minllr'):
    a = ECP[pcm, comp, split, snr]
    b = ECP[bpcm or pcm, bcomp or comp, bsplit, snr]
    r = a['fer'] / b['fer']
    return dict(r=r, s=r * math.sqrt(1.0 / a['fe'] + 1.0 / b['fe']), er=a['eff'] / b['eff'])


def ecl(pcm, comp, split, **kw):
    return ' / '.join('%.2f' % ecr(pcm, comp, split, s, **kw)['r'] for s in EC_SNRS)


def ecf(pcm, comp, split):
    return ' / '.join(fer_txt(ECP[pcm, comp, split, s]['fer']) for s in EC_SNRS)


def ecsh(pcm, comp, split, k, snr=3.5):
    return ECP[pcm, comp, split, snr]['share'][VT.index(k)]


EC_ER = [ecr(p, c, sp, s)['er'] for p in EC_PCMS for c in EC_COMPS for sp in ('maxunsat', 'stateFirst') for s in EC_SNRS]
assert 0.98 < min(EC_ER) and max(EC_ER) < 1.02, EC_ER   # "effort unchanged", page text: within 2%
# claims of the verdict
for p in EC_PCMS:
    for c in EC_COMPS:
        for s in EC_SNRS:
            assert ecr(p, c, 'stateFirst', s)['r'] > 1.5, (p, c, s)
            assert ECP[p, c, 'stateFirst', s]['share'][VT.index('state')] == 1.0
for s in EC_SNRS:
    assert ecr('H', 'dflt', 'maxunsat', s)['r'] < 1 and ecr('H', 'normonly', 'maxunsat', s)['r'] < 1
EC_BEST = ('H', 'normonly', 'maxunsat')
for s in EC_SNRS:   # best new EC is the lowest FER of all 12 rows at 4.5 dB; ties elsewhere are stated with numbers
    pass
assert min(ECP[k]['fer'] for k in ECP if k[3] == 4.5) == ECP[EC_BEST + (4.5,)]['fer']
hx = {c: [ecr('H', c, 'maxunsat', s, bpcm='Hext', bsplit='maxunsat') for s in EC_SNRS] for c in EC_COMPS}
h_vs_ext_old = [ecr('H', 'dflt', 'maxunsat', s, bpcm='Hext', bsplit='minllr') for s in EC_SNRS]
hold = [ecr('H', 'dflt', 'minllr', s, bpcm='Hext') for s in EC_SNRS]
best_vs_prev = [ecr('H', 'normonly', 'maxunsat', s, bpcm='Hext', bcomp='normonly', bsplit='minllr') for s in EC_SNRS]
worst_hx = max(((c, s, hx[c][i]) for c in EC_COMPS for i, s in enumerate(EC_SNRS)), key=lambda t: t[2]['r'])


def lst(ds, sig=False):
    if sig:
        return ' / '.join('%s±%.2f' % (fx(d['r']), d['s']) for d in ds)
    return ' / '.join('%.2f' % d['r'] for d in ds)


EC_INTRO = (
    'Explore-then-complete (R8 explore rounds, gate after 8 iterations, settle 10, geometric decimation 2 × 1.5) with '
    'only the exploration split rule changed: max_unsat (split on the VN in the most unsatisfied checks) or state VNs '
    'first (min |L| with split_priority on the 22 state VNs). Ratios are against the same PCM and completion with the '
    'default min-|L| split, at 3.5 / 4.0 / 4.5 dB. All %d new points have %d–%d frame errors. Effort does not change: '
    'eff× %.2f–%.2f against the references.') % (
    sum(1 for k in ECP if k[2] != 'minllr'), min(ECP[k]['fe'] for k in ECP if k[2] != 'minllr'),
    max(ECP[k]['fe'] for k in ECP if k[2] != 'minllr'), min(EC_ER), max(EC_ER))
EC_POINTS = [
    ('max_unsat removes the plain-H penalty; the IR VNs add nothing on top.',
     'Under min |L|, plain H was at %s of H_ext (max |L| completion). max_unsat brings plain H to %s of its min-|L| '
     'reference (max |L| completion) and %s (normal-only), H_ext only to %s and %s. Plain H with max_unsat (%s) now matches the earlier H_ext '
     'reference (%s), at %s of it. Under max_unsat, H against H_ext is %s (max |L|) and %s (normal-only); the one '
     'point above 1 by more than 1σ is %s at %.1f dB (%s completion). So the earlier H_ext benefit came from compensating the poor '
     'min-|L| split rule.' % (
         lst(hold), ecl('H', 'dflt', 'maxunsat'), ecl('H', 'normonly', 'maxunsat'), ecl('Hext', 'dflt', 'maxunsat'),
         ecl('Hext', 'normonly', 'maxunsat'), ecf('H', 'dflt', 'maxunsat'), ecf('Hext', 'dflt', 'minllr'),
         lst(h_vs_ext_old), lst(hx['dflt']), lst(hx['normonly']), '%s±%.2f' % (fx(worst_hx[2]['r']), worst_hx[2]['s']), worst_hx[1],
         EC_COMP_LAB[worst_hx[0]].replace(' completion', ''))),
    ('Forcing the state VNs first is much worse, so the IR benefit was not steering splits onto state VNs.',
     'State VNs first is at %s (H, max |L|), %s (H, normal-only), %s (H_ext, max |L|) and %s (H_ext, normal-only) '
     'of the reference; all its splits land on state VNs. Under min |L| the state VNs get %s of the splits on H and '
     '%s on H_ext (where %s go to IR VNs), so H_ext did not steer more splits onto state VNs either. max_unsat puts %s '
     '(H) and %s (H_ext) of its splits on state VNs at 3.5 dB: a mix helps, all-state hurts. The hypothesis that the '
     'IR VNs helped EC by steering splits onto the state VNs is refuted.' % (
         ecl('H', 'dflt', 'stateFirst'), ecl('H', 'normonly', 'stateFirst'), ecl('Hext', 'dflt', 'stateFirst'),
         ecl('Hext', 'normonly', 'stateFirst'), pct(ecsh('H', 'dflt', 'minllr', 'state')),
         pct(ecsh('Hext', 'dflt', 'minllr', 'state')), pct(ecsh('Hext', 'dflt', 'minllr', 'ir')),
         pct(ecsh('H', 'dflt', 'maxunsat', 'state')), pct(ecsh('Hext', 'dflt', 'maxunsat', 'state')))),
    ('Best EC is now plain H, normal-only completion, max_unsat split.',
     'FER %s at 3.5 / 4.0 / 4.5 dB, against %s for the previous best (H_ext, normal-only, min |L|; the "best EC" '
     'reference elsewhere on this page): %s, i.e. %.0f%% lower at 3.5 dB and a tie above, at eff× %s since plain H '
     'has fewer VNs.' % (
         ecf(*EC_BEST), ecf('Hext', 'normonly', 'minllr'), lst(best_vs_prev, True), 100 * (1 - best_vs_prev[0]['r']),
         ' / '.join('%.2f' % d['er'] for d in best_vs_prev))),
]
assert abs(best_vs_prev[1]['r'] - 1) < 1.5 * best_vs_prev[1]['s'] and abs(best_vs_prev[2]['r'] - 1) < 1.5 * best_vs_prev[2]['s']
assert best_vs_prev[0]['r'] < 1 - 2 * best_vs_prev[0]['s']
for c in EC_COMPS:   # "matches": no H/H_ext point under max_unsat is more than 2.5 sigma from 1
    for d in hx[c]:
        assert abs(d['r'] - 1) < 2.5 * d['s'], (c, d)
assert sum(1 for c in EC_COMPS for d in hx[c] if d['r'] > 1 + d['s']) == 1


def ec_verdict_html():
    return '<p>%s</p><ul class="plain">%s</ul>' % (
        E(EC_INTRO), ''.join('<li><strong>%s</strong> %s</li>' % (E(a), E(b)) for a, b in EC_POINTS))


def ec_table_html():
    out = ['<table class="lb"><thead><tr><th>Configuration</th>']
    out.extend('<th>%.1f dB</th>' % s for s in EC_SNRS)
    out.append('<th>Effort 3.5 / 4.0 / 4.5</th><th>Split share N / S / IR at 3.5 dB</th></tr></thead><tbody>')
    for pcm in EC_PCMS:
        for comp in EC_COMPS:
            for split in EC_SPLITS:
                isref = split == 'minllr'
                key = (pcm, comp, split)
                cls = 'ref' if isref else ('hl' if key == EC_BEST else '')
                srcs = [ECP[key + (s,)]['src'].split('/', 1)[1] for s in EC_SNRS]
                if isref:
                    sub = 'reference: %s (%s)' % (', '.join(x.split('/')[1][:4] for x in srcs), EC_REF_JOB[srcs[0].split('/')[0]])
                else:
                    sub = 'RESULTS/ec_split %s (job 593666, lib 5bfd6e1)' % ', '.join(x.split('/')[1][:4] for x in srcs)
                pill = ' <span class="pill good">best EC</span>' if key == EC_BEST else ''
                out.append('<tr class="%s"><td><span class="lbname">%s · %s · %s</span>%s<div class="lbsub">%s</div></td>' % (
                    cls, 'plain H' if pcm == 'H' else 'H_ext', EC_COMP_LAB[comp], EC_SPLIT_LAB[split], pill, E(sub)))
                for s in EC_SNRS:
                    q = ECP[key + (s,)]
                    if isref:
                        rt = '<div class="rt">×1</div>'
                    else:
                        r = ecr(pcm, comp, split, s)
                        cl = 'good' if r['r'] < 1 - r['s'] else ('bad' if r['r'] > 1 + r['s'] else '')
                        rt = '<div class="rt %s">%s±%.2f</div>' % (cl, fx(r['r']), r['s'])
                    out.append('<td><div class="fer">%s</div>%s<div class="eff">%d FE</div></td>' % (fer_txt(q['fer']), rt, q['fe']))
                effs = ' / '.join(eff_txt(ECP[key + (s,)]['eff']) for s in EC_SNRS)
                er = '' if isref else '<div class="eff">eff× %s</div>' % ' / '.join('%.2f' % ecr(pcm, comp, split, s)['er'] for s in EC_SNRS)
                sh = ECP[key + (3.5,)]['share']
                if sh:
                    bar = ''.join('<span class="seg-%s" style="width:%.1f%%"></span>' % (k, 100 * x) for k, x in zip(VT, sh) if x > 0)
                    shc = ('<td><div class="sharebar" role="img" aria-label="normal %s, state %s, IR %s">%s</div>'
                           '<div class="sharenum">%s / %s / %s</div></td>') % (
                        pct(sh[0]), pct(sh[1]), pct(sh[2]), bar, pct(sh[0]), pct(sh[1]), pct(sh[2]))
                else:
                    shc = '<td class="na">–</td>'
                out.append('<td><div class="fer">%s</div>%s</td>%s</tr>' % (effs, er, shc))
    out.append('</tbody></table>')
    return ''.join(out)


# ---------------------------------------------------------------- 5G beam-width scan (job 593562), summary for "Next"
BS = {}
BS_DIR = {}
for task in range(1, 81):
    sdir, r = load_res('beam_scan', '%04d_*' % task)
    assert r['errors'] >= MIN_FE, sdir
    BS[r['tag'], r['snr']] = r
    BS_DIR[r['tag'], r['snr']] = (sdir, task)
BS_MINFE = min(r['errors'] for r in BS.values())


def bsr(pcm, bw, fpw, b_bw=16, b_fpw=16, key='fer'):
    out = []
    for s in S4:
        a, b = BS['%s_bw%d_acu_maxunsat_fpw%d' % (pcm, bw, fpw), s], BS['%s_bw%d_acu_maxunsat_fpw%d' % (pcm, b_bw, b_fpw), s]
        out.append(a['fer'] / b['fer'] if key == 'fer' else a['average_beam_search_effort'] / b['average_beam_search_effort'])
    return out


def rr(xs):
    return '%.2f–%.2f' % (min(xs), max(xs))


for pcm in ('H', 'Hext'):   # the bw16 fpw16 scan row repeats RESULTS/beam_rules acu + max_unsat (same config, same lib)
    for s in S4:
        a, b = BS['%s_bw16_acu_maxunsat_fpw16' % pcm, s], pt(BEST[pcm], s)
        assert abs(a['fer'] / b['fer'] - 1) < 3 * (a['fer'] / b['fer']) * math.sqrt(1 / a['errors'] + 1 / b['fe']), (pcm, s)
for pcm in ('H', 'Hext'):   # "bw128 and bw256 add little" over bw64 fpw256
    for bw in (128, 256):
        for f in (bw, 4 * bw):
            assert min(bsr(pcm, bw, f, 64, 256)) > 0.85, (pcm, bw, f)
asc_bw64 = []
for s in S4:
    a = BS['Hext_bw64_acu_maxunsat_fpw256', s]
    asc_bw64.append(a['fer'] / pt(ASCED, s)['fer'])
# ---------------------------------------------------------------- figure-only curves (inline figures + pick-any mode)
# kind 'fig': read directly from RESULTS (not in the inventory); each point carries its source dir and a short info line.
import glob
import re


def fig_curve(cid, label, desc, pcm, sweep, pts, beam=True, cg=None, code='5G'):
    assert cid not in curves, cid
    for q in pts:
        assert q['fe'] >= MIN_FE, (cid, q)   # page policy: only >= 200 FE points are results
    curves[cid] = dict(id=cid, kind='fig', sweep=sweep, tag=cid, code=code, pcm=pcm, cg=cg, label=label, desc=desc,
                       cfg=None, pts=sorted(pts, key=lambda q: q['x']), epochs=set(), commits=set(), beam=beam)
    return cid


# ---------------------------------------------------------------- stopping rule: more codewords vs early stop
# RESULTS/beam_tc: job 593702 (tc2d / tc4d / tc8d, tasks 0001-0048) and job 593760 (early-stop confirmation, tasks
# 0049-0064), lib feature/beam-tc-earlystop via .venv-tce (sweeps/beamtc_array.sbatch); all new options default-off.
# tc1 = the same configs in RESULTS/beam_scan (job 593562, different random frames).
TC_LIB = 'feature/beam-tc-earlystop (.venv-tce; branch head 2d1379e)'
TC_CFGS = (('H', 64, 256), ('Hext', 64, 256), ('H', 16, 64), ('Hext', 16, 64))
HB, XB, H16, X16 = TC_CFGS
TC_RULES = ('tc1', 'tc2d', 'tc4d', 'tc8d', 'esD5K5', 'esD6K5')
TC_TCS = TC_RULES[:4]
TC_RULE_LAB = {'tc1': 'tc1 (first codeword)', 'tc2d': 'tc2 distinct', 'tc4d': 'tc4 distinct', 'tc8d': 'tc8 distinct',
               'esD5K5': 'early stop D/L_c ≤ 5, K=5', 'esD6K5': 'early stop D/L_c ≤ 6, K=5'}
TC_RULE_DESC = {
    'tc1': 'stop at the first converged codeword (target_converged 1)',
    'tc2d': 'collect 2 distinct converged codewords, output the min-discrepancy one (runs to the 200-round budget if fewer are found)',
    'tc4d': 'collect 4 distinct converged codewords, output the min-discrepancy one (runs to the 200-round budget if fewer are found)',
    'tc8d': 'collect 8 distinct converged codewords, output the min-discrepancy one (runs to the 200-round budget if fewer are found)',
    'esD5K5': 'after the first convergence run up to 5 more rounds; stop as soon as a converged codeword has D/L_c ≤ 5; output the min-D codeword',
    'esD6K5': 'after the first convergence run up to 5 more rounds; stop as soon as a converged codeword has D/L_c ≤ 6; output the min-D codeword'}


def tc_cfg_lab(cfg):
    return '%s bw%d fpw%d' % (PCML[cfg[0]], cfg[1], cfg[2])


TC_EXPECTED = {cfg + (rule, s) for cfg in TC_CFGS for rule in ('tc2d', 'tc4d', 'tc8d') for s in S4}
TC_EXPECTED |= {cfg + ('esD5K5', s) for cfg in (X16, XB, HB) for s in S4}
TC_EXPECTED |= {XB + ('esD6K5', s) for s in S4}
TC_NAME = re.compile(r'^(\d{4})_(H|Hext)_bw(\d+)_acu_maxunsat_fpw(\d+)_(tc\dd|esD\dK\d)_snr([\d.]+)$')


def tc_rec(r, sdir, task, job):
    oc = r['oracle']['outcome_counts']
    sc = r['oracle']['survived_not_found_subcause_counts']
    assert oc['ML_ERROR'] + oc['PRUNED'] + oc['SURVIVED_NOT_FOUND'] + oc.get('FOUND_NOT_SELECTED', 0) == r['errors'], sdir
    assert sum(sc.values()) == oc['SURVIVED_NOT_FOUND'] and not sc.get('other'), sdir
    assert abs(r['fer'] - r['errors'] / r['trials']) < 1e-12, sdir
    return dict(src=sdir, row=task, job=job, fer=r['fer'], fe=r['errors'], n=r['trials'], eff=r['average_beam_search_effort'],
                lat=r['average_beam_search_latency'], ml=oc['ML_ERROR'], pr=oc['PRUNED'], snf=oc['SURVIVED_NOT_FOUND'],
                fns=oc.get('FOUND_NOT_SELECTED', 0), alive=sc['alive_at_convergence_stop'], fw=sc['frozen_wrong'],
                mi=sc['max_iter'])


TCP = {}          # (pcm, bw, fpw, rule, snr) -> record
TC_RUNNING = []   # (key, dir): no result.json yet
TC_LOW = []       # (key, dir, FE): finished below 200 FE (not counted)
_seen = set()
for d in sorted(glob.glob(os.path.join(RES, 'beam_tc', '*'))):
    if not os.path.isdir(d):
        continue
    m = TC_NAME.match(os.path.basename(d))
    assert m, d
    task = int(m.group(1))
    key = (m.group(2), int(m.group(3)), int(m.group(4)), m.group(5), float(m.group(6)))
    assert key in TC_EXPECTED and key not in _seen, d
    _seen.add(key)
    sdir = os.path.relpath(d, WT)
    if not os.path.exists(os.path.join(d, 'result.json')):
        TC_RUNNING.append((key, sdir))
        continue
    with open(os.path.join(d, 'result.json')) as fh:
        r = json.load(fh)
    assert r['pcm'] == ('H' if key[0] == 'H' else 'H_ext') and int(r['beam_width']) == key[1], sdir
    assert int(r['first_prune_width']) == key[2] and abs(r['snr'] - key[4]) < 1e-9, sdir
    assert (r['prune_timing'], r['score_policy'], r['split_policy'], r['mask'], str(r['split_top_k'])) == (
        'after_chunk', 'unsat_checks', 'max_unsat', 'all', '1'), sdir
    so, rule = r['stop_options'], key[3]
    if rule.startswith('tc'):
        assert (so['target_converged'], so['target_converged_distinct'], so['stop_extra_rounds']) == (int(rule[2]), True, 0), sdir
        assert so['accept_max_discrepancy'] < 0, sdir
    else:
        lc = 2 * 10 ** (key[4] / 10)   # L_c of the README (D/L_c in channel-amplitude units)
        assert (so['target_converged'], so['target_converged_distinct'], so['stop_extra_rounds']) == (64, True, int(rule[5])), sdir
        assert abs(so['accept_max_discrepancy'] - int(rule[3]) * lc) < 1e-4, sdir
    if r['errors'] < MIN_FE:
        TC_LOW.append((key, sdir, r['errors']))
        continue
    TCP[key] = tc_rec(r, sdir, task, '593702' if task <= 48 else '593760')
assert _seen == TC_EXPECTED, sorted(TC_EXPECTED - _seen)
for cfg in TC_CFGS:
    for s in S4:
        tag = '%s_bw%d_acu_maxunsat_fpw%d' % cfg
        sdir, task = BS_DIR[tag, s]
        r = BS[tag, s]
        assert (r['prune_timing'], r['score_policy'], r['split_policy']) == ('after_chunk', 'unsat_checks', 'max_unsat'), sdir
        TCP[cfg + ('tc1', s)] = tc_rec(r, sdir, task, '593562')
TC_PENDING = sorted([(k, s_, 'running') for k, s_ in TC_RUNNING] + [(k, s_, '%d FE' % fe) for k, s_, fe in TC_LOW])
TC_PENDING_KEYS = {k for k, _, _ in TC_PENDING}

TCC = {}
for cfg in TC_CFGS:
    pcm_full = 'H' if cfg[0] == 'H' else 'H_ext'
    for rule in TC_RULES:
        pts = []
        for s in S4:
            v = TCP.get(cfg + (rule, s))
            if v is None:
                continue
            pts.append(dict(x=s, fer=v['fer'], fe=v['fe'], n=v['n'], eff=v['eff'], lat=v['lat'], src=v['src'],
                            info='row %04d · job %s · oracle over the %d frame errors: ML_ERROR %d, PRUNED %d, SNF %d '
                                 '(alive at stop %d, frozen_wrong %d, max_iter %d)' % (
                                     v['row'], v['job'], v['fe'], v['ml'], v['pr'], v['snf'], v['alive'], v['fw'], v['mi'])))
        if not pts:
            continue
        TCC[cfg, rule] = fig_curve(
            'tc:%s:bw%d:fpw%d:%s' % (cfg + (rule,)), '%s · %s' % (tc_cfg_lab(cfg), TC_RULE_LAB[rule]),
            '%s · acu · max_unsat · all VNs · bw%d · first_prune_width %d · %s. %s' % (
                PCML[cfg[0]], cfg[1], cfg[2], TC_RULE_DESC[rule],
                'RESULTS/beam_scan (job 593562, lib 5bfd6e1)' if rule == 'tc1' else 'RESULTS/beam_tc, lib ' + TC_LIB),
            pcm_full, 'beam_scan (5G)' if rule == 'tc1' else 'beam_tc', pts, cg=curves[BEST[cfg[0]]]['cg'])

# EC split-rule curves (RESULTS/ec_split + their references) for the EC figure and the best-EC reference line
ECC = {}
for pcm in EC_PCMS:
    for comp in EC_COMPS:
        for split in EC_SPLITS:
            pts = []
            for s in EC_SNRS:
                q = ECP[pcm, comp, split, s]
                sh = q['share']
                pts.append(dict(x=s, fer=q['fer'], fe=q['fe'], n=q['n'], eff=q['eff'], lat=None, src=q['src'],
                                info=('exploration split share normal / state / IR %s / %s / %s' % (pct(sh[0]), pct(sh[1]), pct(sh[2])))
                                if sh else ''))
            ECC[pcm, comp, split] = fig_curve(
                'ec:%s:%s:%s' % (pcm, comp, split),
                '%s · %s · %s' % (PCML[pcm], EC_COMP_LAB[comp], EC_SPLIT_LAB[split].replace(' (reference)', '')),
                'explore-then-complete R8 + gate (>8 it) + settle 10 + geometric decimation 2 × 1.5 · %s · %s · %s' % (
                    PCML[pcm], EC_COMP_LAB[comp], EC_SPLIT_LAB[split]),
                'H' if pcm == 'H' else 'H_ext', 'ec_split' if split != 'minllr' else 'ec_split references', pts, beam=False)
ECBEST = ECC[EC_BEST]
curves[ECBEST]['label'] = 'best EC (plain H, normal-only, max_unsat)'
REF_STYLES[ECBEST] = dict(color='--ink-2', dash='2 3', width=1.6)
# ref:ec_best (H_ext, normal-only, min |L|) is the same files as ec:Hext:normonly:minllr at 3.5-4.5 dB
for s in EC_SNRS:
    assert pt(EC, s)['fe'] == pt(ECC['Hext', 'normonly', 'minllr'], s)['fe'], s


# ---------------------------------------------------------------- key numbers of the stopping-rule section
def tq(cfg, rule, s):
    return TCP.get(cfg + (rule, s))


def tcr(cfg, rule, brule, s, bcfg=None):
    a, b = tq(cfg, rule, s), tq(bcfg or cfg, brule, s)
    r = a['fer'] / b['fer']
    return dict(r=r, s=r * math.sqrt(1.0 / a['fe'] + 1.0 / b['fe']), er=a['eff'] / b['eff'])


def asc(cfg, rule, s):
    return tq(cfg, rule, s)['fer'] / pt(ASCED, s)['fer']


def sl(vals, fmt='%.2f'):
    return ' / '.join(fmt % v for v in vals)


def tc_snrs(cfg, rule):
    return [s for s in S4 if tq(cfg, rule, s) is not None]


def effl(cfg, rule, snrs=S4):
    return ' / '.join(eff_txt(tq(cfg, rule, s)['eff']) for s in snrs)


def share_of(v, *keys):
    return sum(v[k] for k in keys) / v['fe']


for cfg, rule in ((HB, 'tc1'), (HB, 'tc8d'), (HB, 'esD5K5'), (XB, 'tc1'), (XB, 'esD5K5')):   # the key message needs them
    assert tc_snrs(cfg, rule) == list(S4), (cfg, rule)
S3 = (3.0, 3.5, 4.0)
es_tc8_h = [tcr(HB, 'esD5K5', 'tc8d', s) for s in S4]
for d in es_tc8_h[:3]:   # "matches tc8 at 3.0-4.0 dB": within 2 sigma
    assert abs(d['r'] - 1) < 2 * d['s'], d
assert es_tc8_h[3]['r'] - 1 > 3 * es_tc8_h[3]['s']   # the 4.5 dB gap is significant
XB8 = tc_snrs(XB, 'tc8d')
es_tc8_x = [tcr(XB, 'esD5K5', 'tc8d', s) for s in XB8]
eff_gain_h = [1 / d['er'] for d in es_tc8_h[:3]]
assert 15 < min(eff_gain_h) and max(eff_gain_h) < 100, eff_gain_h
# oracle shift: tc8 turns survived-not-found errors into PRUNED / ML_ERROR on every config and SNR it has
for cfg in TC_CFGS:
    for s in tc_snrs(cfg, 'tc8d'):
        a, b = tq(cfg, 'tc1', s), tq(cfg, 'tc8d', s)
        assert share_of(b, 'snf') < 0.5 * share_of(a, 'snf') and share_of(b, 'ml', 'pr') > share_of(a, 'ml', 'pr'), (cfg, s)
# bw16: PRUNED already dominates the tc1 errors, so tc>1 gains less than at bw64
for p16, p64 in ((H16, HB), (X16, XB)):
    for s in S4:
        assert share_of(tq(p16, 'tc1', s), 'pr') > 3 * share_of(tq(p64, 'tc1', s), 'pr'), (p16, s)
    for s in set(tc_snrs(p16, 'tc8d')) & set(tc_snrs(p64, 'tc8d')):
        assert tcr(p16, 'tc8d', 'tc1', s)['r'] > tcr(p64, 'tc8d', 'tc1', s)['r'], (p16, s)
pr16 = [share_of(tq(c, 'tc1', s), 'pr') for c in (H16, X16) for s in S4]
pr64 = [share_of(tq(c, 'tc1', s), 'pr') for c in (HB, XB) for s in S4]
snf64 = [share_of(tq(c, 'tc1', s), 'snf') for c in (HB, XB) for s in S4]


def tc8gain(cfg):
    return [tcr(cfg, 'tc8d', 'tc1', s)['r'] for s in tc_snrs(cfg, 'tc8d')]


def tc8gain_txt(cfg):
    return '%s at %s dB' % (sl(tc8gain(cfg)), sl(tc_snrs(cfg, 'tc8d'), '%.1f'))


# early stop vs the best EC decoders
EC3 = tuple(s for s in S4 if pt(EC, s) is not None)
assert EC3 == S4


def vs_ec(cfg, rid, snrs):
    out = []
    for s in snrs:
        a, b = tq(cfg, 'esD5K5', s), pt(rid, s)
        r = a['fer'] / b['fer']
        out.append(dict(r=r, s=r * math.sqrt(1.0 / a['fe'] + 1.0 / b['fe']), eg=b['eff'] / a['eff']))
    return out


ecx_x = vs_ec(XB, EC, S4)
ecx_h = vs_ec(HB, EC, S4)
ecb_x = vs_ec(XB, ECBEST, EC_SNRS)
ecb_h = vs_ec(HB, ECBEST, EC_SNRS)
for lst_ in (ecx_x, ecx_h, ecb_x, ecb_h):   # EC is ahead from 3.5 dB on, by less than 3x; beam effort lower everywhere
    for d in lst_:
        assert d['eg'] > 5, d
    for d in lst_[-3:]:
        assert 1 < d['r'] < 3, d


def rr2(ds, k='r', fmt='%.2f'):
    xs = [d[k] for d in ds]
    return (fmt + '–' + fmt) % (min(xs), max(xs))


# feature separability + rule replays from RESULTS/beam_earlystop/README.md (offline analysis of the diag run)
ES_README = os.path.join(RES, 'beam_earlystop', 'README.md')
with open(ES_README) as fh:
    ES_MD = fh.read()


def md_tables(txt):
    """markdown tables -> list of (header, rows); pipes inside the first cell (e.g. min|LLR|) are merged back."""
    out, cur = [], None
    for line in txt.splitlines():
        if line.startswith('|'):
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if cur is None:
                cur = [cells, []]
                continue
            if set(''.join(cells)) <= set('-: '):
                continue
            n = len(cur[0])
            if len(cells) > n:
                cells = ['|'.join(cells[:len(cells) - n + 1])] + cells[len(cells) - n + 1:]
            assert len(cells) == n, line
            cur[1].append(cells)
        elif cur is not None:
            out.append(tuple(cur))
            cur = None
    if cur is not None:
        out.append(tuple(cur))
    return out


ES_TABLES = md_tables(ES_MD)
FEAT_HDR, FEAT_ROWS = [t for t in ES_TABLES if t[0][0].startswith('feature at first convergence')][0]
RPL_HDR, RPL_ROWS = [t for t in ES_TABLES if t[0][0].startswith('rule (FER / tc=1')][0]
assert FEAT_HDR[1:] == RPL_HDR[1:] == ['H_ext bw16 3.5dB', 'H_ext bw16 4dB', 'H_ext bw64 4dB', 'H bw64 4dB'], (FEAT_HDR, RPL_HDR)
FEAT = {row[0]: [float(x) for x in row[1:]] for row in FEAT_ROWS}


def frng(*names):
    xs = [x for n in names for x in FEAT[n]]
    return min(xs), max(xs)


assert 0.98 <= frng('disc_over_Lc')[0] and frng('disc_over_Lc')[1] < 0.995
assert 0.97 <= frng('effort_r1')[0] and frng('effort_r1')[1] < 0.985
assert 0.91 <= frng('r1', 'depth', 'num_active')[0] and frng('r1', 'depth', 'num_active')[1] < 0.965
assert 0.22 <= frng('min_abs_llr_tx', 'min_abs_llr', 'mean_abs_llr')[0] and frng('min_abs_llr_tx', 'min_abs_llr', 'mean_abs_llr')[1] < 0.44
assert FEAT['rounds_since_split'] == [0.5] * 4
assert 'rounds_since_split == 1 always' in ES_MD and 'Taipale-Pursley ML certificate never fires' in ES_MD
FEAT_SHOW = [('disc_over_Lc', 'D/L_c of the first converged codeword (D = Σ|channel LLR| over bits that disagree with the channel hard decision)'),
             ('disc_over_sumabs', 'D / Σ|channel LLR|'),
             ('num_flips', 'bits that disagree with the channel hard decision'),
             ('effort_r1', 'effort (BP iterations) up to the first convergence'),
             ('r1', 'round of the first convergence'), ('depth', 'depth of the first converged path'),
             ('num_active', 'active paths at the first convergence'),
             ('iters_since_split', 'BP iterations since the path\'s last split'),
             ('min_abs_llr_tx', ''), ('min_abs_llr', 'min posterior |LLR|'), ('mean_abs_llr', 'mean posterior |LLR|'),
             ('ndist_r1', ''), ('overridden', ''),
             ('rounds_since_split', 'rounds since the last split: always 1, so "fast convergence after a split" is undefined')]
assert [k for k, _ in FEAT_SHOW] == [r[0] for r in FEAT_ROWS], [r[0] for r in FEAT_ROWS]
RPL_LIB = [r for r in RPL_ROWS if r[0] == 'LIB accept D/L_c<=5 any round, cap K=5']
assert len(RPL_LIB) == 1

ES_POINTS = [
    ('Collecting more codewords helps most at bw64, but is expensive.',
     'Plain H bw64 fpw256: tc8 is at %s of tc1 at 3.0 / 3.5 / 4.0 / 4.5 dB (%s of aSCED-48) with effort %s BP iterations '
     'per frame, against %s for tc1 (%s of aSCED-48). When fewer than tc codewords exist the beam runs to its '
     '200-round budget, which is what makes tc > 1 expensive.' % (
         sl(tc8gain(HB)), sl([asc(HB, 'tc8d', s) for s in S4]), effl(HB, 'tc8d'), effl(HB, 'tc1'),
         sl([asc(HB, 'tc1', s) for s in S4]))),
    ('Early stop (D/L_c ≤ 5, K = 5) matches tc8 on plain H bw64 from 3.0 to 4.0 dB (within 2σ) at %.0f–%.0f× less effort.' % (
        min(eff_gain_h), max(eff_gain_h)),
     'It is at %s of aSCED-48 at 3.0 / 3.5 / 4.0 / 4.5 dB with effort %s, against tc8 at %s with effort %s and tc1 at %s '
     'with effort %s. Early stop / tc8 = %s. The remaining gap is at 4.5 dB (%s of aSCED-48 against %s for tc8, %s), '
     'where the fixed D/L_c threshold accepts the first codeword almost always (effort %s, eff× %s of tc1): an '
     'SNR-scaled threshold is the open item. On H_ext bw64 early stop / tc8 = %s at %s dB; early stop is at %s of aSCED-48 at 3.0 / 3.5 / 4.0 / 4.5 dB with effort %s.' % (
         sl([asc(HB, 'esD5K5', s) for s in S4]), effl(HB, 'esD5K5'), sl([asc(HB, 'tc8d', s) for s in S4]),
         effl(HB, 'tc8d'), sl([asc(HB, 'tc1', s) for s in S4]), effl(HB, 'tc1'),
         ' / '.join('%s±%.2f' % (fx(d['r']), d['s']) for d in es_tc8_h), '%.2f' % asc(HB, 'esD5K5', 4.5),
         '%.2f' % asc(HB, 'tc8d', 4.5), '%s±%.2f' % (fx(es_tc8_h[3]['r']), es_tc8_h[3]['s']),
         eff_txt(tq(HB, 'esD5K5', 4.5)['eff']), '%.2f' % tcr(HB, 'esD5K5', 'tc1', 4.5)['er'],
         ' / '.join('%s±%.2f' % (fx(d['r']), d['s']) for d in es_tc8_x), sl(XB8, '%.1f'), sl([asc(XB, 'esD5K5', s) for s in S4]),
         effl(XB, 'esD5K5')) +
     ' Effort against aSCED-48 with a plain-BP first stage (measured): the plain H early-stop beam uses %s× the effort of '
     'the BP-fail-gated aSCED-48 (%s) and %s× that of the 8-iteration-gated one (%s) at 3.0 / 3.5 / 4.0 / 4.5 dB.' % (
         xl(gr(TCC[HB, 'esD5K5'], 'bpfail'), '%.1f'), gsl('5G', 'bpfail'), xl(gr(TCC[HB, 'esD5K5'], 'it8')), gsl('5G', 'it8'))),
    ('Why it works: the transmitted codeword is usually still alive when tc1 stops.',
     'At bw64, %s of the tc1 frame errors are SURVIVED_NOT_FOUND (SNF: the transmitted path was still in the beam '
     'when decoding stopped). Larger tc turns these into PRUNED (the transmitted path is pruned while the beam keeps '
     'going) and ML_ERROR (a converged codeword closer to the channel than the transmitted one). At bw16, PRUNED is '
     'already %s of the tc1 errors (%s at bw64), so tc > 1 gains less: tc8 / tc1 = %s (plain H bw16) and %s (H_ext '
     'bw16), against %s (plain H bw64) and %s (H_ext bw64).' % (
         '%s–%s' % (pct(min(snf64)), pct(max(snf64))), '%s–%s' % (pct(min(pr16)), pct(max(pr16))),
         '%s–%s' % (pct(min(pr64)), pct(max(pr64))), tc8gain_txt(H16), tc8gain_txt(X16), tc8gain_txt(HB), tc8gain_txt(XB))),
    ('Against the best explore-then-complete decoders, the gap is now at most %.1f× at %.0f–%.0f× lower effort.' % (
        max(d['r'] for d in ecx_x + ecx_h + ecb_x + ecb_h), min(d['eg'] for d in ecx_x + ecx_h + ecb_x + ecb_h),
        max(d['eg'] for d in ecx_x + ecx_h + ecb_x + ecb_h)),
     'H_ext bw64 early stop / best EC (H_ext, normal-only, min |L|) = %s at 3.0 / 3.5 / 4.0 / 4.5 dB, with EC using '
     '%s× the beam\'s effort; plain H bw64 early stop / the same EC = %s (EC effort %s×). Against the new best EC (plain '
     'H, normal-only, max_unsat; 3.5 / 4.0 / 4.5 dB only): H_ext bw64 %s (EC effort %s×), plain H bw64 %s (EC effort '
     '%s×). The beam ties EC at 3.0 dB and falls behind as SNR grows.' % (
         lst(ecx_x, True), sl([d['eg'] for d in ecx_x], '%.0f'), lst(ecx_h, True), sl([d['eg'] for d in ecx_h], '%.0f'),
         lst(ecb_x, True), sl([d['eg'] for d in ecb_x], '%.0f'), lst(ecb_h, True), sl([d['eg'] for d in ecb_h], '%.0f'))),
    ('Which feature tells a wrong first codeword from a right one.',
     'From the offline replay (RESULTS/beam_earlystop, job 593756): the discrepancy D/L_c of the first converged '
     'codeword separates them almost perfectly (AUC %.2f–%.2f); effort to the first convergence carries nearly the same '
     'information (%.2f–%.2f); round, depth and active paths are weaker (%.2f–%.2f). Posterior |LLR| (min or mean) is '
     'weak (%.2f–%.2f, i.e. lower when wrong). "Fast convergence after a split" is undefined: every path converges in '
     'the chunk right after its last split. The Taipale–Pursley ML certificate never fires (the first codeword has about '
     '10 flips, more than any plausible d_min).' % (
         frng('disc_over_Lc') + frng('effort_r1') + frng('r1', 'depth', 'num_active') +
         frng('min_abs_llr_tx', 'min_abs_llr', 'mean_abs_llr'))),
]
# lead-text ranges: tc>1 effort and early-stop effort relative to tc1 (all configs, all SNRs)
_tc_er = [tcr(c, r_, 'tc1', s)['er'] for c in TC_CFGS for r_ in ('tc2d', 'tc4d', 'tc8d') for s in tc_snrs(c, r_)]
_es_er = [tcr(c, r_, 'tc1', s)['er'] for c in TC_CFGS for r_ in ('esD5K5', 'esD6K5') for s in tc_snrs(c, r_)]
_esh_asc = [asc(HB, 'esD5K5', s) for s in S4]
assert max(_esh_asc) < 0.5 and min(_esh_asc) > 0.15, _esh_asc   # "2-6x lower FER than aSCED-48"
assert '%.0f–%.0f' % (1 / max(_esh_asc), 1 / min(_esh_asc)) == '2–6', _esh_asc
assert min(extra_per_fail(TCC[HB, 'esD5K5'])) > 2.5 * max(asc_cond()), (extra_per_fail(TCC[HB, 'esD5K5']), asc_cond())
assert 1400 < min(asc_cond()) and max(asc_cond()) < 1600, asc_cond()
ES_VERDICT_LEAD = (
    'Stopping at the first converged codeword (tc1) leaves FER on the table at bw64. Waiting for 2–8 distinct '
    'codewords recovers it but costs %.0f–%.0f× the tc1 effort; accepting a converged codeword by its channel '
    'discrepancy within a few extra rounds gets nearly the same FER at %.1f–%.1f× the tc1 effort. The plain H bw64 '
    'early-stop beam (W0 256, old score) was the best beam before the prune-score study (see Prune scores): %.0f–%.0f× lower FER than aSCED-48 (%s of it at 3.0 / 3.5 / 4.0 / 4.5 dB). '
    'Its average effort is %s× that of aSCED-48 behind a plain-BP first stage that calls the ensemble only when BP '
    'fails, and %s× behind the 8-iteration gate EC uses (both measured): above the BP-fail gate (most at 3.0–3.5 dB) '
    'and below the 8-iteration gate. Per frame on which plain BP fails the beam is far more expensive: about %s extra BP '
    'iterations (estimate: its extra average effort over plain BP divided by BP\'s failure rate) against %s for the '
    'aSCED-48 ensemble (measured). The ungated aSCED-48 reference (about %.0f per frame) runs its ensemble on every frame '
    'and is not a fair effort yardstick.') % (
    min(_tc_er), max(_tc_er), min(_es_er), max(_es_er), 1 / max(_esh_asc), 1 / min(_esh_asc), xl(_esh_asc),
    xl(gr(TCC[HB, 'esD5K5'], 'bpfail'), '%.1f'), xl(gr(TCC[HB, 'esD5K5'], 'it8')),
    '%.0f–%.0f' % (round(min(extra_per_fail(TCC[HB, 'esD5K5'])), -2), round(max(extra_per_fail(TCC[HB, 'esD5K5'])), -2)),
    '%.0f–%.0f' % (round(min(asc_cond()), -1), round(max(asc_cond()), -1)), sum(pt(ASCED, s)['eff'] for s in S4) / 4)
for d in ecx_x[1:] + ecx_h[1:] + ecb_x + ecb_h:
    assert d['r'] < 2.5
assert min(d['eg'] for d in ecx_x + ecx_h + ecb_x + ecb_h) > 6 and max(d['eg'] for d in ecx_x + ecx_h + ecb_x + ecb_h) < 30
assert abs(ecx_x[0]['r'] - 1) < 1.5 * ecx_x[0]['s'] and abs(ecx_h[0]['r'] - 1) < 1.5 * ecx_h[0]['s']   # "ties at 3.0 dB"


# ---------------------------------------------------------------- stopping-rule section HTML
OUT_SEGS = (('ml', 'ML_ERROR'), ('pr', 'PRUNED'), ('alive', 'SNF alive at stop'), ('fw', 'SNF frozen_wrong'), ('mi', 'SNF max_iter'))


def outbar(v):
    bar = ''.join('<span class="seg-%s" style="width:%.1f%%"></span>' % (k, 100.0 * v[k] / v['fe']) for k, _ in OUT_SEGS if v[k])
    return '<div class="sharebar" role="img" aria-label="%s">%s</div>' % (
        E(', '.join('%s %s' % (lab, pct(v[k] / v['fe'])) for k, lab in OUT_SEGS)), bar)


def pend_txt(key):
    for k, _, why in TC_PENDING:
        if k == key:
            return why
    return None


def es_outcome_table(snr):
    out = ['<table class="share"><thead><tr><th>Config</th><th>Stop rule</th><th>FE</th><th>ML_ERROR</th><th>PRUNED</th>'
           '<th>SNF alive@stop</th><th>SNF frozen_wrong</th><th>SNF max_iter</th><th>Share</th></tr></thead><tbody>']
    for cfg in TC_CFGS:
        for rule in TC_RULES:
            key = cfg + (rule, snr)
            if key not in TC_EXPECTED and rule != 'tc1':
                continue
            v = TCP.get(key)
            lab = '<td class="wrap">%s</td><td>%s</td>' % (E(tc_cfg_lab(cfg)), E(TC_RULE_LAB[rule]))
            if v is None:
                out.append('<tr>%s<td colspan="7" class="na"><span class="pill warn">%s</span></td></tr>' % (lab, E(pend_txt(key))))
                continue
            cells = ''.join('<td>%d <span class="m">%s</span></td>' % (v[k], pct(v[k] / v['fe'])) for k, _ in OUT_SEGS)
            out.append('<tr%s>%s<td>%d</td>%s<td>%s</td></tr>' % (
                ' class="hlrow"' if rule == 'esD5K5' else '', lab, v['fe'], cells, outbar(v)))
    out.append('</tbody></table>')
    return ''.join(out)


def es_full_table():
    out = ['<table class="lb"><thead><tr><th>Config · stop rule</th>']
    out.extend('<th>%.1f dB</th>' % s for s in S4)
    out.append('</tr></thead><tbody>')
    for cfg in TC_CFGS:
        for rule in TC_RULES:
            if (cfg, rule) not in TCC and not any(cfg + (rule, s) in TC_PENDING_KEYS for s in S4):
                continue
            rows = [TCP.get(cfg + (rule, s)) for s in S4]
            srcs = [v['row'] for v in rows if v]
            out.append('<tr%s><td><span class="lbname">%s · %s</span><div class="lbsub">%s</div></td>' % (
                ' class="hl"' if rule == 'esD5K5' and cfg[1] == 64 else '', E(tc_cfg_lab(cfg)), E(TC_RULE_LAB[rule]),
                E('%s rows %s; FER / tc1 ± 1σ, FER / aSCED-48' % (
                    'RESULTS/beam_scan' if rule == 'tc1' else 'RESULTS/beam_tc', ', '.join('%04d' % x for x in srcs)))))
            for s in S4:
                v = TCP.get(cfg + (rule, s))
                if v is None:
                    why = pend_txt(cfg + (rule, s))
                    out.append('<td class="na">%s</td>' % ('<span class="pill warn">%s</span>' % E(why) if why else '–'))
                    continue
                rt = '<div class="rt">×1 (tc1)</div>' if rule == 'tc1' else '<div class="rt %s">%s±%.2f</div>' % (
                    'good' if tcr(cfg, rule, 'tc1', s)['r'] < 1 else 'bad', fx(tcr(cfg, rule, 'tc1', s)['r']),
                    tcr(cfg, rule, 'tc1', s)['s'])
                out.append('<td><div class="fer">%s</div>%s<div class="eff">×%.2f aSCED-48 · eff %s%s · %d FE / %s</div></td>' % (
                    fer_txt(v['fer']), rt, asc(cfg, rule, s), eff_txt(v['eff']),
                    '' if rule == 'tc1' else ' (×%s tc1)' % er_txt(tcr(cfg, rule, 'tc1', s)['er']), v['fe'], '{:,}'.format(v['n'])))
            out.append('</tr>')
    out.append('</tbody></table>')
    return ''.join(out)


def feat_table():
    out = ['<table><thead><tr><th>Feature at the first convergence</th>']
    out.extend('<th>%s</th>' % E(h.replace('dB', ' dB')) for h in FEAT_HDR[1:])
    out.append('</tr></thead><tbody>')
    for (k, desc), row in zip(FEAT_SHOW, FEAT_ROWS):
        out.append('<tr><td class="wrap"><code>%s</code>%s</td>%s</tr>' % (
            E(k), ('<div class="lbsub">%s</div>' % E(desc)) if desc else '',
            ''.join('<td class="%s">%s</td>' % ('auc-hi' if float(x) >= 0.9 or float(x) <= 0.1 else (
                'auc-mid' if float(x) >= 0.7 or float(x) <= 0.3 else ''), E(x)) for x in row[1:])))
    out.append('</tbody></table>')
    return ''.join(out)


def rpl_table():
    out = ['<table><thead><tr><th>Rule (FER / tc1 · effort / tc1)</th>']
    out.extend('<th>%s</th>' % E(h.replace('dB', ' dB')) for h in RPL_HDR[1:])
    out.append('</tr></thead><tbody>')
    for row in RPL_ROWS:
        out.append('<tr%s><td class="wrap">%s</td>%s</tr>' % (' class="hlrow"' if row is RPL_LIB[0] else '', E(row[0]),
                                                             ''.join('<td>%s</td>' % E(x) for x in row[1:])))
    out.append('</tbody></table>')
    return ''.join(out)


def es_html():
    pend = ''
    if TC_PENDING:
        pend = ('<p class="note">Not counted yet: %s. They show as <em>running</em> in the tables and are left out of the '
                'figures; rebuild the page when they finish.</p>') % E('; '.join(
                    '%s %s %.1f dB (%s, %s)' % (tc_cfg_lab(k[:3]), TC_RULE_LAB[k[3]], k[4], s_, why) for k, s_, why in TC_PENDING))
    h = ['<div class="resultbox"><h3>Results <span class="pill good">verdict</span></h3><p>%s</p><ul class="plain">%s</ul></div>' % (
        E(ES_VERDICT_LEAD), ''.join('<li><strong>%s</strong> %s</li>' % (E(a), E(b)) for a, b in ES_POINTS)), pend]
    h.append('<h3>FER and effort by stop rule</h3><p class="smallprint">One configuration at a time (buttons: PCM and beam width; fpw = 4·bw). References: '
             'aSCED-48 (no BP first stage), aSCED-48 behind a plain-BP first stage (BP-fail gate and 8-it gate; measured '
             'effort, drawn in the effort panel only) and the two best EC decoders. tc1 comes from RESULTS/beam_scan (different random frames from '
             'the tc &gt; 1 runs).</p><div class="fig" data-fig="earlystop"></div>')
    h.append('<h3>FER vs effort at fixed Eb/N0</h3>'
             '<div class="controls"><div class="seg" role="group" aria-label="Eb/N0" id="es-sc-snr">%s</div></div>'
             '<p class="exnote" id="es-sc-note"></p><div class="legend" id="es-sc-legend"></div><div class="plot" id="es-sc-plot"></div>'
             '<p class="smallprint">Color = configuration. The solid line joins tc1 (circle), tc2 (square), tc4 (diamond) '
             'and tc8 (triangle) of one configuration; stars are the early-stop rules (labelled D≤6 for the D/L_c ≤ 6 '
             'variant). Lower left is better. Labelled markers are the references; the hollow square (BP-fail gate) and hollow '
             'triangle (8-it gate) are aSCED-48 behind a plain-BP first stage, the fair effort yardstick for the beam '
             '(measured effort, drawn at the ungated aSCED-48 FER; <a href="#effort-counted">How effort is counted</a>).</p>' % ''.join(
                 '<button type="button" data-snr="%.1f" aria-pressed="%s">%.1f dB</button>' % (s, 'true' if s == 3.5 else 'false', s)
                 for s in S4))
    h.append('<h3>Where the errors go: oracle outcome at 4.0 dB</h3>'
             '<p class="smallprint">Oracle outcome of every frame error, as counts and shares of the frame errors. '
             '<span class="key"><span class="sw seg-ml"></span>ML_ERROR</span> <span class="key"><span class="sw seg-pr"></span>PRUNED</span> '
             '<span class="key"><span class="sw seg-alive"></span>SNF, alive at stop</span> <span class="key"><span class="sw seg-fw"></span>SNF, frozen_wrong</span> '
             '<span class="key"><span class="sw seg-mi"></span>SNF, max_iter</span>. SNF = SURVIVED_NOT_FOUND: the transmitted '
             'path was never pruned but was not output.</p>')
    h.append('<div class="tablewrap">%s</div>' % es_outcome_table(4.0))
    h.append('<details><summary>Oracle outcome at the other Eb/N0</summary>%s</details>' % ''.join(
        '<h3>%.1f dB</h3><div class="tablewrap">%s</div>' % (s, es_outcome_table(s)) for s in S4 if s != 4.0))
    h.append('<details><summary>All numbers: FER, ratio to tc1, ratio to aSCED-48, effort</summary><div class="tablewrap">%s</div>'
             '<p class="smallprint">Cell: FER, FER / tc1 ± 1σ, FER / aSCED-48 (own simulator, pooled), effort in BP '
             'iterations per frame (and its ratio to tc1), frame errors / frames.</p></details>' % es_full_table())
    h.append('<h3>Feature separability (offline, RESULTS/beam_earlystop)</h3>'
             '<p class="smallprint">AUC of each feature at the first convergence for telling a wrong first selection '
             'from a correct one (400–489 wrong first selections per column; 0.5 = useless, below 0.5 = lower when '
             'wrong). From the freeze-event diagnostic (job 593756, lib 2d1379e), replayed exactly offline.</p>'
             '<div class="tablewrap">%s</div>' % feat_table())
    h.append('<details><summary>Offline rule replays (FER / tc1 · effort / tc1)</summary><div class="tablewrap">%s</div>'
             '<p class="smallprint">Exact offline replay of each rule on the diagnostic run (stop rules do not change the '
             'trajectory before they fire). The highlighted row is the rule confirmed in the sweep above '
             '(esD5K5). LIB = implemented in the lib as accept_max_discrepancy + stop_extra_rounds.</p></details>' % rpl_table())
    return ''.join(h)


# ================================================================ v6: OSD-4, first-prune width scan, prune scores, EC gate
# Source of truth: sweeps/HANDOFF_beam_search_isit.md (§3, §4.0-4.6, §8) and the result files it cites, read here directly.
def _rj(path):
    with open(path) as fh:
        return json.load(fh)


def _close(a, b, rel=1e-9):
    return abs(a - b) <= rel * max(abs(a), abs(b))


HANDOFF_CHECK = []   # (what, page value, handoff value) printed at the end of the build


def hcheck(what, got, want):
    HANDOFF_CHECK.append((what, got, want))


# ---- OSD-4 (~ML): RESULTS/osd4_5g/snr*/result.json (jobs 593996 validation, 594005 production)
OSD = {}
for f_ in sorted(glob.glob(os.path.join(RES, 'osd4_5g', 'snr*', 'result.json'))):
    r = _rj(f_)
    assert r['decoder'] == 'OSD-4' and r['order'] == 4 and r['complete'] and (r['k'], r['n_transmitted']) == (66, 132), f_
    assert _close(r['fer'], r['errors'] / r['trials'], 1e-5) and r['errors'] >= 300, f_
    assert r['ml_lower_bound_errors'] + r['non_ml_errors'] == r['errors'], f_
    OSD[round(r['snr'], 1)] = dict(r, src=os.path.relpath(os.path.dirname(f_), WT))
assert sorted(OSD) == [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5], sorted(OSD)
OSD_LB = [OSD[s]['fer'] / OSD[s]['ml_lower_bound_fer'] for s in sorted(OSD)]
OSD_LB_TXT = '%.0f–%.0f%%' % (100 * (min(OSD_LB) - 1), 100 * (max(OSD_LB) - 1))
OSDC = fig_curve(
    'ref:osd4', 'OSD-4 (≈ ML)',
    'Exact OSD order 4 (all test patterns of weight ≤ 4 on the most reliable basis, minimum correlation discrepancy), '
    'plain H 88×154, 22 punctured state VNs, n_tx 132, all-zero codeword. Near ML: the ML lower bound (frames whose OSD '
    'output is more likely than the sent codeword, so ML errs too) is %s below the OSD-4 FER at 1.0–4.5 dB. '
    'RESULTS/osd4_5g (sweeps/osd, jobs 593996 validation, 594005 production).' % OSD_LB_TXT, 'H', 'osd4_5g',
    [dict(x=s, fer=r['fer'], fe=r['errors'], n=r['trials'], eff=None, lat=None, src=r['src'],
          info='ML lower bound %.3e (%d FE); OSD-4 errors that are not ML errors: %d' % (
              r['ml_lower_bound_fer'], r['ml_lower_bound_errors'], r['non_ml_errors']))
     for s, r in sorted(OSD.items())], beam=False)
REF_STYLES[OSDC] = dict(color='--c-ref', dash='', width=1.3)
for s_, want in zip(S4, ('2.245e-04', '2.855e-05', '2.957e-06', '3.580e-07')):
    hcheck('OSD-4 FER %.1f dB' % s_, '%.3e' % OSD[s_]['fer'], want)

# ---- first-prune width scan: RESULTS/beam_fpw (job 593950, lib feature/beam-prune-stats @d691277)
FPW_J = _rj(os.path.join(RES, 'beam_fpw', 'fpw_scan.json'))
assert FPW_J['missing_rows'] == []
FPWP = {}   # (bw, fpw, rule, snr) -> point of fpw_scan.json, cross-checked against its result.json
for p in FPW_J['points']:
    r = _rj(os.path.join(WT, p['source'], 'result.json'))
    assert (r['errors'], r['trials'], int(r['beam_width']), int(r['first_prune_width'])) == (
        p['errors'], p['trials'], p['bw'], p['fpw']), p['source']
    assert _close(r['fer'], p['fer']) and _close(r['average_beam_search_effort'], p['effort']), p['source']
    assert abs(r['snr'] - p['snr']) < 1e-9 and r['pcm'] == 'H', p['source']
    assert (r['prune_timing'], r['score_policy'], r['split_policy'], r['mask']) == ('after_chunk', 'unsat_checks', 'max_unsat', 'all'), p['source']
    so = r['stop_options']
    if p['rule'] == 'esD5K5':
        assert (so['target_converged'], so['stop_extra_rounds']) == (64, 5) and abs(so['accept_max_discrepancy'] - 5 * 2 * 10 ** (p['snr'] / 10)) < 1e-4, p['source']
        assert p['peak_active_max'] == 2 * p['fpw'], p['source']
    assert p['errors'] >= 300, p['source']
    FPWP[p['bw'], p['fpw'], p['rule'], p['snr']] = dict(p, row_dir=p['source'])
FPW_W0 = {64: (64, 128, 256, 512, 1024), 16: (16, 32, 64, 128, 256)}
assert {k[:2] for k in FPWP if k[2] == 'esD5K5'} == {(bw, w) for bw, ws in FPW_W0.items() for w in ws}
for bw, ws in FPW_W0.items():
    for w0 in ws:
        for s in S4:
            assert (bw, w0, 'esD5K5', s) in FPWP, (bw, w0, s)
# FPW 0009-0012 (bw64 W0 256) is a re-run of RESULTS/beam_tc 0057-0060 (older lib): agrees within 2 sigma
for s in S4:
    a_, b_ = FPWP[64, 256, 'esD5K5', s], TCP[HB + ('esD5K5', s)]
    rr_ = a_['fer'] / b_['fer']
    assert abs(rr_ - 1) < 2 * rr_ * math.sqrt(1 / a_['errors'] + 1 / b_['fe']), s


def fpw_first_share(p):
    return p['p_elim_first'] / p['p_elim'] if p['p_elim'] > 0 else None


FPW_FIRST4 = [fpw_first_share(FPWP[bw, w, 'esD5K5', s]) for bw, ws in FPW_W0.items() for w in ws if w >= 4 * bw for s in S4]
FPW_FIRST4 = [x for x in FPW_FIRST4 if x is not None]
assert min(FPW_FIRST4) >= 0.84, min(FPW_FIRST4)
hcheck('FPW: first-prune share of P(elim) for W0 >= 4W (min)', '%.2f' % min(FPW_FIRST4), '>= 0.84')

FPWC = {}
_cg_h = curves[BEST['H']]['cg']
for bw, ws in FPW_W0.items():
    for w0 in ws:
        pts = []
        for s in S4:
            p = FPWP[bw, w0, 'esD5K5', s]
            pts.append(dict(x=s, fer=p['fer'], fe=p['errors'], n=p['trials'], eff=p['effort'], lat=p['latency'], src=p['source'],
                            info='row %04d · job 593950 · peak %d parallel paths (on %.1e of frames) · P(correct path pruned) '
                                 '%.2e (first prune %.2e, later %.2e) · PRUNED share of errors %.2f' % (
                                     p['row'], p['peak_active_max'], p['frac_trials_pruned'], p['p_elim'], p['p_elim_first'],
                                     p['p_elim_later'], p['pruned_share_of_errors'])))
        FPWC[bw, w0] = fig_curve(
            'fpw:bw%d:fpw%d' % (bw, w0), 'old score (unsat_checks), W %d, W0 %d' % (bw, w0),
            'plain H · acu · max_unsat · all VNs · beam_width W %d · first_prune_width W0 %d (peak %d paths) · early stop '
            'D/L_c ≤ 5 within K = 5 · pruned by unsat_checks (the old score) · RESULTS/beam_fpw, job 593950, lib '
            'feature/beam-prune-stats @d691277' % (bw, w0, 2 * w0), 'H', 'beam_fpw', pts, cg=_cg_h)

# ---- prune scores: RESULTS/prune_scores (jobs 594148 dumps, 594159 offline, 594161 FER; lib feature/prune-scores @2b0c7a3)
PS_J = _rj(os.path.join(RES, 'prune_scores', 'prune_scores.json'))
assert PS_J['missing_rows'] == []
PS_WEIGHTS = {'S1': 'bethe_msg:1;pm_ch:2', 'S1F': 'bethe_msg:1;pm_ch:2',
              'S2': 'pm_ch:0.640739;bethe_msg:0.291572;unsat_min:0.0967509'}
PS_STAGES = {'S1': 'all', 'S1F': 'first', 'S2': 'all', 'S3': 'all', 'G1': 'first', 'GA': 'all'}
PSP = {}   # (label, bw, fpw, snr) -> point of prune_scores.json, cross-checked against its result.json
for p in PS_J['fer_points']:
    hits = glob.glob(os.path.join(RES, 'prune_scores', '%04d_*' % p['row'], 'result.json'))
    assert len(hits) == 1, p['row']
    r = _rj(hits[0])
    sdir = os.path.relpath(os.path.dirname(hits[0]), WT)
    assert r['tag'] == p['tag'] and (r['errors'], r['trials']) == (p['errors'], p['trials']), sdir
    assert _close(r['fer'], p['fer']) and _close(r['average_beam_search_effort'], p['effort']) and abs(r['snr'] - p['snr']) < 1e-9, sdir
    assert (int(r['beam_width']), int(r['first_prune_width'])) == (p['bw'], p['fpw']) and r['pcm'] == 'H', sdir
    assert (r['prune_timing'], r['score_policy'], r['split_policy'], r['mask']) == ('after_chunk', 'unsat_checks', 'max_unsat', 'all'), sdir
    assert r['prune_stages'] == PS_STAGES[p['label']] and (r['prune_genie'] == '1') == p['label'].startswith('G'), sdir
    if p['label'] in PS_WEIGHTS:
        assert r['prune_score'] == 'linear' and r['prune_weights'] == PS_WEIGHTS[p['label']], sdir
    if p['label'] == 'S3':
        assert r['prune_score'] == 'linear' and r['prune_weights'].count(':') == 24, sdir
    assert p['peak_active_max'] == 2 * p['fpw'] and p['errors'] >= 300, sdir
    PSP[p['label'], p['bw'], p['fpw'], p['snr']] = dict(p, src=sdir)
for b in PS_J['baseline_points']:   # prune_scores.json copies the FPW rows as its baseline
    q = FPWP[b['bw'], b['fpw'], b['rule'], b['snr']]
    assert (b['errors'], b['trials']) == (q['errors'], q['trials']), b
# S2 weights deployed = offline clogit_3 full-data fit (rounded)
OFFJ = _rj(os.path.join(RES, 'prune_scores', 'offline_pooled.json'))
_c3 = OFFJ['clogit_weights']['clogit_3']
assert all(abs(float(kv_.split(':')[1]) - _c3[kv_.split(':')[0]]) < 1e-5 for kv_ in PS_WEIGHTS['S2'].split(';'))
_c2 = OFFJ['clogit_weights']['clogit_2']
PS_RATIO2 = _c2['pm_ch'] / _c2['bethe_msg']
hcheck('clogit_2 ratio pm_ch / bethe_msg', '%.2f' % PS_RATIO2, '1.9 (0.586 / 0.310)')

PS_CFG = (('S1', 64, 128), ('S2', 64, 64), ('S1', 64, 64), ('S1F', 64, 64), ('G1', 64, 64), ('G1', 64, 128), ('GA', 64, 64),
          ('S1', 16, 16), ('S3', 16, 16), ('S1', 16, 64))
assert {(k[0], k[1], k[2]) for k in PSP} == set(PS_CFG)
PS_NAME = {'S1': 'S1 prune score', 'S2': 'S2 prune score', 'S3': 'S3 prune score (24 features)', 'S1F': 'S1 at the first prune only',
           'G1': 'genie at the first prune', 'GA': 'genie at every prune'}
PS_DESC = {'S1': 'prune score S1 = bethe_msg + 2·pm_ch (Bethe −log Z from the BP messages + 2 × channel path metric of the clamped bits) at every prune',
           'S1F': 'S1 at the first prune only; later prunes by unsat_checks',
           'S2': 'prune score S2 = 0.641·pm_ch + 0.292·bethe_msg + 0.097·unsat_min (3-feature conditional-logit fit) at every prune',
           'S3': 'prune score S3 = conditional-logit fit on 24 features, at every prune',
           'G1': 'genie bound at the first prune (keeps every candidate consistent with the sent codeword), unsat_checks afterwards',
           'GA': 'genie bound at every prune (keeps every candidate consistent with the sent codeword): not a decoder'}
PSC = {}
for lab, bw, w0 in PS_CFG:
    pts = []
    for s in S4:
        p = PSP.get((lab, bw, w0, s))
        if p is None:
            continue
        oc = p['oracle_outcomes']
        pts.append(dict(x=s, fer=p['fer'], fe=p['errors'], n=p['trials'], eff=p['effort'], lat=p['latency'], src=p['src'],
                        info='row %04d · job 594161 · peak %d parallel paths (on %.1e of frames), %.2f active paths per round on '
                             'average · P(correct path pruned) first %.2e / later %.2e · oracle over the %d FE: ML_ERROR %d, '
                             'PRUNED %d, SURVIVED_NOT_FOUND %d · scoring cost not in the effort' % (
                                 p['row'], p['peak_active_max'], p['frac_trials_pruned'], p['peak_active_avg'], p['p_elim_first'],
                                 p['p_elim_later'], p['errors'], oc['ML_ERROR'], oc['PRUNED'], oc['SURVIVED_NOT_FOUND'])))
    PSC[lab, bw, w0] = fig_curve(
        'ps:%s:bw%d:fpw%d' % (lab, bw, w0), '%s, W %d, W0 %d' % (PS_NAME[lab], bw, w0),
        'plain H · acu · max_unsat · all VNs · W %d · W0 %d (peak %d paths) · early stop D/L_c ≤ 5 within K = 5 · %s · '
        'RESULTS/prune_scores, job 594161, lib feature/prune-scores @2b0c7a3' % (bw, w0, 2 * w0, PS_DESC[lab]),
        'H', 'prune_scores', pts, beam=not lab.startswith('G'), cg=_cg_h)

S1H, S2H, S1_64, GA64, G1_64 = PSC['S1', 64, 128], PSC['S2', 64, 64], PSC['S1', 64, 64], PSC['GA', 64, 64], PSC['G1', 64, 64]
OLD, OLD64, OLD256 = FPWC[64, 1024], FPWC[64, 64], FPWC[64, 256]

# ---- quantum beam-search path score as prune score: RESULTS/prune_qbeam (jobs 595275 bit identity, 595277 dumps,
# 595282 / 595344 offline, 595285 FER; lib feature/prune-score-qbeam @b673d77, .venv-qb). Score of Y. Ye, D. Wecker,
# N. Delfosse, arXiv:2512.07057 Alg. 3: sum over unclamped VNs of |sum_t posterior LLR(t)| / iterations, higher = keep.
QB_J = _rj(os.path.join(RES, 'prune_qbeam', 'prune_qbeam.json'))
QBP = {}   # (fpw, snr) -> qbeam point, cross-checked against its result.json
for p in QB_J['fer']:
    if p['label'] == 'unsat_checks':   # copies of the FPW rows
        q = FPWP[p['bw'], p['fpw'], 'esD5K5', p['snr']]
        assert (q['errors'], q['trials']) == (p['errors'], p['trials']), p['source']
        continue
    if p['label'] == 'S1':   # copies of the prune_scores rows
        q = PSP['S1', p['bw'], p['fpw'], p['snr']]
        assert (q['errors'], q['trials']) == (p['errors'], p['trials']), p['source']
        continue
    assert p['label'] == 'qbeam', p['label']
    r = _rj(os.path.join(WT, p['source'], 'result.json'))
    assert (r['errors'], r['trials'], r['prune_score'], r['prune_stages'], r['prune_genie']) == (
        p['errors'], p['trials'], 'qbeam', 'all', '0'), p['source']
    assert _close(r['fer'], p['fer']) and _close(r['average_beam_search_effort'], p['effort']), p['source']
    assert (int(r['beam_width']), int(r['first_prune_width']), r['pcm']) == (64, p['fpw'], 'H'), p['source']
    assert (r['prune_timing'], r['score_policy'], r['split_policy'], r['mask']) == ('after_chunk', 'unsat_checks', 'max_unsat', 'all'), p['source']
    assert p['errors'] >= 300 and p['peak_active_max'] == 2 * p['fpw'], p['source']
    QBP[p['fpw'], p['snr']] = dict(p, src=p['source'])
QB_W0 = (64, 128, 1024)
assert sorted(QBP) == sorted((w, s_) for w in QB_W0 for s_ in S4)
QB_DESC = ('quantum beam-search path score (Ye, Wecker, Delfosse, arXiv:2512.07057, Alg. 3): Σ over unclamped VNs of '
           '|Σ_t posterior LLR after iteration t of the chunk| / iterations run, higher = keep, at every prune')
QBC = {}
for w0 in QB_W0:
    pts = []
    for s_ in S4:
        p = QBP[w0, s_]
        oc = p['oracle_outcomes']
        pts.append(dict(x=s_, fer=p['fer'], fe=p['errors'], n=p['trials'], eff=p['effort'], lat=p['latency'], src=p['src'],
                        info='row %04d · job 595285 · peak %d parallel paths (on %.1e of frames) · P(correct path pruned) first '
                             '%.2e / later %.2e · oracle over the %d FE: ML_ERROR %d, PRUNED %d, SURVIVED_NOT_FOUND %d' % (
                                 p['row'], p['peak_active_max'], p['frac_trials_pruned'], p['p_elim_first'], p['p_elim_later'],
                                 p['errors'], oc['ML_ERROR'], oc['PRUNED'], oc['SURVIVED_NOT_FOUND'])))
    QBC[w0] = fig_curve(
        'qb:bw64:fpw%d' % w0, 'quantum beam-search score (qbeam), W 64, W0 %d' % w0,
        'plain H · acu · max_unsat · all VNs · W 64 · W0 %d (peak %d paths) · early stop D/L_c ≤ 5 within K = 5 · %s · '
        'RESULTS/prune_qbeam, job 595285, lib feature/prune-score-qbeam @b673d77' % (w0, 2 * w0, QB_DESC),
        'H', 'prune_qbeam', pts, cg=_cg_h)
QBO = _rj(os.path.join(RES, 'prune_qbeam', 'offline_new.json'))
for dn_ in ('dump_fpw1024_snr3', 'dump_fpw1024_snr3.5', 'dump_bw64_fpw64_all_snr3'):   # same frames as prune_scores
    for a_, b_ in (('unsat_checks', 'unsat_checks'), ('S1', 'bethe_msg+2pm_ch')):
        for c_, v_ in QBO[dn_]['scores'][a_].items():
            assert v_['lost'] == OFFJ['dumps'][dn_]['scores'][b_][c_]['lost'], (dn_, a_, c_)
assert QBO['dump_fpw1024_snr4']['meta']['frames'] == 12000000
assert all(QBO[d_]['scores']['sum_abs'] == QBO[d_]['scores']['mean_abs'] for d_ in QBO)   # same #unclamped within a prune


def rv(v, b, s):
    return R(v, b, s)['r']


def rsl(v, b, snrs=S4, fmt='%.2f'):
    return ' / '.join(fmt % rv(v, b, s) for s in snrs)


def rsig(v, b, snrs=S4):
    return ' / '.join('%.2f±%.2f' % (R(v, b, s)['r'], R(v, b, s)['s']) for s in snrs)


def effl_(v, snrs=S4):
    return ' / '.join(eff_txt(pt(v, s)['eff']) for s in snrs)


def ferl(v, snrs=S4):
    return ' / '.join(fer_txt(pt(v, s)['fer']) for s in snrs)


def snr_at_fer(cid, target):
    """Eb/N0 where log10 FER of the curve crosses target (linear interpolation in log FER, 3.0-4.5 dB)."""
    xs = [s for s in S4]
    ys = [-math.log10(pt(cid, s)['fer']) for s in S4]
    t = -math.log10(target)
    for i in range(len(xs) - 1):
        if ys[i] <= t <= ys[i + 1]:
            return xs[i] + (t - ys[i]) * (xs[i + 1] - xs[i]) / (ys[i + 1] - ys[i])
    raise ValueError((cid, target))


def gain_db(v, b, target):
    return snr_at_fer(b, target) - snr_at_fer(v, target)


# handoff §4.0 numbers, recomputed from the files (pooled aSCED-48 = the page's reference)
for s, w in zip(S4, ('0.119', '0.156', '0.218', '0.353')):
    hcheck('S1 W0 128 / aSCED-48 %.1f dB' % s, '%.3f' % rv(S1H, ASCED, s), w)
for s, w in zip(S4, ('1.98', '2.55', '3.19', '2.95')):
    hcheck('S1 W0 128 / OSD-4 %.1f dB' % s, '%.2f' % rv(S1H, OSDC, s), w)
for s, w in zip(S4, ('1.05', '1.25', '1.15', '1.03')):
    hcheck('S1 W0 128 / old W0 1024 %.1f dB' % s, '%.2f' % rv(S1H, OLD, s), w)
for s, w in zip(S4, ('0.73', '0.83', '0.95', '1.07')):
    hcheck('genie W0 64 / old W0 1024 %.1f dB' % s, '%.2f' % rv(GA64, OLD, s), w)
for s, w in zip(S4, ('1.14', '0.87', '0.95', '1.13')):
    hcheck('S2 W0 64 / S1 W0 128 %.1f dB' % s, '%.2f' % rv(S2H, S1H, s), w)
for s, w in zip((3.5, 4.0, 4.5), ('1.41', '1.67', '1.67')):
    hcheck('S1 W0 128 / EC best %.1f dB' % s, '%.2f' % rv(S1H, ECBEST, s), w)
for s, w1, w2 in zip(S4, ('3.09', '2.55', '1.53', '1.08'), ('0.71', '0.51', '0.47', '0.67')):
    hcheck('eff S1 W0 128 / BP-fail-gated aSCED-48 %.1f dB' % s, '%.2f' % (pt(S1H, s)['eff'] / gq('5G', s)['bpfail']), w1)
    hcheck('eff S1 W0 128 / 8-it-gated aSCED-48 %.1f dB' % s, '%.2f' % (pt(S1H, s)['eff'] / gq('5G', s)['it8']), w2)
for t_, w in ((1e-4, '0.41'), (1e-5, '0.29')):
    hcheck('S1 W0 128 gain over aSCED-48 at FER %.0e (pooled aSCED)' % t_, '%.2f' % gain_db(S1H, ASCED, t_), w)
for t_, w in ((1e-4, '0.22'), (1e-5, '0.25')):
    hcheck('S1 W0 128 gap to OSD-4 at FER %.0e' % t_, '%.2f' % -gain_db(S1H, OSDC, t_), w)
for s, w in zip(S4, ('3.74e-03', '4.67e-04', '4.33e-05', '2.99e-06')):
    hcheck('aSCED-48 pooled FER %.1f dB' % s, '%.2e' % pt(ASCED, s)['fer'], w)
QB_VS_OLD = [rv(QBC[w], FPWC[64, w], s_) for w in QB_W0 for s_ in S4]
QB_VS_S1 = [rv(QBC[w], PSC['S1', 64, w], s_) for w in (64, 128) for s_ in S4]
hcheck('qbeam / unsat_checks, W0 64-1024 (range)', '%.2f–%.2f' % (min(QB_VS_OLD), max(QB_VS_OLD)), '0.94–1.09 (−6…+9 %)')
hcheck('qbeam / S1, W0 64-128 (range)', '%.2f–%.2f' % (min(QB_VS_S1), max(QB_VS_S1)), '1.50–1.80')

# ---- EC initial-BP gate: RESULTS/ec_gate (job 594152, lib feature/ec-initial-gate-or @04f3137) vs best EC (ec_split 0007-0009)
EG_SNRS = EC_SNRS
EG_VAR = (('ref', 'iterations > 8 (reference = best EC)'), ('nd5.5', 'norm_discrepancy > 5.5'),
          ('gi8_or_nd6', 'iterations > 8 OR norm_discrepancy > 6'))
EG_CLS = (('CONSISTENT_DECIMATION_WRONG', 'wrong decimation clamp'), ('INITIAL_BP_WRONG', 'initial BP converged wrong, accepted'),
          ('ML_ERROR', 'ML error'))
EG = {}
for s in EG_SNRS:
    src = ECP[EC_BEST + (s,)]['src']
    r = _rj(os.path.join(WT, src, 'result.json'))
    assert (r['ec_initial_gate'], r['ec_initial_gate_threshold']) == ('iterations', 8.0), src
    EG['ref', s] = dict(r=r, src=src)
for f_ in sorted(glob.glob(os.path.join(RES, 'ec_gate', '*', 'result.json'))):
    r = _rj(f_)
    src = os.path.relpath(os.path.dirname(f_), WT)
    if (r['ec_initial_gate'], r['ec_initial_gate_threshold'], r['ec_initial_gate2']) == ('norm_discrepancy', 5.5, ''):
        v = 'nd5.5'
    elif (r['ec_initial_gate'], r['ec_initial_gate_threshold'], r['ec_initial_gate2'], float(r['ec_initial_gate2_threshold'])) == (
            'iterations', 8.0, 'norm_discrepancy', 6.0):
        v = 'gi8_or_nd6'
    else:
        raise AssertionError(src)
    ref = EG['ref', round(r['snr'], 1)]['r']
    for k_ in EC_CFG_KEYS + ('split_policy', 'pcm'):   # same EC decoder apart from the gate
        if k_ not in ('ec_initial_gate', 'ec_initial_gate_threshold'):
            assert r.get(k_) == ref.get(k_), (src, k_)
    assert r['errors'] >= 300 and r['pcm'] == 'H', src
    EG[v, round(r['snr'], 1)] = dict(r=r, src=src)
assert len(EG) == 9, sorted(EG)


def eg_cls(v, s):
    oc = EG[v, s]['r']['oracle']['outcome_counts']
    main = [oc.get(k, 0) for k, _ in EG_CLS]
    other = EG[v, s]['r']['errors'] - sum(main)
    return main, other


def eg_ratio(v, b, s):
    a, c = EG[v, s]['r'], (EG[b, s]['r'] if b != 'osd' else dict(fer=OSD[s]['fer'], errors=OSD[s]['errors'],
                                                                     average_beam_search_effort=None))
    rr_ = a['fer'] / c['fer']
    er_ = a['average_beam_search_effort'] / c['average_beam_search_effort'] if c['average_beam_search_effort'] else None
    return dict(r=rr_, s=rr_ * math.sqrt(1 / a['errors'] + 1 / c['errors']), er=er_)


for s, w in zip(EG_SNRS, ('1.81', '1.91', '1.76')):
    hcheck('EC best / OSD-4 %.1f dB' % s, '%.2f' % eg_ratio('ref', 'osd', s)['r'], w)
for v, ws in (('nd5.5', ('1.06', '0.98', '1.01')), ('gi8_or_nd6', ('0.94', '0.88', '1.00'))):
    for s, w in zip(EG_SNRS, ws):
        hcheck('EC gate %s FER x ref %.1f dB' % (v, s), '%.2f' % eg_ratio(v, 'ref', s)['r'], w)
for v, ws in (('nd5.5', ('1.14', '1.02', '0.84')), ('gi8_or_nd6', ('1.22', '1.20', '1.14'))):
    for s, w in zip(EG_SNRS, ws):
        hcheck('EC gate %s effort x ref %.1f dB' % (v, s), '%.2f' % eg_ratio(v, 'ref', s)['er'], w)
# offline predictions (RESULTS/reliability_diag Check B), as quoted in RESULTS/ec_gate/README.md
with open(os.path.join(RES, 'ec_gate', 'README.md')) as fh:
    EG_MD = fh.read()
EG_PRED = {}
for hdr, rows in md_tables(EG_MD):
    if hdr[:2] == ['gate', 'Eb/N0'] and 'FER x ref (pred)' in hdr:
        ci = hdr.index('FER x ref (pred)')
        for row in rows:
            m_ = re.search(r'\(([\d.]+)\)', row[ci])
            if m_:
                EG_PRED[row[0], float(row[1])] = float(m_.group(1))
assert sorted(EG_PRED) == sorted((v, s) for v in ('nd5.5', 'gi8_or_nd6') for s in EG_SNRS), sorted(EG_PRED)


# ---------------------------------------------------------------- inline figures (FER + effort pairs) and the early-stop scatter
FIGS = collections.OrderedDict()


def st_(color, shape='circle', dash='', width=1.8, label=None):
    d = dict(color=color, shape=shape, dash=dash, width=width)
    if label:
        d['label'] = label
    return d


def figspec(fid, tabs, tab_label=None, default=0):
    for t in tabs:
        for c in t['curves']:
            assert c['id'] in curves, (fid, c['id'])
        for rid in t['refs']:
            assert rid in curves, (fid, rid)
        for rid in t.get('effOnly', []):   # drawn in the effort panel only (their FER is not measured)
            assert rid in t['refs'] and curves[rid]['kind'] == 'gated', (fid, rid)
    FIGS[fid] = dict(tabs=tabs, tabLabel=tab_label, def_=default)


def fc(cid, style):
    d = dict(style)
    d['id'] = cid
    return d


figspec('headline', [dict(label='', curves=[
    fc(BSTD['H'], st_('--s4', 'circle', label='standard beam W 16 (std · min |L|, first codeword)')),
    fc(OLD, st_('--s1', 'triangle', dash='6 4', label='old score (unsat_checks), W 64, W0 1024, peak 2048')),
    fc(S2H, st_('--s6', 'diamond', width=2, label='S2 prune score, W 64, W0 64, peak 128')),
    fc(S1H, st_('--s2', 'star', width=2.6, label='best beam: S1 prune score, W 64, W0 128, peak 256')),
    fc(GA64, st_('--s3', 'circle', dash='2 3', width=2, label='genie bound: correct path kept at every prune, W0 64'))],
    refs=[BP, ASCED, GB, G8, ECBEST, OSDC], effOnly=[GB, G8], xr=[3.0, 4.5])])
TC_STYLE = {'tc1': st_('--s1', 'circle'), 'tc2d': st_('--s8', 'square'), 'tc4d': st_('--s7', 'diamond'),
            'tc8d': st_('--s3', 'triangle', width=2), 'esD5K5': st_('--s2', 'star', width=2.6),
            'esD6K5': st_('--s5', 'star', dash='6 4')}
figspec('earlystop', [dict(label='%s bw%d' % ('plain H' if cfg[0] == 'H' else 'H_ext', cfg[1]), curves=[
    fc(TCC[cfg, r_], dict(TC_STYLE[r_], label=TC_RULE_LAB[r_])) for r_ in TC_RULES if (cfg, r_) in TCC],
    refs=[ASCED, GB, G8, EC, ECBEST], effOnly=[GB, G8], xr=[3.0, 4.5]) for cfg in TC_CFGS], tab_label='Configuration')
EC_SPLIT_COL = {'minllr': '--s1', 'maxunsat': '--s2', 'stateFirst': '--s5'}
for pcm in EC_PCMS:
    figspec('ec_' + pcm.lower(), [dict(label='', curves=[
        fc(ECC[pcm, comp, split], st_(EC_SPLIT_COL[split], 'circle' if comp == 'normonly' else 'square',
                                      '' if comp == 'normonly' else '6 4', 2 if comp == 'normonly' else 1.6,
                                      label='%s · %s' % (EC_SPLIT_LAB[split].replace(' (reference)', ''), EC_COMP_LAB[comp])))
        for comp in ('normonly', 'dflt') for split in EC_SPLITS], refs=[ASCED, BP], xr=[EC_SNRS[0], EC_SNRS[-1]])])
SCAN_STYLE = {'std16': st_('--s4', 'circle'), 'acu16': st_('--s6', 'square'), 'acu64': st_('--s1', 'triangle', width=2.2)}
for cd in CCODES:
    figspec('ccsds_' + cd.lower(), [dict(label='', curves=[
        fc(SCAN[cd, v], dict(SCAN_STYLE[v], label=SCAN_LAB[v])) for v in SCANV],
        refs=[CREF[cd, k] for k, _, _ in CREF_SPEC[cd]] + [GATED[cd, g] for g in GATES if cd in GW],
        effOnly=[GATED[cd, g] for g in GATES if cd in GW], xr=[CS_SNRS[cd][0], CS_SNRS[cd][-1]])])

ES_SC_COLOR = {HB: '--s1', XB: '--s3', H16: '--s6', X16: '--s7'}
ES_SCATTER = dict(
    cfgs=[dict(label=tc_cfg_lab(cfg), color=ES_SC_COLOR[cfg],
               tc=[[TCC[cfg, r_], r_] for r_ in TC_TCS if (cfg, r_) in TCC],
               es=[[TCC[cfg, r_], r_] for r_ in ('esD5K5', 'esD6K5') if (cfg, r_) in TCC]) for cfg in TC_CFGS],
    refs=[ASCED, GB, G8, EC, ECBEST, BP])


# ---------------------------------------------------------------- v6 figures: waterfalls with the genie bound, x-y figures vs W0
PS_STYLE = {('S1', 64, 128): st_('--s2', 'star', width=2.6), ('S2', 64, 64): st_('--s6', 'diamond', width=2),
            ('S1', 64, 64): st_('--s7', 'square'), ('S1F', 64, 64): st_('--s8', 'square', dash='6 4'),
            ('G1', 64, 64): st_('--s4', 'triangle', dash='6 4'), ('G1', 64, 128): st_('--s4', 'circle', dash='6 4'),
            ('GA', 64, 64): st_('--s3', 'circle', dash='2 3', width=2),
            ('S1', 16, 16): st_('--s2', 'square'), ('S3', 16, 16): st_('--s6', 'diamond'), ('S1', 16, 64): st_('--s7', 'star', width=2.2)}
figspec('ps_waterfall', [
    dict(label='W 64', curves=[
        fc(OLD64, st_('--s1', 'circle', dash='6 4', label='old score (unsat_checks), W0 64')),
        fc(OLD, st_('--s1', 'triangle', label='old score (unsat_checks), W0 1024 (peak 2048)')),
        fc(S1_64, dict(PS_STYLE['S1', 64, 64], label='S1, W0 64 (peak 128)')),
        fc(S1H, dict(PS_STYLE['S1', 64, 128], label='S1, W0 128 (peak 256)')),
        fc(S2H, dict(PS_STYLE['S2', 64, 64], label='S2, W0 64 (peak 128)')),
        fc(G1_64, dict(PS_STYLE['G1', 64, 64], label='genie at the first prune only, W0 64')),
        fc(GA64, dict(PS_STYLE['GA', 64, 64], label='genie bound: correct path kept at every prune, W0 64'))],
        refs=[ASCED, GB, G8, ECBEST, OSDC], effOnly=[GB, G8], xr=[3.0, 4.5]),
    dict(label='W 16', curves=[
        fc(FPWC[16, 16], st_('--s1', 'circle', dash='6 4', label='old score, W0 16 (peak 32)')),
        fc(FPWC[16, 64], st_('--s1', 'triangle', label='old score, W0 64 (peak 128)')),
        fc(PSC['S1', 16, 16], dict(PS_STYLE['S1', 16, 16], label='S1, W0 16 (peak 32)')),
        fc(PSC['S3', 16, 16], dict(PS_STYLE['S3', 16, 16], label='S3 (24 features), W0 16 (peak 32)')),
        fc(PSC['S1', 16, 64], dict(PS_STYLE['S1', 16, 64], label='S1, W0 64 (peak 128)'))],
        refs=[ASCED, GB, G8, OSDC], effOnly=[GB, G8], xr=[3.0, 4.5])], tab_label='Steady-state beam width W')

XYFIGS = collections.OrderedDict()
SNR_COL = {3.0: '--s1', 3.5: '--s6', 4.0: '--s2', 4.5: '--s3'}


def xytip(title, *lines):
    return [title] + [x for x in lines if x]


def fpw_pt_tip(p, extra=''):
    return xytip('W %d, W0 %d, %.1f dB' % (p['bw'], p['fpw'], p['snr']),
                 'FER %.3e (%d FE / %s frames) · effort %s it/frame · peak %d paths' % (
                     p['fer'], p['errors'], '{:,}'.format(p['trials']), eff_txt(p['effort']), p['peak_active_max']),
                 'P(correct path pruned) %.2e: first prune %.2e, later %.2e · PRUNED share of errors %.2f' % (
                     p['p_elim'], p['p_elim_first'], p['p_elim_later'], p['pruned_share_of_errors']),
                 extra, p.get('src') or p['source'])


def xyspec(fid, tabs, xlabel, xticks, tab_label=None):
    for t in tabs:
        ids0 = {s['id'] for s in t['panels'][0]['series']}
        for pn in t['panels']:
            for s in pn['series']:
                assert s['id'] in ids0, (fid, s['id'])   # the legend (built from panel 0) toggles every series
                for q in s['pts']:
                    assert q[1] is None or math.isfinite(q[1]), (fid, s['id'])
    XYFIGS[fid] = dict(tabs=tabs, xlabel=xlabel, xlog=True, xticks=list(xticks), tabLabel=tab_label, def_=0)


_fpw_tabs = []
for bw, ws in FPW_W0.items():
    fer_s, pe_s = [], []
    for s in S4:
        pts = [[w, FPWP[bw, w, 'esD5K5', s]['fer'], fpw_pt_tip(FPWP[bw, w, 'esD5K5', s])] for w in ws]
        fer_s.append(dict(id='s%.1f' % s, label='%.1f dB' % s, color=SNR_COL[s], shape='circle', width=1.9, pts=pts))
        fer_s.append(dict(id='s%.1f' % s, label='aSCED-48 %.1f dB' % s, color=SNR_COL[s], dash='2 3', width=1.1, markers=False,
                          nolegend=True, pts=[[ws[0], pt(ASCED, s)['fer'], None], [ws[-1], pt(ASCED, s)['fer'], None]]))
        pe_s.append(dict(id='s%.1f' % s, label='%.1f dB, all prunes' % s, color=SNR_COL[s], shape='circle', width=1.9,
                         pts=[[w, FPWP[bw, w, 'esD5K5', s]['p_elim'], fpw_pt_tip(FPWP[bw, w, 'esD5K5', s])] for w in ws]))
        pe_s.append(dict(id='s%.1f' % s, label='%.1f dB, first prune' % s, color=SNR_COL[s], shape='square', dash='6 4',
                         width=1.4, nolegend=True,
                         pts=[[w, FPWP[bw, w, 'esD5K5', s]['p_elim_first'], fpw_pt_tip(FPWP[bw, w, 'esD5K5', s])] for w in ws]))
    _fpw_tabs.append(dict(label='W %d' % bw, panels=[
        dict(title='FER vs first-prune width W0 (dotted: aSCED-48 at the same Eb/N0)', ylabel='FER', series=fer_s),
        dict(title='P(correct path eliminated) vs W0 (solid: any prune, dashed: first prune)',
             ylabel='P(correct path pruned)', series=pe_s)]))
xyspec('fpw_scan', _fpw_tabs, 'first-prune width W0 (log)', (16, 32, 64, 128, 256, 512, 1024), 'Steady-state beam width W')

PSX_SER = (('old', 'old score (unsat_checks)', '--s1', 'triangle', '', 1.9),
           ('S1', 'S1', '--s2', 'star', '', 2.4), ('S2', 'S2', '--s6', 'diamond', '', 2),
           ('S1F', 'S1, first prune only', '--s8', 'square', '6 4', 1.6), ('G1', 'genie, first prune only', '--s4', 'circle', '6 4', 1.6),
           ('GA', 'genie at every prune (bound)', '--s3', 'circle', '2 3', 2),
           ('QB', 'quantum beam-search score (qbeam)', '--s5', 'diamond', '8 3 2 3', 1.6))
_ps_tabs = []
for s in S4:
    fer_s, pe_s = [], []
    for key, lab, col, shp, dash, wd in PSX_SER:
        if key == 'old':
            pl = [FPWP[64, w, 'esD5K5', s] for w in FPW_W0[64]]
        elif key == 'QB':
            pl = [QBP[w, s] for w in QB_W0]
        else:
            pl = [PSP[key, 64, w, s] for w in (64, 128) if (key, 64, w, s) in PSP]
        if not pl:
            continue
        fer_s.append(dict(id=key, label=lab, color=col, shape=shp, dash=dash, width=wd,
                          pts=[[p['fpw'], p['fer'], fpw_pt_tip(p, '' if key == 'old' else 'prune score: %s' % (
                              QB_DESC if key == 'QB' else PS_DESC[key]))] for p in pl]))
        pe_s.append(dict(id=key, label=lab, color=col, shape=shp, dash=dash, width=wd,
                         pts=[[p['fpw'], p['p_elim'], fpw_pt_tip(p)] for p in pl if p['p_elim'] > 0]))
    for rid, lab, dash in ((OSDC, 'OSD-4 (≈ ML)', ''), (ASCED, 'aSCED-48', '8 3 2 3')):
        fer_s.append(dict(id=rid, label=lab, color='--c-ref', dash=dash, width=1.3, markers=False,
                          pts=[[64, pt(rid, s)['fer'], None], [1024, pt(rid, s)['fer'], None]]))
    _ps_tabs.append(dict(label='%.1f dB' % s, panels=[
        dict(title='FER vs first-prune width W0, W 64, by prune score', ylabel='FER', series=fer_s),
        dict(title='P(correct path eliminated) vs W0 (genie: 0, not drawn)', ylabel='P(correct path pruned)', series=pe_s)]))
xyspec('ps_fpw', _ps_tabs, 'first-prune width W0 (log)', (64, 128, 256, 512, 1024), 'Eb/N0')


# ---- S1 + early stop on CCSDS: RESULTS/ccsds_S1 (jobs 595302 FER, 595303 OSD, 595343 early-stop replay; lib
# feature/prune-scores @2b0c7a3, .venv-psc). S1 weights fixed from 5G. A = S1 W0 128, B = S1 W0 64, C = old W0 1024,
# D = old W0 128, E = old W0 256 (= the beam_scan tc1 row + esD5K5); all W 64, esD5K5.
CS_J = _rj(os.path.join(RES, 'ccsds_S1', 'summary.json'))
CS_CFG = {'A': ('S1', 128), 'B': ('S1', 64), 'C': ('old', 1024), 'D': ('old', 128), 'E': ('old', 256)}
CS_LAB = {'A': 'A: S1, W0 128 (peak 256)', 'B': 'B: S1, W0 64 (peak 128)', 'C': 'C: old score, W0 1024 (peak 2048)',
          'D': 'D: old score, W0 128 (peak 256)', 'E': 'E: old score, W0 256 (peak 512)'}
CS1_SNRS = {'CCSDS128': (3.0, 3.5, 4.0, 4.5, 5.0), 'CCSDS256': (2.5, 3.0, 3.5, 4.0)}
CSP = {}
for f_ in sorted(glob.glob(os.path.join(RES, 'ccsds_S1', '0*_CCSDS*', 'result.json'))):
    r = _rj(f_)
    sdir = os.path.relpath(os.path.dirname(f_), WT)
    cd_, cfg_ = r['tag'].split('_')[0], r['tag'].split('_')[1]
    sc_, w0_ = CS_CFG[cfg_]
    assert (r['pcm'], int(r['beam_width']), int(r['first_prune_width'])) == (cd_, 64, w0_), sdir
    assert (r['prune_timing'], r['score_policy'], r['split_policy'], r['mask']) == ('after_chunk', 'unsat_checks', 'max_unsat', 'all'), sdir
    assert (r['prune_score'], r['prune_weights']) == (('linear', 'bethe_msg:1;pm_ch:2') if sc_ == 'S1' else ('', '')), sdir
    so = r['stop_options']
    assert (so['target_converged'], so['stop_extra_rounds']) == (64, 5) and abs(so['accept_max_discrepancy'] - 5 * 2 * 10 ** (r['snr'] / 10)) < 1e-4, sdir
    sm = CS_J['beam']['%s|%s|%.1f' % (cd_, cfg_, r['snr'])]
    assert (sm['fe'], sm['trials']) == (r['errors'], r['trials']) and _close(sm['fer'], r['fer']), sdir
    assert _close(sm['effort'], r['average_beam_search_effort']) and r['errors'] >= 300, sdir
    CSP[cd_, cfg_, round(r['snr'], 1)] = dict(sm, src=sdir, row=int(os.path.basename(sdir)[:4]))
assert sorted(CSP) == sorted((cd_, c_, s_) for cd_, ss_ in CS1_SNRS.items() for c_ in CS_CFG for s_ in ss_)
CSC = {}
for cd_, ss_ in CS1_SNRS.items():
    _cg_c = curves[SCAN[cd_, 'acu64']]['cg']
    for c_, (sc_, w0_) in CS_CFG.items():
        pts = [dict(x=s_, fer=CSP[cd_, c_, s_]['fer'], fe=CSP[cd_, c_, s_]['fe'], n=CSP[cd_, c_, s_]['trials'],
                    eff=CSP[cd_, c_, s_]['effort'], lat=CSP[cd_, c_, s_]['latency'], src=CSP[cd_, c_, s_]['src'],
                    info='row %04d · job 595302 · peak %d paths (%.1f on average) · %.1e of frames reach the first prune · '
                         'PRUNED share of the FE %.2f' % (CSP[cd_, c_, s_]['row'], CSP[cd_, c_, s_]['peak_max'],
                                                          CSP[cd_, c_, s_]['peak_avg'], CSP[cd_, c_, s_]['first_prune'],
                                                          CSP[cd_, c_, s_]['pruned_share'])) for s_ in ss_]
        CSC[cd_, c_] = fig_curve(
            'cs1:%s:%s' % (cd_, c_), '%s, %s' % (CS_LAB[c_].split(' (')[0], CODE_LABEL[cd_]),
            '%s · plain H · acu · max_unsat · all VNs · W 64 · W0 %d (peak %d) · early stop D/L_c ≤ 5 within K = 5 · %s · '
            'RESULTS/ccsds_S1, job 595302, lib feature/prune-scores @2b0c7a3' % (
                CODE_LABEL[cd_], w0_, 2 * w0_, 'prune score S1 = bethe_msg + 2·pm_ch with the 5G weights (not refitted)'
                if sc_ == 'S1' else 'pruned by unsat_checks (old score)'), 'H', 'ccsds_S1', pts, cg=_cg_c, code=cd_)
# OSD references (sweeps/osd/osd.cpp genie mode; n = 256 needs the OSD_W=4 build); pooled parts from summary.json
CS_OSD = {}
for cd_, lab_ in (('CCSDS128', 'OSD-4'), ('CCSDS256', 'OSD-3'), ('CCSDS256', 'OSD-4')):
    pts = []
    for k_, v_ in sorted(CS_J['osd'].items()):
        c0, l0, s0 = k_.split('|')
        if (c0, l0) != (cd_, lab_):
            continue
        assert v_['complete'] and v_['fe'] >= 300 and _close(v_['fer'], v_['fe'] / v_['trials']), k_
        pts.append(dict(x=float(s0), fer=v_['fer'], fe=v_['fe'], n=v_['trials'], eff=None, lat=None,
                        src='RESULTS/ccsds_S1/osd/%s_%s' % (cd_.lower(), lab_.lower().replace('-', '')),
                        info='ML-certain FE (OSD output more likely than the sent codeword): %d of %d · %d part(s) pooled' % (
                            v_['ml'], v_['fe'], v_['parts'])))
    near_ml = cd_ == 'CCSDS128'
    CS_OSD[cd_, lab_] = fig_curve(
        'ref:%s_%s' % (lab_.lower().replace('-', ''), cd_.lower()), '%s %s' % (lab_, '(≈ ML)' if near_ml else '(not ML)'),
        'Exact OSD order %s on %s, all-zero codeword (sweeps/osd/osd.cpp genie mode%s; jobs 595303). %s' % (
            lab_[-1], CODE_LABEL[cd_], ', built with -DOSD_W=4 for n = 256' if not near_ml else '',
            'Near ML: 64–84% of its FE are ML-certain.' if near_ml else
            'Far from ML on this code (almost no ML-certain FE): an upper bound on the ML FER, not an ML reference.'),
        'H', 'ccsds_S1', pts, beam=False, code=cd_)
    REF_STYLES[CS_OSD[cd_, lab_]] = dict(color='--c-ref', dash='' if near_ml else '3 3', width=1.3)
assert [round(q['x'], 1) for q in curves[CS_OSD['CCSDS128', 'OSD-4']]['pts']] == [3.0, 3.5, 4.0, 4.5]
for c_, ml_ in ((('CCSDS256', 'OSD-3'), 0), (('CCSDS256', 'OSD-4'), 1)):
    assert sum(CS_J['osd'][k]['ml'] for k in CS_J['osd'] if k.startswith('%s|%s|' % c_)) == ml_, c_
# aSCED-31 (TCOM ensemble) on CCSDS(256,128) as used by RESULTS/ccsds_S1: hungry-benz-b765c0 RESULTS/soft_asced_ccsds/asced31_b0
# (Simulation_Env, ungated; same frames-per-SNR protocol as the gated runs). It has a 4.0 dB point, unlike the older
# fig_4_random_cw curve of the scan section (which agrees within 0.1-9 %%).
A31_DIR = os.path.join(GATED_ROOT, 'RESULTS', 'soft_asced_ccsds', 'asced31_b0')
_a31 = []
for s_ in CS1_SNRS['CCSDS256']:
    st_j = _rj(os.path.join(A31_DIR, 'snr%.1f' % s_, 'stats.json'))
    fe_, n_ = list(st_j['frame_errors'].values())[0], list(st_j['trials'].values())[0]
    sm = CS_J['asced31']['CCSDS256|%.1f' % s_]
    assert fe_ == sm['fe'] and _close(fe_ / n_, sm['fer'], 1e-9) and fe_ >= 300, s_
    _a31.append(dict(x=s_, fer=fe_ / n_, fe=fe_, n=n_, eff=sm['effort'], lat=None,
                     src='hungry-benz-b765c0/RESULTS/soft_asced_ccsds/asced31_b0/snr%.1f' % s_,
                     info='ungated (ensemble on every frame); gated efforts: BP-fail gate %.1f, 8-iteration gate %.1f' % (
                         sm['gated_bpfail'], sm['gated8'])))
CS_A31 = fig_curve('ref:asced31tcom_ccsds256', 'aSCED-31 (TCOM ensemble, ungated FER)',
                   'aSCED-31 on CCSDS(256,128), TCOM ensemble, no BP first stage (Simulation_Env); the FER reference of '
                   'RESULTS/ccsds_S1 (summary.json -> asced31).', 'H', 'ccsds_S1', _a31, beam=False, code='CCSDS256')
REF_STYLES[CS_A31] = dict(color='--c-ref', dash='8 3 2 3', width=1.3)
for s_ in (2.5, 3.0, 3.5):
    _o = pt(CREF['CCSDS256', 'aSCED'], s_)['fer'] / pt(CS_A31, s_)['fer']
    assert abs(_o - 1) < 0.1, (s_, _o)
CS_REFS = {'CCSDS128': [CREF['CCSDS128', 'aSCED'], CREF['CCSDS128', 'EC'], CS_OSD['CCSDS128', 'OSD-4']],
           'CCSDS256': [CS_A31, CREF['CCSDS256', 'EC'], CS_OSD['CCSDS256', 'OSD-3'], CS_OSD['CCSDS256', 'OSD-4'],
                        GATED['CCSDS256', 'bpfail'], GATED['CCSDS256', 'it8']]}
# ---- CCSDS(256,128) follow-up: RESULTS/ccsds_S1_followup (jobs 595414 dumps, 595470 offline, 597510 refit, 595422
# FER; lib feature/prune-score-qbeam @b673d77, .venv-qb). F = S1 W0 256, G = S1 W0 1024 (W 64, esD5K5). The genie rows
# (0009-0011 cancelled, 0012 = 0 FE in 1e10 frames) are NOT used (caveats).
FU_DIR = os.path.join(RES, 'ccsds_S1_followup')
FU_J = _rj(os.path.join(FU_DIR, 'fer_summary.json'))
FU_OFF = _rj(os.path.join(FU_DIR, 'offline.json'))['dumps']
FU_RF = _rj(os.path.join(FU_DIR, 'refit.json'))
FU_CFG = {'F': 256, 'G': 1024}
FU_LAB = {'F': 'F: S1, W0 256 (peak 512)', 'G': 'G: S1, W0 1024 (peak 2048)'}
FUP = {}
for f_ in sorted(glob.glob(os.path.join(FU_DIR, '0*_CCSDS256_[FG]_*', 'result.json'))):
    r = _rj(f_)
    sdir = os.path.relpath(os.path.dirname(f_), WT)
    c_, s_ = r['config'], round(r['snr'], 1)
    assert (r['pcm'], int(r['beam_width']), int(r['first_prune_width'])) == ('CCSDS256', 64, FU_CFG[c_]), sdir
    assert (r['prune_score'], r['prune_weights'], str(r['prune_genie']), r['prune_stages']) == ('linear', 'bethe_msg:1;pm_ch:2', '0', 'all'), sdir
    sm = FU_J[c_][CS1_SNRS['CCSDS256'].index(s_)]
    assert sm['fe'] == r['errors'] and _close(sm['fer'], r['fer']) and _close(sm['eff'], r['average_beam_search_effort']) and r['errors'] >= 300, sdir
    FUP[c_, s_] = dict(fer=r['fer'], fe=r['errors'], trials=r['trials'], effort=r['average_beam_search_effort'],
                       latency=r['average_beam_search_latency'], first=sm['first'], src=sdir, row=int(os.path.basename(sdir)[:4]))
assert sorted(FUP) == sorted((c_, s_) for c_ in FU_CFG for s_ in CS1_SNRS['CCSDS256']), sorted(FUP)
for c_, s_ in (('A', 2.5), ('C', 4.0)):   # A / C of fer_summary.json are the ccsds_S1 rows already on the page
    sm = FU_J[c_][CS1_SNRS['CCSDS256'].index(s_)]
    assert sm['fe'] == CSP['CCSDS256', c_, s_]['fe'] and _close(sm['fer'], CSP['CCSDS256', c_, s_]['fer']), (c_, s_)
for c_ in FU_CFG:
    CSC['CCSDS256', c_] = fig_curve(
        'cs1fu:CCSDS256:%s' % c_, '%s, %s' % (FU_LAB[c_].split(' (')[0], CODE_LABEL['CCSDS256']),
        '%s · plain H · acu · max_unsat · all VNs · W 64 · W0 %d (peak %d) · early stop D/L_c ≤ 5 within K = 5 · prune score '
        'S1 = bethe_msg + 2·pm_ch with the 5G weights · RESULTS/ccsds_S1_followup, job 595422, lib feature/prune-score-qbeam '
        '@b673d77' % (CODE_LABEL['CCSDS256'], FU_CFG[c_], 2 * FU_CFG[c_]), 'H', 'ccsds_S1_followup',
        [dict(x=s_, fer=FUP[c_, s_]['fer'], fe=FUP[c_, s_]['fe'], n=FUP[c_, s_]['trials'], eff=FUP[c_, s_]['effort'],
              lat=FUP[c_, s_]['latency'], src=FUP[c_, s_]['src'],
              info='row %04d · job 595422 · %.1e of frames reach the first prune' % (FUP[c_, s_]['row'], FUP[c_, s_]['first']))
         for s_ in CS1_SNRS['CCSDS256']], cg=curves[SCAN['CCSDS256', 'acu64']]['cg'], code='CCSDS256')
    CS_LAB[c_] = FU_LAB[c_]
# error origin of the real S1 runs (RESULTS/ccsds_S1_followup/README.md "Where the errors come from"): FE, lost at the
# first prune, lost at a later prune, at 3.0 / 3.5 dB
FU_ORIGIN = {k_: tuple((FU_OFF['%s_snr%s' % (dn_, s_)]['res']['errors'], FU_OFF['%s_snr%s' % (dn_, s_)]['res']['attrib']['lost_first'],
                        FU_OFF['%s_snr%s' % (dn_, s_)]['res']['attrib']['lost_later']) for s_ in ('3', '3.5'))
             for k_, dn_ in (('S1 W0 64 (B)', 'S1_fpw64_all'), ('S1 W0 128 (A)', 'S1_fpw128_all'), ('old W0 64', 'old_fpw64_all'))}
for v_ in FU_ORIGIN.values():
    assert all(x[0] == x[1] + x[2] for x in v_), v_
with open(os.path.join(FU_DIR, 'README.md')) as fh:
    _fu_md = fh.read()
for k_, v_ in (('S1 W0 64, 3.0 / 3.5 dB', 'S1 W0 64 (B)'), ('S1 W0 128, 3.0 / 3.5 dB', 'S1 W0 128 (A)'), ('old W0 64, 3.0 / 3.5 dB', 'old W0 64')):
    _a, _b = FU_ORIGIN[v_]
    assert ('| %s | %d / %d | %d / %d | %d / %d |' % (k_, _a[0], _b[0], _a[1], _b[1], _a[2], _b[2])) in _fu_md, k_
FU_LATER = [x[2] / x[0] for k_ in ('S1 W0 64 (B)', 'S1 W0 128 (A)') for x in FU_ORIGIN[k_]]
FU_SC = {}   # first / later prune losses and S1 AUC of the real S1 runs (offline.json)
for k_ in ('S1_fpw64_all_snr3', 'S1_fpw64_all_snr3.5', 'S1_fpw128_all_snr3', 'S1_fpw128_all_snr3.5', 'old_fpw64_all_snr3', 'old_fpw64_all_snr3.5'):
    FU_SC[k_] = FU_OFF[k_]['res']
CS1_STYLE = {'A': st_('--s2', 'star', width=2.6), 'B': st_('--s7', 'square'), 'C': st_('--s1', 'triangle'),
             'D': st_('--s1', 'circle', dash='6 4'), 'E': st_('--s4', 'diamond', dash='2 3'),
             'F': st_('--s3', 'star', dash='4 2', width=2.0), 'G': st_('--s5', 'star', dash='1 2', width=2.0)}
figspec('ccsds_s1', [dict(label=CODE_LABEL[cd_], curves=[fc(CSC[cd_, c_], dict(CS1_STYLE[c_], label=CS_LAB[c_]))
                                                         for c_ in list(CS_CFG) + (list(FU_CFG) if cd_ == 'CCSDS256' else [])],
                          refs=CS_REFS[cd_], effOnly=[GATED[cd_, g] for g in GATES if cd_ in GW],
                          xr=[CS1_SNRS[cd_][0], CS1_SNRS[cd_][-1]]) for cd_ in CS1_SNRS], tab_label='Code')


def csr(cd_, a_, b_, s_):
    return R(CSC[cd_, a_], CSC[cd_, b_], s_)


CS_AC = {cd_: [csr(cd_, 'A', 'C', s_)['r'] for s_ in CS1_SNRS[cd_]] for cd_ in CS1_SNRS}
CS_AD = {cd_: [csr(cd_, 'A', 'D', s_)['r'] for s_ in CS1_SNRS[cd_]] for cd_ in CS1_SNRS}
CS_BC = {cd_: [csr(cd_, 'B', 'C', s_)['r'] for s_ in CS1_SNRS[cd_]] for cd_ in CS1_SNRS}
assert max(CS_AC['CCSDS128']) < 1 and min(CS_AC['CCSDS256']) > 1.3 and max(CS_AD['CCSDS256']) < 1
for s_, w in zip(CS1_SNRS['CCSDS256'], ('1.34', '1.35', '1.56', '1.79')):
    hcheck('CCSDS256 A/C %.1f dB' % s_, '%.2f' % csr('CCSDS256', 'A', 'C', s_)['r'], w)
for s_, w in zip(CS1_SNRS['CCSDS128'], ('0.88', '0.78', '0.84', '0.86', '0.92')):
    hcheck('CCSDS128 A/C %.1f dB' % s_, '%.2f' % csr('CCSDS128', 'A', 'C', s_)['r'], w)
CS_FC = [csr('CCSDS256', 'F', 'C', s_)['r'] for s_ in CS1_SNRS['CCSDS256']]
CS_GC = [csr('CCSDS256', 'G', 'C', s_)['r'] for s_ in CS1_SNRS['CCSDS256']]
for s_, w in zip(CS1_SNRS['CCSDS256'], ('1.24', '1.19', '1.21', '1.36')):
    hcheck('CCSDS256 F/C %.1f dB' % s_, '%.2f' % csr('CCSDS256', 'F', 'C', s_)['r'], w)
for s_, w in zip(CS1_SNRS['CCSDS256'], ('0.87', '0.87', '0.76', '0.78')):
    hcheck('CCSDS256 G/C %.1f dB' % s_, '%.2f' % csr('CCSDS256', 'G', 'C', s_)['r'], w)
assert min(CS_FC) > 1.1 and max(CS_GC) < 0.9
CS_ES = CS_J['earlystop']
CS_TC1 = {cd_: [s_ for s_ in CS1_SNRS[cd_] if '%s|%.1f' % (cd_, s_) in CS_J['tc1']] for cd_ in CS1_SNRS}
for cd_ in CS1_SNRS:   # the tc1 rows of summary.json are the beam_scan acu64 points already on the page
    for s_ in CS_TC1[cd_]:
        t_ = CS_J['tc1']['%s|%.1f' % (cd_, s_)]
        assert t_['fe'] == pt(SCAN[cd_, 'acu64'], s_)['fe'] and _close(t_['fer'], pt(SCAN[cd_, 'acu64'], s_)['fer']), (cd_, s_)
CS_ETC = {cd_: [(R(CSC[cd_, 'E'], SCAN[cd_, 'acu64'], s_)['r'], R(CSC[cd_, 'E'], SCAN[cd_, 'acu64'], s_)['er'])
                for s_ in CS_TC1[cd_]] for cd_ in CS1_SNRS}
CS_PRUNED = [CSP[k]['pruned_share'] for k in CSP]
CS_R1 = {cd_: [v_['frac_stop_at_r1'] for k_, v_ in CS_ES.items() if k_.startswith(cd_)] for cd_ in CS1_SNRS}
assert all(v_['lost'] == 0 for v_ in CS_ES.values())
CS_RESC = (sum(v_['rescued'] for v_ in CS_ES.values()), sum(v_['fe_tc1'] for v_ in CS_ES.values()),
           max(v_['rescued'] for v_ in CS_ES.values()))


def xy_div(fid):
    assert fid in XYFIGS, fid
    return '<div class="fig" data-xyfig="%s"></div>' % fid


# ---------------------------------------------------------------- v6 section HTML: first-prune width scan
def frsig(a, b):
    r_ = a['fer'] / b['fer']
    return r_, r_ * math.sqrt(1 / a['errors'] + 1 / b['errors'])


for bw, ws in FPW_W0.items():   # FER falls monotonically with W0 at every SNR
    for s in S4:
        f_ = [FPWP[bw, w, 'esD5K5', s]['fer'] for w in ws]
        assert all(a > b for a, b in zip(f_, f_[1:])), (bw, s, f_)
_sat = {s: frsig(FPWP[64, 1024, 'esD5K5', s], FPWP[64, 512, 'esD5K5', s]) for s in S4}
assert all(abs(_sat[s][0] - 1) < _sat[s][1] for s in (4.0, 4.5)), _sat   # saturates at 512 for >= 4 dB (within 1 sigma)
_w_not_W = [frsig(FPWP[16, 256, 'esD5K5', s], FPWP[64, 256, 'esD5K5', s]) for s in S4]
_tc1 = {s: frsig(FPWP[64, 1024, 'tc1', s], FPWP[64, 128, 'tc1', s]) for s in (3.5, 4.0)}
_w64 = [frsig(FPWP[64, 1024, 'esD5K5', s], FPWP[64, 64, 'esD5K5', s])[0] for s in S4]
_w64e = [FPWP[64, 1024, 'esD5K5', s]['effort'] / FPWP[64, 64, 'esD5K5', s]['effort'] for s in S4]
FPW_POINTS = [
    ('FER falls monotonically with W0', 'at every Eb/N0 for both W. W 64: W0 64 → 1024 gives %s× the FER at %s× the '
     'average effort (3.0 / 3.5 / 4.0 / 4.5 dB).' % (xl(_w64), xl(_w64e))),
    ('The correct path is lost at the first prune', 'from W0 ≥ 4W on, at least %.0f%% of all correct-path eliminations '
     'happen at the first prune (the cut from up to 2·W0 candidates back to W); the later-prune part shrinks about 2–4× per '
     'W0 doubling.' % (100 * min(FPW_FIRST4))),
    ('Saturation around W0 512 at high SNR', 'W 64, W0 512 → 1024: FER × %.2f±%.2f at 4.0 dB and × %.2f±%.2f at 4.5 dB, where '
     'the PRUNED share of the errors is down to %.0f%% / %.0f%% at W0 1024; at 3.0 / 3.5 dB W0 1024 still helps (× %.2f / %.2f, '
     'PRUNED share %.0f%% / %.0f%%).' % (
         _sat[4.0][0], _sat[4.0][1], _sat[4.5][0], _sat[4.5][1], 100 * FPWP[64, 1024, 'esD5K5', 4.0]['pruned_share_of_errors'],
         100 * FPWP[64, 1024, 'esD5K5', 4.5]['pruned_share_of_errors'], _sat[3.0][0], _sat[3.5][0],
         100 * FPWP[64, 1024, 'esD5K5', 3.0]['pruned_share_of_errors'], 100 * FPWP[64, 1024, 'esD5K5', 3.5]['pruned_share_of_errors'])),
    ('W0, not W', 'W 16 with W0 256 is at %s× the FER of W 64 with W0 256 at about the same effort.' % ' / '.join(
        '%.2f' % x[0] for x in _w_not_W)),
    ('Cost', 'the round before the first prune runs 2·W0 paths (peak 2048 at W0 1024) and costs about %.0f BP iterations on '
     'each frame that reaches it (W 64, W0 1024, 3.0 dB); only %s of frames reach it at W0 1024 (3.0 / 3.5 / 4.0 / 4.5 dB), '
     'so the average effort grows mainly at low SNR (%s → %s at 3.0 dB, %s → %s at 4.5 dB for W0 64 → 1024).' % (
         FPWP[64, 1024, 'esD5K5', 3.0]['first_prune_round_effort_per_pruned_frame'],
         ' / '.join('%.1e' % FPWP[64, 1024, 'esD5K5', s]['frac_trials_pruned'] for s in S4),
         eff_txt(FPWP[64, 64, 'esD5K5', 3.0]['effort']), eff_txt(FPWP[64, 1024, 'esD5K5', 3.0]['effort']),
         eff_txt(FPWP[64, 64, 'esD5K5', 4.5]['effort']), eff_txt(FPWP[64, 1024, 'esD5K5', 4.5]['effort']))),
    ('Without early stop W0 does not matter', 'tc1 (first codeword), W 64, W0 128 → 1024: × %.2f±%.2f at 3.5 dB and × %.2f±%.2f '
     'at 4.0 dB; its errors are wrong first codewords, not prunes. W0 and the stop rule have to be designed together.' % (
         _tc1[3.5][0], _tc1[3.5][1], _tc1[4.0][0], _tc1[4.0][1])),
]


def fpw_table(bw):
    out = ['<table class="lb"><thead><tr><th>W / W0</th>']
    out.extend('<th>%.1f dB</th>' % s for s in S4)
    out.append('</tr></thead><tbody>')
    for w in FPW_W0[bw]:
        p0 = FPWP[bw, w, 'esD5K5', 3.0]
        out.append('<tr%s><td><span class="lbname">W %d · W0 %d</span><div class="lbsub">peak %d paths; rows %s</div></td>' % (
            ' class="hl"' if (bw, w) == (64, 1024) else '', bw, w, p0['peak_active_max'],
            E(', '.join('%04d' % FPWP[bw, w, 'esD5K5', s]['row'] for s in S4))))
        for s in S4:
            p = FPWP[bw, w, 'esD5K5', s]
            fs = fpw_first_share(p)
            out.append('<td><div class="fer">%s</div><div class="rt">P(elim) %.1e · %s first</div>'
                       '<div class="eff">PRUNED %.0f%% of FE · eff %s · %d FE</div></td>' % (
                           fer_txt(p['fer']), p['p_elim'], pct(fs) if fs is not None else '–',
                           100 * p['pruned_share_of_errors'], eff_txt(p['effort']), p['errors']))
        out.append('</tr>')
    out.append('</tbody></table>')
    return ''.join(out)


def fpw_html():
    h = ['<div class="resultbox"><h3>Results <span class="pill good">verdict</span></h3><ul class="plain">%s</ul></div>' % ''.join(
        '<li><strong>%s</strong>: %s</li>' % (E(a), E(b)) for a, b in FPW_POINTS)]
    h.append('<p class="smallprint">Buttons: steady-state beam width W. Hover a marker for FER, frame errors, effort and the '
             'oracle split of correct-path losses. Left: FER; dotted horizontal lines = aSCED-48 at the same Eb/N0. Right: '
             'fraction of all frames in which the path consistent with the sent codeword was pruned (oracle loss cause '
             '<code>prune</code>); solid = any prune, dashed = the first prune only. Points with no loss are not drawn on the '
             'log axis.</p>')
    h.append(xy_div('fpw_scan'))
    h.append('<h3>W 64</h3><div class="tablewrap">%s</div>' % fpw_table(64))
    h.append('<details><summary>Table: W 16</summary><div class="tablewrap">%s</div></details>' % fpw_table(16))
    h.append('<p class="smallprint">Cell: FER; P(elim) = P(correct path pruned) over all frames and the share of it at the '
             'first prune; PRUNED = oracle PRUNED outcome / frame errors; effort in BP iterations per frame (pruned paths '
             'included); frame errors. Source: <code>RESULTS/beam_fpw/fpw_scan.json</code> and the per-task '
             '<code>result.json</code> (cross-checked). Highlighted: W0 1024, the old headline configuration.</p>')
    return ''.join(h)


# ---------------------------------------------------------------- v6 section HTML: prune scores
OFF = OFFJ['dumps']
for dn, dv in OFF.items():   # hard-decision dedup ("diversity") is a no-op everywhere
    for sc, sv in dv['scores'].items():
        for cell in sv.values():
            if 'lost_dedup' in cell:
                assert cell['lost_dedup'] == cell['lost'], (dn, sc)
OFF_ROWS = (('unsat_checks', 'unsat_checks', 'old score (baseline): #unsatisfied checks, ties by channel discrepancy'),
            ('channel_llr', 'channel_llr', 'channel discrepancy D of the hard decision'),
            ('pm_tot', 'SCL path metric (pm_tot)', 'fails: worse than #unsat; split VNs have |L| ≈ 0 after 5 iterations, so ≈ ln 2 per clamp'),
            ('pm_ch', 'pm_ch', 'path metric of the clamps with the channel LLR of the clamped VN'),
            ('ss_v2c', 'soft syndrome ss_v2c', '−Σ_c log Z_c from the v2c messages'),
            ('bethe_msg', 'bethe_msg', 'Bethe −log Z from the BP messages'),
            ('bethe_msg+2pm_ch', 'S1 = bethe_msg + 2·pm_ch', 'deployed; one fitted scalar'),
            ('clogit_3', 'S2 = 3-feature fit', 'deployed; conditional logit on pm_ch, bethe_msg, unsat_min'),
            ('clogit', 'S3 = 24-feature fit', 'deployed at W 16 only'),
            ('gbt', 'GBT', 'offline-only reference (not in the decoder)'),
            ('mlp', 'MLP 32-16', 'offline-only reference (not in the decoder)'))
OFF_COLS = (('dump_fpw1024_snr3', 'F16_bw16', 'W0 16 → W 16'), ('dump_fpw1024_snr3', 'F64_bw64', 'W0 64 → W 64'),
            ('dump_fpw1024_snr3', 'F128_bw64', 'W0 128 → W 64'), ('dump_fpw1024_snr3', 'F1024_bw64', 'W0 1024 → W 64'))
OFF_AUC = (('dump_fpw1024_snr3', 3.0), ('dump_fpw1024_snr3.5', 3.5), ('dump_fpw1024_snr4', 4.0))
OFF_LATER = 'dump_bw64_fpw64_all_snr3'


QB_OFF_ROWS = (('qbeam', 'quantum beam-search score (qbeam)', 'Ye–Wecker–Delfosse Alg. 3: iteration-averaged Σ|LLR| over '
                                                               'unclamped VNs; RESULTS/prune_qbeam'),
               ('mean_abs', 'mean |LLR| (last iteration)', 'same without the iteration average; offline only'))


def off_lost(sc, dump, col):
    return OFF[dump]['scores'][sc][col]['lost']


hcheck('offline F64 bw64 3.0 dB lost unsat / S1', '%.0f / %.0f' % (off_lost('unsat_checks', 'dump_fpw1024_snr3', 'F64_bw64'),
                                                              off_lost('bethe_msg+2pm_ch', 'dump_fpw1024_snr3', 'F64_bw64')), '227 / 59')
hcheck('offline pm_ch F16 bw16 3.0 dB lost', '%.1f' % off_lost('pm_ch', 'dump_fpw1024_snr3', 'F16_bw16'), '894 (tables.md, handoff)')


def offline_table():
    ev = {c: OFF[d]['scores']['unsat_checks'][c]['events'] for d, c, _ in OFF_COLS}
    out = ['<table><thead><tr><th>Score</th>']
    out.extend('<th>%s<br>%d events</th>' % (E(lab), ev[c]) for _, c, lab in OFF_COLS)
    out.append('<th>first | later prunes<br>(W 64 W0 64 run)</th>')
    out.extend('<th>AUC %.1f dB</th>' % s for _, s in OFF_AUC)
    out.append('</tr></thead><tbody>')
    for sc, lab, desc in OFF_ROWS:
        cls = ' class="hlrow"' if sc == 'bethe_msg+2pm_ch' else ''
        lat = OFF[OFF_LATER]['scores'][sc]
        out.append('<tr%s><td class="wrap">%s<div class="lbsub">%s</div></td>%s<td>%.0f | %.0f</td>%s</tr>' % (
            cls, E(lab), E(desc),
            ''.join('<td>%.0f</td>' % off_lost(sc, d, c) for d, c, _ in OFF_COLS), lat['first']['lost'], lat['later']['lost'],
            ''.join('<td class="%s">%.3f</td>' % ('auc-hi' if OFF[d]['scores'][sc]['F64_bw64']['auc'] >= 0.85 else '',
                                                  OFF[d]['scores'][sc]['F64_bw64']['auc']) for d, _ in OFF_AUC)))
    out.append('<tr><td class="wrap">genie<div class="lbsub">keeps every consistent candidate (by definition)</div></td>%s'
               '<td>0 | 0</td>%s</tr>' % ('<td>0</td>' * len(OFF_COLS), '<td>1</td>' * len(OFF_AUC)))
    for sc, lab, desc in QB_OFF_ROWS:   # RESULTS/prune_qbeam/offline_new.json (same frames at 3.0 / 3.5 dB; 12M frames at 4.0 dB)
        lat = QBO[OFF_LATER]['scores'][sc]
        out.append('<tr><td class="wrap">%s<div class="lbsub">%s</div></td>%s<td>%.0f | %.0f</td>%s</tr>' % (
            E(lab), E(desc), ''.join('<td>%.0f</td>' % QBO[d]['scores'][sc][c]['lost'] for d, c, _ in OFF_COLS),
            lat['first']['lost'], lat['later']['lost'],
            ''.join('<td>%.3f%s</td>' % (QBO[d]['scores'][sc]['F64_bw64']['auc'], '*' if d == 'dump_fpw1024_snr4' else '')
                    for d, _ in OFF_AUC)))
    out.append('</tbody></table>')
    return ''.join(out)


PS_TABLE_ROWS = (('fig', OLD64, 'old score, W0 64', 128), ('fig', OLD256, 'old score, W0 256', 512),
                 ('fig', OLD, 'old score, W0 1024 (old headline)', 2048),
                 ('fig', FPWC[64, 128], 'old score, W0 128', 256),
                 ('ps', ('S1', 64, 64), None, 128), ('ps', ('S1', 64, 128), None, 256), ('ps', ('S2', 64, 64), None, 128),
                 ('ps', ('S1F', 64, 64), None, 128), ('ps', ('G1', 64, 64), None, 128), ('ps', ('G1', 64, 128), None, 256),
                 ('ps', ('GA', 64, 64), None, 128), ('fig', FPWC[16, 16], 'old score, W 16, W0 16', 32),
                 ('ps', ('S1', 16, 16), None, 32), ('ps', ('S3', 16, 16), None, 32), ('fig', FPWC[16, 64], 'old score, W 16, W0 64', 128),
                 ('ps', ('S1', 16, 64), None, 128),
                 ('fig', QBC[64], 'qbeam (quantum beam-search score), W0 64', 128),
                 ('fig', QBC[128], 'qbeam (quantum beam-search score), W0 128', 256),
                 ('fig', QBC[1024], 'qbeam (quantum beam-search score), W0 1024', 2048),
                 ('fig', OSDC, 'OSD-4 (≈ ML)', None))


def ps_table():
    out = ['<table class="lb"><thead><tr><th>Configuration (W 64 unless stated)</th>']
    out.extend('<th>%.1f dB</th>' % s for s in S4)
    out.append('<th>peak</th></tr></thead><tbody>')
    for kind, key, lab, peak in PS_TABLE_ROWS:
        cid = PSC[key] if kind == 'ps' else key
        if kind == 'ps':
            lab = curves[cid]['label']
        cls = ' class="hl"' if cid == S1H else (' class="ref"' if cid in (OSDC, GA64) else '')
        out.append('<tr%s><td><span class="lbname">%s</span></td>' % (cls, E(lab)))
        for s in S4:
            q = pt(cid, s)
            if q is None:
                out.append('<td class="na">–</td>')
                continue
            rt = ''
            if cid != OLD and pt(OLD, s):
                r_ = R(cid, OLD, s)
                rt = '<div class="rt %s">%s±%.2f old W0 1024</div>' % ('good' if r_['r'] + r_['s'] < 1 else (
                    'bad' if r_['r'] - r_['s'] > 1 else ''), fx(r_['r']), r_['s'])
            out.append('<td><div class="fer">%s</div>%s<div class="eff">eff %s · %d FE</div></td>' % (
                fer_txt(q['fer']), rt, eff_txt(q['eff']), q['fe']))
        out.append('<td>%s</td></tr>' % (peak if peak else '–'))
    out.append('</tbody></table>')
    return ''.join(out)


_ga_snf = [PSP['GA', 64, 64, s]['oracle_outcomes']['SURVIVED_NOT_FOUND'] for s in S4]
_ga_fe = [PSP['GA', 64, 64, s]['errors'] for s in S4]
assert all(PSP['GA', 64, 64, s]['oracle_outcomes']['PRUNED'] == 0 for s in S4)
_s1_bw16 = [1 / rv(PSC['S1', 16, 16], FPWC[16, 16], s) for s in S4]
_s3_s1 = [rv(PSC['S3', 16, 16], PSC['S1', 16, 16], s) for s in S4]
_ga_s2 = [rv(GA64, S2H, s) for s in S4]
_s1_same = [1 / rv(S1_64, OLD64, s) for s in S4]
_s1h_eff = [pt(S1H, s)['eff'] / pt(OLD, s)['eff'] for s in S4]
_auc = lambda sc: OFF['dump_fpw1024_snr3']['scores'][sc]['F64_bw64']['auc']
PS_POINTS = [
    ('Ranking, not width, is the bottleneck', 'with the correct path kept at every prune (genie), W0 64 (peak 128) reaches '
     '%s× the FER of the old score at W0 1024 (peak 2048) at 3.0 / 3.5 / 4.0 / 4.5 dB. A genie at the first prune only is '
     'not enough at small W0: %s× the old W0 1024 at W0 64.' % (rsl(GA64, OLD), rsl(G1_64, OLD))),
    ('S1 fixes most of it', 'offline at the first prune (W0 64 → W 64, 3.0 dB) S1 loses the correct path in %.0f of %d events '
     'against %.0f for unsat_checks (AUC %.2f → %.2f), and in the later prunes %.0f against %.0f; so it is applied at every '
     'prune. In FER, S1 at W0 64 is %.1f–%.1f× below the old score at the same W0, and S1 at W0 128 is %s× the old W0 1024 '
     '(%s) at 1/8 of its peak (256 vs 2048 paths) and %s× its average effort.' % (
         off_lost('bethe_msg+2pm_ch', 'dump_fpw1024_snr3', 'F64_bw64'), OFF['dump_fpw1024_snr3']['scores']['unsat_checks']['F64_bw64']['events'],
         off_lost('unsat_checks', 'dump_fpw1024_snr3', 'F64_bw64'), _auc('unsat_checks'), _auc('bethe_msg+2pm_ch'),
         OFF[OFF_LATER]['scores']['bethe_msg+2pm_ch']['later']['lost'], OFF[OFF_LATER]['scores']['unsat_checks']['later']['lost'],
         min(_s1_same), max(_s1_same), rsl(S1H, OLD), rsig(S1H, OLD).replace(' / ', ', '), xl(_s1h_eff))),
    ('S2 is an equivalent alternative', 'S2 at W0 64 (peak 128) is %s× the old W0 1024 and %s× S1 at W0 128 (a tie within '
     '±8–10%%).' % (rsl(S2H, OLD), rsl(S2H, S1H))),
    ('What remains is the stop rule', 'under the genie no error is PRUNED; %s of its %s frame errors are SURVIVED_NOT_FOUND '
     '(correct path alive but not output before the early stop), the rest are ML errors. Genie W0 64 is still %s× OSD-4.' % (
         ' / '.join('%d' % x for x in _ga_snf), ' / '.join('%d' % x for x in _ga_fe), rsl(GA64, OSDC, fmt='%.1f'))),
    ('Small beams', 'W 16 with W0 16 (peak 32): S1 lowers the FER %.1f–%.1f× and beats the old score at W 16 W0 64; the '
     '24-feature fit S3 is %s× S1 (within the ±11%% noise).' % (min(_s1_bw16), max(_s1_bw16), xl(_s3_s1))),
    ('Learned scores', 'GBT and an MLP lose the correct path about half as often as S1 offline (%.0f / %.0f vs %.0f at W0 64, '
     '3.0 dB) but are offline-only references. Their FER headroom is bounded by the genie: genie W0 64 / S2 W0 64 = %s, '
     'worth at most about 0.05–0.1 dB.' % (
         off_lost('gbt', 'dump_fpw1024_snr3', 'F64_bw64'), off_lost('mlp', 'dump_fpw1024_snr3', 'F64_bw64'),
         off_lost('bethe_msg+2pm_ch', 'dump_fpw1024_snr3', 'F64_bw64'), xl(_ga_s2))),
    ('Negatives', 'the plain SCL path metric pm_tot ranks at chance or worse (AUC %.2f at W0 64, 3.0 dB); channel_llr AUC %.2f; '
     'hard-decision dedup of candidates is a no-op (candidates differ in their clamped bits); S1 at the first prune only '
     'reaches %s at 3.0 / 3.5 dB, about the genie-first-prune level (%s).' % (
         _auc('pm_tot'), _auc('channel_llr'), ferl(PSC['S1F', 64, 64], (3.0, 3.5)), ferl(G1_64, (3.0, 3.5)))),
]
_qbo = lambda sc, d='dump_fpw1024_snr3': QBO[d]['scores'][sc]['F64_bw64']
_qb_auc = [_qbo('qbeam', d)['auc'] for d, _ in OFF_AUC]
_un_auc = [_qbo('unsat_checks', d)['auc'] for d, _ in OFF_AUC]
_s1_auc = [_qbo('S1', d)['auc'] for d, _ in OFF_AUC]
PS_POINTS.append((
    'Quantum beam-search score: no better than unsat_checks', 'the path score of the quantum-LDPC beam-search decoder '
    '(Ye, Wecker, Delfosse, arXiv:2512.07057, Alg. 3) used as our prune score: offline it loses %.0f of %d events at W0 64, '
    '3.0 dB (unsat_checks %.0f, S1 %.0f), AUC %s at 3.0 / 3.5 / 4.0 dB (unsat_checks %s, S1 %s). In the decoder its FER is '
    '%.2f–%.2f× that of unsat_checks at W0 64 / 128 / 1024 and %.2f–%.2f× S1 at W0 64 / 128. It measures BP confidence '
    '(how polarized the unclamped posteriors are), not the probability of the branch; averaging over the chunk\'s '
    'iterations is slightly worse than the last iteration alone (%.0f vs %.0f losses).' % (
        _qbo('qbeam')['lost'], _qbo('unsat_checks')['events'], _qbo('unsat_checks')['lost'], _qbo('S1')['lost'],
        xl(_qb_auc, '%.3f'), xl(_un_auc, '%.3f'), xl(_s1_auc, '%.3f'), min(QB_VS_OLD), max(QB_VS_OLD),
        min(QB_VS_S1), max(QB_VS_S1), _qbo('qbeam')['lost'], _qbo('mean_abs')['lost'])))
assert max(QB_VS_OLD) < 1.1 and min(QB_VS_OLD) > 0.9 and min(QB_VS_S1) > 1.4
assert max(_ga_s2) < 1 and min(_s1_same) > 1.5


def ps_html():
    h = ['<div class="resultbox"><h3>Results <span class="pill good">verdict</span></h3><ul class="plain">%s</ul></div>' % ''.join(
        '<li><strong>%s</strong>: %s</li>' % (E(a), E(b)) for a, b in PS_POINTS)]
    h.append('<h3>Score definitions</h3><dl class="defs">'
             '<dt>S1</dt><dd><code>bethe_msg + 2·pm_ch</code>, applied at every prune (<code>prune_score=linear</code>, '
             '<code>prune_score_stages=all</code>). bethe_msg = Bethe −log Z computed from the candidate\'s BP messages after '
             'its chunk, with priors = channel LLRs and ±30 on the clamped VNs; pm_ch = Σ over the lineage clamps u_j of '
             'ln(1 + exp(−(1−2u_j)·L_ch,j)), the SCL-style path metric with the channel LLR of the clamped VN (ln 2 for a '
             'punctured VN). The ±30 clamp absorbs the clamped bits\' channel likelihood into the Bethe factors, so −log P(y, '
             'x_J = u_J) ≈ bethe_msg + pm_ch; the free 2-feature conditional-logit fit gives the ratio %.2f, and 2 is used. '
             'One fitted scalar, no other training.</dd>'
             '<dt>S2</dt><dd>3-feature linear fit (conditional logit over each prune\'s candidates): 0.641·pm_ch + '
             '0.292·bethe_msg + 0.097·unsat_min, at every prune.</dd>'
             '<dt>S3</dt><dd>conditional logit on 24 features (W 16 runs only).</dd>'
             '<dt>GBT, MLP</dt><dd>gradient-boosted trees and a 32-16 MLP on the features plus within-prune relative features: '
             'offline-only references for what the features can still do; not implemented in the decoder.</dd>'
             '<dt>Genie</dt><dd><code>prune_genie</code>: keep every candidate consistent with the sent codeword first '
             '(G1 at the first prune only, GA at every prune); a bound, not a decoder.</dd>'
             '<dt>Old score</dt><dd><code>unsat_checks</code> (#unsatisfied checks, ties by channel discrepancy), as in '
             'every earlier beam run.</dd>'
             '<dt>qbeam</dt><dd>path score of the quantum-LDPC beam-search decoder of Y. Ye, D. Wecker, N. Delfosse '
             '(arXiv:2512.07057, Alg. 3): Σ over unclamped VNs of |Σ_t posterior LLR after iteration t of the chunk| / '
             'iterations run, higher = keep, at every prune (<code>prune_score=qbeam</code>, lib '
             'feature/prune-score-qbeam @b673d77, bit-identical to 2b0c7a3/8c49aa0 otherwise). Only the score is '
             'transplanted (our split rule and output selection stay). mean |LLR| = the same at the last iteration only '
             '(offline).</dd></dl>' % PS_RATIO2)
    h.append('<p class="note"><strong>Scoring cost is not in the effort.</strong> The S1 / S2 features (Bethe terms over all '
             'edges) cost about one BP-iteration equivalent per candidate per prune; the effort numbers on this page count BP '
             'iterations only (wall time about +20%% at 3.0 dB in a W 16 W0 64 quick check, not a controlled timing). The '
             'weight 2 and the S2 / S3 weights were fitted on dumps of this code at 3.0–4.0 dB; the FER runs use fresh frames. '
             'On CCSDS the same weights were tested without refitting: see <a href="#ccsds-s1">the CCSDS section</a>.</p>')
    h.append('<h3>Offline: correct path lost at the first prune (3.0 dB)</h3>'
             '<p class="smallprint">Exact offline replay: with W0 1024 nothing is pruned before the first prune, so one '
             'unpruned run (600k frames at 3.0 dB) holds the first-prune candidate set of every W0 ≤ 1024. Event = the frame '
             'reaches the first prune with the correct path still active and the sent codeword not yet found; cell = events '
             'in which the correct path is not among the W kept candidates (learned scores 2-fold cross-fitted by frame). '
             '<em>first | later</em>: a real W 64 W0 64 run at 3.0 dB (300k frames) dumping every prune. AUC = within-prune '
             'AUC at W0 64 → W 64. Lower loss and higher AUC are better. Source: '
             '<code>RESULTS/prune_scores/offline_pooled.json</code> (tables.md); the last two rows from '
             '<code>RESULTS/prune_qbeam/offline_new.json</code> (same frames at 3.0 / 3.5 dB, whose unsat_checks and S1 '
             'counts reproduce the rows above exactly; * = 4.0 dB on a new 12M-frame dump instead of 6M).</p>')
    h.append('<div class="tablewrap">%s</div>' % offline_table())
    h.append('<h3>FER vs first-prune width, by score</h3><p class="smallprint">W 64. Buttons: Eb/N0. The old score needs W0 '
             '1024 to reach what S1 gets at W0 128 and S2 at W0 64; the genie bound at W0 64 sits at or below the old W0 '
             '1024; the quantum beam-search score (qbeam) lies on the old-score curve. Horizontal lines: OSD-4 (solid) and '
             'aSCED-48 (dash-dot) at the same Eb/N0.</p>')
    h.append(xy_div('ps_fpw'))
    h.append('<h3>Waterfall with the genie bound</h3><p class="smallprint">Dotted circles: genie at every prune (W0 64), a '
             'bound. References: aSCED-48 (no BP first stage), aSCED-48 behind a plain-BP first stage (BP-fail and 8-it gate, '
             'effort panel only), the best EC and OSD-4 (≈ ML). Effort excludes the scoring cost.</p>')
    h.append(fig_div('ps_waterfall'))
    h.append('<details open><summary>Table: FER, ratio to the old score at W0 1024, effort, peak</summary><div class="tablewrap">%s'
             '</div><p class="smallprint">Cell: FER, FER / old W0 1024 ± 1σ (green or red = more than 1σ below or above 1), '
             'effort in BP iterations per frame (scoring cost not included), frame errors. Peak = maximum number of paths '
             'running one chunk (= 2·W0, reached only on frames that reach the first prune). Rows from '
             '<code>RESULTS/prune_scores/prune_scores.json</code> (cross-checked against every <code>result.json</code>), old '
             'score from <code>RESULTS/beam_fpw</code>, qbeam from <code>RESULTS/prune_qbeam</code> (job 595285).</p></details>' % ps_table())
    return ''.join(h)


# ---------------------------------------------------------------- v6 section HTML: EC initial-BP gate
def ecgate_html():
    nd, gi = 'nd5.5', 'gi8_or_nd6'
    cls45 = {v: eg_cls(v, 4.5)[0] for v, _ in EG_VAR}
    cls40 = {v: eg_cls(v, 4.0)[0] for v, _ in EG_VAR}
    verdict = (
        'A discrepancy test on the converged initial-BP codeword (combined gate) removes %.0f–%.0f%% of the errors it targets '
        '(accepted wrong initial codewords), but the FER effect is small because the best EC is already close to ML. <strong>nd &gt; 5.5 alone is FER-neutral</strong> (%s× the reference '
        'at 3.5 / 4.0 / 4.5 dB, all within 1σ) at %s× the effort, i.e. %.0f%% fewer BP iterations at 4.5 dB. <strong>The '
        'combined gate (iterations &gt; 8 OR nd &gt; 6)</strong> cuts the accepted wrong initial codewords %d → %d at 4.0 dB '
        'and %d → %d at 4.5 dB, giving %.2f× the FER at 4.0 dB (%.2f at 3.5 dB) at %s× the effort; at 4.5 dB the FER stays '
        '%.2f× because that run happened to have more ML errors (%d vs %d in the reference, channel noise the gate cannot '
        'affect), so the 4.5 dB effect is masked at 300 FE. Best EC stays %s× OSD-4.') % (
        100 * min(1 - eg_cls(gi, s)[0][1] / eg_cls('ref', s)[0][1] for s in EG_SNRS),
        100 * max(1 - eg_cls(gi, s)[0][1] / eg_cls('ref', s)[0][1] for s in EG_SNRS),
        ' / '.join('%.2f' % eg_ratio(nd, 'ref', s)['r'] for s in EG_SNRS), ' / '.join('%.2f' % eg_ratio(nd, 'ref', s)['er'] for s in EG_SNRS),
        100 * (1 - eg_ratio(nd, 'ref', 4.5)['er']), cls40['ref'][1], cls40[gi][1], cls45['ref'][1], cls45[gi][1],
        eg_ratio(gi, 'ref', 4.0)['r'], eg_ratio(gi, 'ref', 3.5)['r'], ' / '.join('%.2f' % eg_ratio(gi, 'ref', s)['er'] for s in EG_SNRS),
        eg_ratio(gi, 'ref', 4.5)['r'], cls45[gi][2], cls45['ref'][2],
        ' / '.join('%.2f' % eg_ratio('ref', 'osd', s)['r'] for s in EG_SNRS))
    assert all(abs(eg_ratio(nd, 'ref', s)['r'] - 1) < eg_ratio(nd, 'ref', s)['s'] for s in EG_SNRS)
    out = ['<div class="resultbox"><h3>Results <span class="pill good">verdict</span></h3><p>%s</p></div>' % verdict]
    t = ['<table class="lb"><thead><tr><th>Gate (explore the initial BP codeword iff …)</th>']
    t.extend('<th>%.1f dB</th>' % s for s in EG_SNRS)
    t.append('</tr></thead><tbody>')
    for v, lab in EG_VAR:
        t.append('<tr%s><td><span class="lbname">%s</span><div class="lbsub">%s</div></td>' % (
            ' class="ref"' if v == 'ref' else '', E(lab), E(', '.join(EG[v, s]['src'].split('/')[-1][:4] for s in EG_SNRS) + (
                ' (RESULTS/ec_split)' if v == 'ref' else ' (RESULTS/ec_gate)'))))
        for s in EG_SNRS:
            r = EG[v, s]['r']
            o = eg_ratio(v, 'osd', s)
            if v == 'ref':
                rt = '<div class="rt">×1 (reference)</div>'
                ef = 'eff %s' % eff_txt(r['average_beam_search_effort'])
            else:
                x = eg_ratio(v, 'ref', s)
                rt = '<div class="rt">%s±%.2f ref (pred. ×%.2f)</div>' % (fx(x['r']), x['s'], EG_PRED[v, s])
                ef = 'eff %s (×%.2f)' % (eff_txt(r['average_beam_search_effort']), x['er'])
            t.append('<td><div class="fer">%s</div>%s<div class="eff">%s · ×%.2f±%.2f OSD-4 · %d FE</div></td>' % (
                fer_txt(r['fer']), rt, ef, o['r'], o['s'], r['errors']))
        t.append('</tr>')
    t.append('</tbody></table>')
    out.append('<div class="tablewrap">%s</div>' % ''.join(t))
    c = ['<table><thead><tr><th>Eb/N0</th>']
    c.extend('<th>%s</th>' % E(lab.split(' (')[0]) for _, lab in EG_VAR)
    c.append('</tr></thead><tbody>')
    for s in EG_SNRS:
        c.append('<tr><td>%.1f dB</td>' % s)
        for v, _ in EG_VAR:
            m, other = eg_cls(v, s)
            c.append('<td>%s%s</td>' % (' / '.join('%d' % x for x in m), (' (+%d)' % other) if other else ''))
        c.append('</tr>')
    c.append('</tbody></table>')
    out.append('<h3>Oracle error classes</h3><p class="smallprint">Frame errors split into wrong decimation clamp on the '
               'correct leaf / initial BP converged to a wrong codeword and was accepted / ML error (output more likely than '
               'the sent codeword), (+ other).</p><div class="tablewrap">%s</div>' % ''.join(c))
    out.append('<p class="smallprint">Cell: FER, FER / reference ± 1σ with the offline prediction from '
               '<code>RESULTS/reliability_diag</code> (Check B), effort in BP iterations per frame (× reference), FER / '
               'OSD-4 ± 1σ, frame errors. Same EC decoder as the best EC (plain H, R8, settle 10, geometric 2 × 1.5, '
               'normal-only α 0.5 extrinsic, max_unsat split); only the gate changes. norm_discrepancy = D·n / Σ|L_ch,i| '
               '(n = 154). Lib channel-code-lib2 feature/ec-initial-gate-or @04f3137 (local), job 594152; reference '
               'RESULTS/ec_split 0007–0009 (job 593666). Resolving 0.75 vs ~0.9× at 4.5 dB needs about 1000 frame '
               'errors.</p>')
    return ''.join(out)


# ---------------------------------------------------------------- v9: beam + aSCED-48 complementarity (RESULTS/beam_asced_cross)
# Jobs 595450 (FER, 8 tasks) and 595458 (validation); lib feature/prune-score-qbeam @b673d77, .venv-qb. Beam = headline
# S1 W 64 W0 128 esD5K5; aSCED-48 = the reference ensemble behind a BP-5 gate (the beam's root chunk); identical frames.
BX_J = _rj(os.path.join(RES, 'beam_asced_cross', 'summary.json'))
BXS = {round(x['snr'], 1): x for x in BX_J}
assert sorted(BXS) == list(S4) and all(x['final'] for x in BX_J)
BX_TRIG = '200'
BX_CUR = {}
for key_, lab_, desc_, sty_ in (
        ('beam', 'beam (S1, W 64, W0 128), this run', 'Headline beam (plain H, W 64, W0 128, S1 at every prune, acu · max_unsat, '
         'esD5K5), independent repeat of the prune-score rows on the frames of the complementarity test.', st_('--s2', 'star', width=2.6)),
        ('asced_gated_bp5', 'aSCED-48 behind a BP-5 gate', 'aSCED-48 (fixed_sequential, mpg 16, tc 6) on every frame the beam splits '
         'or whose BP-5 word is wrong; BP-5 word otherwise. Effort = BP-5 + clipped ensemble effort (decode_batch), not the '
         'physical ungated 849–875.', st_('--s1', 'triangle')),
        ('union', 'union: run both, keep the more likely codeword', 'Both decoders on every split frame; output = the valid codeword '
         'with the smaller channel discrepancy (ML-select). Effort = beam + aSCED-48.', st_('--s3', 'diamond', width=2.2)),
        ('trig', 'effort-triggered union (aSCED-48 if beam > 200 it)', 'aSCED-48 runs only on split frames where the beam spent more '
         'than 200 BP iterations; ML-select. Threshold chosen post hoc on these frames: needs confirmation on independent frames.',
         st_('--s6', 'square', dash='5 3'))):
    pts = []
    for s_ in S4:
        x = BXS[s_]
        cb = x['combos'][BX_TRIG and 'union_if_beam_effort_gt'][BX_TRIG] if key_ == 'trig' else x['combos'][key_]
        eff_ = cb['effort'] if key_ == 'trig' else x['effort'][key_]
        assert cb['errors'] >= 300, (key_, s_)
        pts.append(dict(x=s_, fer=cb['fer'], fe=cb['errors'], n=x['frames'], eff=eff_,
                        lat=x['effort']['beam_latency'] if key_ == 'beam' else None,
                        src='RESULTS/beam_asced_cross (summary.json, %d shard(s))' % x['shards'],
                        info='%d frames · %.0f core-h · ML-certain FE %d of %d%s' % (
                            x['frames'], x['wall_core_hours'], cb['ml_certain'], cb['errors'],
                            (' · aSCED-48 runs on %.2g of frames' % cb['frac_asced_run']) if key_ == 'trig' else '')))
    BX_CUR[key_] = fig_curve('bax:%s' % key_, lab_, desc_ + ' RESULTS/beam_asced_cross, job 595450, lib feature/prune-score-qbeam @b673d77.',
                             'H', 'beam_asced_cross', pts, beam=False)
    BX_CUR[key_ + ':style'] = sty_
for s_ in S4:   # the beam of this run reproduces the prune-score headline within 1.4 sigma
    assert abs(R(BX_CUR['beam'], S1H, s_)['r'] - 1) < 1.5 * R(BX_CUR['beam'], S1H, s_)['s'], s_
    assert _close(BXS[s_]['osd4_ref']['fer'], OSD[s_]['fer'], 1e-5), s_
    assert BXS[s_]['combos']['fb_beam_first']['errors'] == BXS[s_]['combos']['beam']['errors']
figspec('bax', [dict(label='', curves=[fc(BX_CUR[k_], dict(BX_CUR[k_ + ':style'], label=curves[BX_CUR[k_]]['label']))
                                       for k_ in ('asced_gated_bp5', 'beam', 'trig', 'union')],
                     refs=[OSDC, GB, G8], effOnly=[GB, G8], xr=[3.0, 4.5])])


def bx_ov(s_, k_):
    return BXS[s_]['overlap'][k_]


BX_FIX_B = [bx_ov(s_, 'beam_only_wrong')['n'] / bx_ov(s_, 'beam_wrong')['n'] for s_ in S4]
BX_FIX_A = [bx_ov(s_, 'asced_only_wrong')['n'] / bx_ov(s_, 'asced_wrong')['n'] for s_ in S4]
BX_UB = [R(BX_CUR['union'], BX_CUR['beam'], s_) for s_ in S4]
BX_TB = [R(BX_CUR['trig'], BX_CUR['beam'], s_) for s_ in S4]
BX_UO = [R(BX_CUR['union'], OSDC, s_) for s_ in S4]
for s_, w in zip(S4, ('0.80', '0.61', '0.51', '0.39')):
    hcheck('union / beam %.1f dB' % s_, '%.2f' % R(BX_CUR['union'], BX_CUR['beam'], s_)['r'], w)
for s_, w in zip(S4, ('0.81', '0.63', '0.57', '0.57')):
    hcheck('triggered union / beam %.1f dB' % s_, '%.2f' % R(BX_CUR['trig'], BX_CUR['beam'], s_)['r'], w)


def bax_html():
    verdict = (
        '<strong>Beam and aSCED-48 fail on different frames, increasingly so with SNR.</strong> On identical noise aSCED-48 '
        'decodes %s of the beam\'s frame errors at 3.0 / 3.5 / 4.0 / 4.5 dB (mostly frames where the correct path was pruned '
        'or alive but not found), and the beam decodes %s of aSCED-48\'s (mostly frames where aSCED-48 returns no codeword). '
        'Frames both get wrong are mostly ML errors (%s ML-certain). <strong>Union</strong> (run both, keep the more likely '
        'codeword): %s× the beam FER, %s× OSD-4, at %s× the beam\'s BP iterations. <strong>Effort-triggered union</strong> '
        '(aSCED-48 only when the beam used more than 200 BP iterations): %s× the beam at %s× its effort; the threshold was '
        'picked on these frames and needs confirmation on independent frames. A fallback beam → aSCED-48 on "no codeword" '
        'is identical to the beam: the beam always returns a codeword.') % (
        ' / '.join('%.0f%%' % (100 * x) for x in BX_FIX_B), ' / '.join('%.0f%%' % (100 * x) for x in BX_FIX_A),
        ' / '.join('%.0f%%' % (100 * bx_ov(s_, 'both_wrong')['ml_certain'] / bx_ov(s_, 'both_wrong')['n']) for s_ in S4),
        ' / '.join('%.2f' % x['r'] for x in BX_UB), ' / '.join('%.2f' % x['r'] for x in BX_UO),
        ' / '.join('%.1f' % x['er'] for x in BX_UB), ' / '.join('%.2f' % x['r'] for x in BX_TB),
        ' / '.join('%.2f' % x['er'] for x in BX_TB))
    out = ['<div class="resultbox"><h3>Results <span class="pill good">complementary</span></h3><p>%s</p></div>' % verdict,
           fig_div('bax')]
    o = ['<table><thead><tr><th>Eb/N0</th><th>frames</th><th>beam FE</th><th>aSCED-48 FE</th><th>both wrong</th>'
         '<th>beam-only</th><th>aSCED-only</th><th>aSCED-48 fixes</th><th>beam fixes</th><th>both: ML-certain</th>'
         '<th>beam-only by beam oracle (SNF / PRUNED / ML)</th></tr></thead><tbody>']
    for i, s_ in enumerate(S4):
        bo = bx_ov(s_, 'beam_only_wrong')['beam_oracle']
        o.append('<tr><td>%.1f dB</td><td>%.3g</td><td>%d</td><td>%d</td><td>%d ± %.0f</td><td>%d ± %.0f</td><td>%d ± %.0f</td>'
                 '<td>%.0f%%</td><td>%.0f%%</td><td>%d (%.0f%%)</td><td>%d / %d / %d</td></tr>' % (
                     s_, BXS[s_]['frames'], bx_ov(s_, 'beam_wrong')['n'], bx_ov(s_, 'asced_wrong')['n'],
                     bx_ov(s_, 'both_wrong')['n'], math.sqrt(bx_ov(s_, 'both_wrong')['n']),
                     bx_ov(s_, 'beam_only_wrong')['n'], math.sqrt(bx_ov(s_, 'beam_only_wrong')['n']),
                     bx_ov(s_, 'asced_only_wrong')['n'], math.sqrt(bx_ov(s_, 'asced_only_wrong')['n']),
                     100 * BX_FIX_B[i], 100 * BX_FIX_A[i], bx_ov(s_, 'both_wrong')['ml_certain'],
                     100 * bx_ov(s_, 'both_wrong')['ml_certain'] / bx_ov(s_, 'both_wrong')['n'],
                     bo.get('SURVIVED_NOT_FOUND', 0), bo.get('PRUNED', 0), bo.get('ML_ERROR', 0)))
    o.append('</tbody></table>')
    out.append('<h3>Overlap on identical frames</h3><p class="smallprint">Counts ± √n. "aSCED-48 fixes" = beam-only / beam '
               'errors; "beam fixes" = aSCED-only / aSCED-48 errors. ML-certain = the beam, aSCED-48 or OSD-4 (run on every '
               'frame where either decoder errs) finds a valid word more likely than the one sent.</p>'
               '<div class="tablewrap">%s</div>' % ''.join(o))
    c = ['<table class="lb"><thead><tr><th>Decoder</th>']
    c.extend('<th>%.1f dB</th>' % s_ for s_ in S4)
    c.append('</tr></thead><tbody>')
    for key_, cls_ in (('beam', ''), ('asced_gated_bp5', ''), ('union', 'hl'), ('trig', 'hl')):
        cid = BX_CUR[key_]
        c.append('<tr%s><td><span class="lbname">%s</span></td>' % ((' class="%s"' % cls_) if cls_ else '', E(curves[cid]['label'])))
        for s_ in S4:
            q = pt(cid, s_)
            rt = '' if key_ == 'beam' else '<div class="rt">%s±%.2f beam · eff×%.2f</div>' % (
                fx(R(cid, BX_CUR['beam'], s_)['r']), R(cid, BX_CUR['beam'], s_)['s'], R(cid, BX_CUR['beam'], s_)['er'])
            c.append('<td><div class="fer">%s</div>%s<div class="eff">eff %s · ×%.2f OSD-4 · %d FE</div></td>' % (
                fer_txt(q['fer']), rt, eff_txt(q['eff']), R(cid, OSDC, s_)['r'], q['fe']))
        c.append('</tr>')
    c.append('<tr class="ref"><td><span class="lbname">fallback aSCED-48 → beam (beam only if aSCED-48 finds no codeword)</span></td>')
    for s_ in S4:
        cb = BXS[s_]['combos']['fb_asced_first']
        c.append('<td><div class="fer">%s</div><div class="eff">eff %s · %d FE</div></td>' % (
            fer_txt(cb['fer']), eff_txt(BXS[s_]['effort']['fb_asced_first']), cb['errors']))
    c.append('</tr><tr class="ref"><td><span class="lbname">OSD-4 (≈ ML)</span></td>')
    for s_ in S4:
        c.append('<td><div class="fer">%s</div><div class="eff">%d FE</div></td>' % (fer_txt(OSD[s_]['fer']), OSD[s_]['errors']))
    c.append('</tr></tbody></table>')
    out.append('<h3>Combinations</h3><div class="tablewrap">%s</div>' % ''.join(c))
    tx = ['<table><thead><tr><th>Eb/N0</th>']
    keys_ = sorted(BXS[3.0]['combos']['union_if_beam_effort_gt'], key=int)
    tx.extend('<th>X = %s</th>' % k_ for k_ in keys_)
    tx.append('</tr></thead><tbody>')
    for s_ in S4:
        tx.append('<tr><td>%.1f dB</td>' % s_)
        for k_ in keys_:
            cb = BXS[s_]['combos']['union_if_beam_effort_gt'][k_]
            tx.append('<td>%s (%d)<br>eff %s · %.2g run</td>' % (fer_txt(cb['fer']), cb['errors'], eff_txt(cb['effort']), cb['frac_asced_run']))
        tx.append('</tr>')
    tx.append('</tbody></table>')
    out.append('<details><summary>Table: effort-triggered union for every threshold X (FER (FE), effort, fraction of frames '
               'running aSCED-48)</summary><div class="tablewrap">%s</div></details>' % ''.join(tx))
    out.append('<p class="smallprint">Beam = the headline (plain H, W 64, W0 128, S1 at every prune, esD5K5); this run\'s beam '
               'FER is within 1.4σ of the prune-score rows. aSCED-48 = the reference ensemble (fixed_sequential, mpg 16, tc 6), '
               'same H, puncturing and LLRs. <strong>Gate:</strong> aSCED-48 runs behind a BP-5 gate (the beam\'s 5-iteration root '
               'chunk), weaker than the 32-iteration gates of the gated aSCED-48 references (drawn in the effort panel); frames '
               'where BP-5 converged to a wrong word stay wrong in the union (0 / 2 / 5 / 18). A 1e-3 sanity sample of BP-5-correct '
               'frames had 0 aSCED-48 errors. Effort = BP iterations per frame, S1 scoring cost not added. Stop: every '
               'combination ≥ its error target (≥ 320 union errors per SNR), no frame cap; %s core-h. Validation: aSCED-48 '
               'reproduces the earlier cross-test dumps bit for bit (job 595458). RESULTS/beam_asced_cross (summary.json, '
               'tables.md, README.md).</p>' % ' / '.join('%.0f' % BXS[s_]['wall_core_hours'] for s_ in S4))
    return ''.join(out)


# ---------------------------------------------------------------- v9: EC with S1-ranked exploration pruning (RESULTS/ec_prune_score)
# Jobs 595434 (bit identity), 595437 (FER); lib feature/ec-prune-score @d19b0b0 (local), .venv-ecps. Reference EC:
# RESULTS/ec_prune_score 0001 (3.0 dB) + RESULTS/ec_split 0007-0009 (3.5-4.5 dB).
ECPS_VAR = (('ref', 'reference EC: R8, unpruned (256 leaves)'), ('R10_W128_S1', 'R10, exploration kept to 128 by S1 (256 leaves)'),
            ('R8_W32_S1', 'R8, exploration kept to 32 by S1 (64 leaves)'), ('R8_W32_acu', 'R8, exploration kept to 32 by unsat_checks (64 leaves)'))
ECPS = {}
for f_ in sorted(glob.glob(os.path.join(RES, 'ec_prune_score', '0*', 'result.json'))) + \
        sorted(glob.glob(os.path.join(RES, 'ec_split', '000[789]_*', 'result.json'))):
    r = _rj(f_)
    sdir = os.path.relpath(os.path.dirname(f_), WT)
    v_ = 'ref' if ('ec_split' in sdir or '_ec_ref_' in sdir) else os.path.basename(sdir).split('_H_ec_')[1].split('_sg')[0]
    assert r['architecture'] == 'explore_complete' and r['errors'] >= 300 and r['split_policy'] == 'max_unsat', sdir
    assert int(r.get('ec_explore_width') or 0) == {'ref': 0, 'R10_W128_S1': 128, 'R8_W32_S1': 32, 'R8_W32_acu': 32}[v_], sdir
    ECPS[v_, round(r['snr'], 1)] = dict(r=r, src=sdir)
assert sorted(ECPS) == sorted((v_, s_) for v_, _ in ECPS_VAR for s_ in S4), sorted(ECPS)
ECPS_CUR = {}
for v_, lab_ in ECPS_VAR:
    ECPS_CUR[v_] = fig_curve(
        'ecps:%s' % v_, 'EC ' + lab_, 'Best EC (plain H, 32-it initial BP + gate it > 8, max_unsat split, settle 10, geometric '
        'decimation, normal-only α 0.5 extrinsic); %s. RESULTS/ec_prune_score (job 595437, lib feature/ec-prune-score @d19b0b0, '
        'local)%s.' % (lab_, '; 3.5–4.5 dB = RESULTS/ec_split 0007–0009' if v_ == 'ref' else ''), 'H', 'ec_prune_score',
        [dict(x=s_, fer=ECPS[v_, s_]['r']['fer'], fe=ECPS[v_, s_]['r']['errors'], n=ECPS[v_, s_]['r']['trials'],
              eff=ECPS[v_, s_]['r']['average_beam_search_effort'], lat=ECPS[v_, s_]['r']['average_beam_search_latency'],
              src=ECPS[v_, s_]['src'], info='latency = actual-iteration counting (not comparable with the beam\'s)') for s_ in S4],
        beam=False)
for s_, w in zip(S4, ('0.85', '0.77', '0.82', '1.03')):
    hcheck('EC R10 W128 S1 / ref %.1f dB' % s_, '%.2f' % R(ECPS_CUR['R10_W128_S1'], ECPS_CUR['ref'], s_)['r'], w)
for s_, w in zip(S4, ('0.56', '0.40', '0.44', '0.41')):
    hcheck('EC W32 S1 / acu %.1f dB' % s_, '%.2f' % R(ECPS_CUR['R8_W32_S1'], ECPS_CUR['R8_W32_acu'], s_)['r'], w)
figspec('ecps', [dict(label='', curves=[
    fc(ECPS_CUR['ref'], st_('--s1', 'triangle', label='reference EC (R8, unpruned)')),
    fc(ECPS_CUR['R10_W128_S1'], st_('--s3', 'diamond', width=2.2, label='EC R10, keep 128 by S1')),
    fc(ECPS_CUR['R8_W32_S1'], st_('--s6', 'square', dash='5 3', label='EC R8, keep 32 by S1')),
    fc(ECPS_CUR['R8_W32_acu'], st_('--s4', 'circle', dash='2 3', label='EC R8, keep 32 by unsat_checks')),
    fc(S1H, st_('--s2', 'star', width=2.6, label='best beam: S1, W 64, W0 128'))],
    refs=[OSDC], xr=[3.0, 4.5])])


def ecps_html():
    r10, w32, acu, ref = (ECPS_CUR[k_] for k_ in ('R10_W128_S1', 'R8_W32_S1', 'R8_W32_acu', 'ref'))
    verdict = (
        'The reference EC never prunes: every exploration path splits and all 256 leaves are completed, so a prune score '
        'had no role in EC. <strong>Deeper exploration at the same leaf budget</strong> (R10, S1 keeps 128 paths): %s× the '
        'reference EC FER at 3.0 / 3.5 / 4.0 / 4.5 dB for %s× the effort, i.e. EC moves to %s× OSD-4; no gain at 4.5 dB, where '
        'the residual is accepted wrong initial-BP codewords and ML errors. <strong>Smaller exploration</strong> (keep 32): '
        '%s× the effort but %s× the FER. S1 is the better ranking inside EC too: keep 32 by S1 / by unsat_checks = %s. '
        '<strong>Beam vs EC:</strong> the best EC is only %s× better than the S1 beam but costs %s× its BP iterations; EC '
        'keep 32 has %s× the beam FER at %s× its effort, i.e. it is dominated. The beam is the efficient decoder, EC the '
        '"spend more to approach ML" variant.') % (
        ' / '.join('%.2f' % R(r10, ref, s_)['r'] for s_ in S4), '%.2f' % max(R(r10, ref, s_)['er'] for s_ in S4),
        ' / '.join('%.2f' % R(r10, OSDC, s_)['r'] for s_ in S4),
        ' / '.join('%.2f' % R(w32, ref, s_)['er'] for s_ in S4), ' / '.join('%.2f' % R(w32, ref, s_)['r'] for s_ in S4),
        ' / '.join('%.2f' % R(w32, acu, s_)['r'] for s_ in S4),
        ' / '.join('%.2f' % R(S1H, r10, s_)['r'] for s_ in S4), ' / '.join('%.1f' % (1 / R(S1H, r10, s_)['er']) for s_ in S4),
        ' / '.join('%.2f' % (1 / R(S1H, w32, s_)['r']) for s_ in S4), ' / '.join('%.1f' % (1 / R(S1H, w32, s_)['er']) for s_ in S4))
    out = ['<div class="resultbox"><h3>Results <span class="pill good">S1 helps EC; the beam stays the efficient decoder</span></h3>'
           '<p>%s</p></div>' % verdict, fig_div('ecps')]
    t_ = ['<table class="lb"><thead><tr><th>EC variant</th>']
    t_.extend('<th>%.1f dB</th>' % s_ for s_ in S4)
    t_.append('</tr></thead><tbody>')
    for v_, lab_ in ECPS_VAR:
        cid = ECPS_CUR[v_]
        oc = [ECPS[v_, s_]['r']['oracle'].get('outcome_counts', {}) for s_ in S4]
        t_.append('<tr%s><td><span class="lbname">%s</span><div class="lbsub">%s</div></td>' % (
            ' class="ref"' if v_ == 'ref' else (' class="hl"' if v_ == 'R10_W128_S1' else ''), E(lab_),
            E(', '.join(ECPS[v_, s_]['src'].split('/')[-1][:4] for s_ in S4) + (
                ' (0001 ec_prune_score, 0007–0009 ec_split)' if v_ == 'ref' else ' (RESULTS/ec_prune_score)'))))
        for s_ in S4:
            q = pt(cid, s_)
            rt = '<div class="rt">×1 (reference)</div>' if v_ == 'ref' else '<div class="rt">%s±%.2f ref · eff×%.2f</div>' % (
                fx(R(cid, ref, s_)['r']), R(cid, ref, s_)['s'], R(cid, ref, s_)['er'])
            t_.append('<td><div class="fer">%s</div>%s<div class="eff">eff %s · ×%.2f±%.2f OSD-4 · beam ×%.2f · %d FE</div></td>' % (
                fer_txt(q['fer']), rt, eff_txt(q['eff']), R(cid, OSDC, s_)['r'], R(cid, OSDC, s_)['s'],
                R(S1H, cid, s_)['r'], q['fe']))
        t_.append('</tr>')
    t_.append('<tr class="hl"><td><span class="lbname">best beam: S1, W 64, W0 128 (prune-score rows)</span></td>')
    for s_ in S4:
        q = pt(S1H, s_)
        t_.append('<td><div class="fer">%s</div><div class="eff">eff %s · ×%.2f OSD-4 · %d FE</div></td>' % (
            fer_txt(q['fer']), eff_txt(q['eff']), R(S1H, OSDC, s_)['r'], q['fe']))
    t_.append('</tr></tbody></table>')
    out.append('<div class="tablewrap">%s</div>' % ''.join(t_))
    out.append('<p class="smallprint">Cell: FER, FER / reference EC ± 1σ and effort ratio, effort (BP iterations per frame, '
               'S1 scoring not counted), FER / OSD-4 ± 1σ, "beam ×" = S1 beam FER / this EC FER, frame errors. New lib option '
               '<code>ec_explore_width</code> W_e: each exploration round with more than W_e paths keeps the W_e best (by '
               'prune_score S1, or by score_policy) after its BP chunk and before its split; at most 2·W_e leaves are completed. '
               'Lib channel-code-lib2 feature/ec-prune-score @d19b0b0 (local, not pushed), bit-identical to b673d77 at defaults '
               '(job 595434: codewords, convergence, oracle outcome, per-frame effort and latency on 24k EC + 8k beam frames). '
               'FER job 595437, 301–457 FE per point. Wrong-decimation errors drop 251 → 81, 160 → 53, 91 → 19, 37 → 7 with '
               'R10 keep 128 (RESULTS/ec_prune_score/README.md).</p>')
    return ''.join(out)


# ---------------------------------------------------------------- v6: data caveats (handoff §8)
_hyb = PS_J['asced48_fer']
_hyb_dev = max(abs(_hyb['%.1f' % s] / pt(ASCED, s)['fer'] - 1) for s in S4)
_rep = [frsig(dict(fer=BS['H_bw16_acu_maxunsat_fpw16', s]['fer'], errors=BS['H_bw16_acu_maxunsat_fpw16', s]['errors']),
             dict(fer=pt(BEST['H'], s)['fer'], errors=pt(BEST['H'], s)['fe'])) for s in S4]
_tc_run = [(k, d) for k, d in TC_RUNNING]
CAVEATS = [
    ('aSCED-48 reference', 'this page uses the pooled own-simulator values %s (all phase3 + fallback + cross_test runs of '
     'the identical config); the FPW / prune-score collectors and READMEs use a hybrid %s, at most %.1f%% apart, which '
     'does not change any ratio or dB number here. The TC README now uses the pooled values too (2026-12-04); the OSD README '
     'quotes slightly different values.' % (' / '.join('%.2e' % pt(ASCED, s)['fer'] for s in S4),
                             ' / '.join('%.2e' % _hyb['%.1f' % s] for s in S4), 100 * _hyb_dev)),
    ('Repeat runs disagree', 'two runs of the same config (acu · max_unsat bw16 plain H: RESULTS/beam_scan 0001–0004 vs '
     'RESULTS/beam_rules 0025–0028) differ by %s at 3.0 / 3.5 / 4.0 / 4.5 dB (about 2.7σ at 3.0 and 4.0 dB); not explained '
     '(seeds or a hidden config difference not checked).' % ' / '.join('%.2f±%.2f' % x for x in _rep)),
    ('Latency', 'counted differently: the beam counts rounds × full chunk (5 iterations) even when every path converged early; '
     'EC counts the actual maximum iterations per stage. No latency distribution (p99, max) is recorded.'),
    ('Stale documents', 'the BEAM_OPTIONS.md header (lib worktrees) names an older branch; the OSD README "beam best" '
     'column is the earlier W0 256 decoder. The OSD-4 values in prune_scores.json cover only 3.5 and 4.5 dB; this page '
     'reads OSD-4 from RESULTS/osd4_5g directly.'),
    ('Prune-score cost', 'the S1 / S2 feature cost (about one BP-iteration equivalent per candidate per prune, ~+20% wall '
     'time in a quick check) is not in the effort metric; no controlled timing exists.'),
    ('Gated aSCED-48', 'FER not measured to 200 frame errors (each run stops after 5024 gated frames); "gated FER ≈ ungated" '
     'is an assumption, weakest at 4.5 dB.'),
    ('EC gate at 4.5 dB', 'unresolved at 300 frame errors (0.75 predicted vs ~0.86–1.0× measured, masked by ML-error noise).'),
    ('CCSDS references', 'the only aSCED-31 for CCSDS(128,64) is a constructed ensemble measured without a BP first stage '
     '(no gated effort), so "far below aSCED-31" on that code is a weak statement; OSD-4 (near ML) is the meaningful '
     'reference there. CCSDS(256,128) has no ML reference: OSD-3 / OSD-4 have almost no ML-certain frame errors, so their '
     'FER is only an upper bound on the ML FER and no gap-to-ML can be stated. The CCSDS(256,128) aSCED-31 FER of the S1 '
     'subsection (hungry-benz soft_asced_ccsds, with a 4.0 dB point) and the older fig_4_random_cw curve of the scan agree '
     'at 2.5 / 3.0 dB and differ by %.0f%% at 3.5 dB.' % (100 * abs(pt(CS_A31, 3.5)['fer'] / pt(CREF['CCSDS256', 'aSCED'], 3.5)['fer'] - 1))),
    ('S1 on CCSDS', 'the S1 weight was fitted on 5G dumps; on CCSDS(256,128) S1 at W0 128 stays above the old W0 1024. The '
     'follow-up (RESULTS/ccsds_S1_followup, offline at 3.0 / 3.5 dB) attributes this to S1\'s later-prune ranking, not to the '
     'weights (robust refit ratio 2.06; no refit FER run because no refit gained 15%% offline).'),
    ('CCSDS(256,128) genie run', 'the genie row (consistent path kept at every prune, W0 128, 4.0 dB) has 0 frame errors in '
     '1.0e10 frames. On 5G the genie still made ML errors (about 1e-6 FER), and CCSDS(256,128) should have ML errors at 4.0 dB, '
     'so this is treated as a probable genie / accounting artifact and is not used as a bound or drawn. The 2.5–3.5 dB genie '
     'rows were cancelled after 2.6 days (incomplete).'),
    ('Beam + aSCED-48 test', 'aSCED-48 runs behind a BP-5 gate (weaker than the 32-iteration gates of the gated references), '
     'so the union efforts are for that gate; the effort-triggered union threshold (200 BP iterations) was chosen on the same '
     'frames and needs confirmation on independent frames. 4.5 dB used 285 core-h.'),
    ('EC with S1 pruning', 'lib branch feature/ec-prune-score @d19b0b0 is local only; EC latency counts actual iterations and is '
     'not comparable with the beam latency.'),
    ('Quantum beam-search score', 'its README quotes AUC ranges (0.69–0.75 vs 0.67–0.76) that are narrower than the full '
     'range over all offline cells (%.2f–%.2f vs %.2f–%.2f); the 4.0 dB offline numbers come from a 12M-frame dump, the '
     'prune-score ones from 6M frames.' % tuple(
         f_(QBO[d]['scores'][k][c]['auc'] for d in ('dump_fpw1024_snr3', 'dump_fpw1024_snr3.5', 'dump_fpw1024_snr4')
            for c in QBO[d]['scores'][k]) for k in ('qbeam', 'unsat_checks') for f_ in (min, max))),
    ('Reproducibility', 'nothing is committed: RESULTS/ is gitignored, the sweep scripts are untracked and the lib feature '
     'branches (feature/beam-split-rules, beam-tc-earlystop, beam-prune-stats, prune-scores, prune-score-qbeam, '
     'reliability-diag, ec-initial-gate-or, ec-prune-score) are local only.'),
]
for k, d in _tc_run:
    task = int(os.path.basename(d)[:4])
    CAVEATS.append(('Still running', '%s %s at %.1f dB (beam_tc task %04d, job %s_%d) has no result.json yet; it shows as '
                    'running in the stopping-rule section.' % (tc_cfg_lab(k[:3]), TC_RULE_LAB[k[3]], k[4], task,
                                                                '593702' if task <= 48 else '593760', task)))


def caveats_html():
    return '<ul class="plain">%s</ul>' % ''.join('<li><strong>%s</strong>: %s</li>' % (E(a), E(b)) for a, b in CAVEATS)


def fig_div(fid):
    assert fid in FIGS, fid
    return '<div class="fig" data-fig="%s"></div>' % fid


# ---------------------------------------------------------------- leaderboard with the stopping-rule results
curves[EC]['label'] = 'best EC (H_ext, normal-only, min |L|)'
LB_ROWS = [(ASCED, 'ref', ''), (GB, 'ref', 'fair effort reference'), (G8, 'ref', 'fair effort reference'),
           (OSDC, 'ref', '≈ ML'), (ECBEST, 'ref', 'best EC'), (EC, 'ref', ''), (BP, 'ref', ''),
           (S1H, 'hl', 'best beam'), (S2H, 'hl', 'alternative, peak 128'), (S1_64, '', ''),
           (OLD, '', 'old score needs W0 1024 (peak 2048)'), (GA64, '', 'genie bound, not a decoder'),
           (TCC[HB, 'esD5K5'], '', 'previous best (W0 256)'), (TCC[XB, 'esD5K5'], '', ''),
           (TCC[HB, 'tc8d'], '', 'tc8'), (TCC[XB, 'tc1'], '', 'bw64, first codeword'),
           (BEST['Hext'], '', 'best bw16, old rules'), (BEST['H'], '', ''),
           (AC['unsat', 64], '', 'best before the split-rule sweep'), (AC['unsat', 16], '', ''), (AC['chllr', 64], '', ''),
           (OR64, '', ''), (AC['chllr', 16], '', ''), (P32, '', ''), (NOIR_H, '', ''), (P16, '', '')]
_tc8_es_er = [tcr(HB, 'tc8d', 'esD5K5', s)['er'] for s in S4]
_i8 = [r_[0] for r_ in LB_ROWS].index(TCC[HB, 'tc8d'])
LB_ROWS[_i8] = (TCC[HB, 'tc8d'], '', 'tc8: %.0f–%.0f× the early-stop effort' % (min(_tc8_es_er), max(_tc8_es_er)))
LB_SUB_FIG = {ECBEST: 'explore-then-complete R8 + gate + normal-only + degree norm, max_unsat exploration split; plain H; '
                      'RESULTS/ec_split 0007–0009 (job 593666, lib 5bfd6e1)'}
for (cfg, rule), cid in TCC.items():
    LB_SUB_FIG[cid] = 'after_chunk, unsat_checks, split max_unsat; first_prune_width %d; %s; %s' % (
        cfg[2], {'tc1': 'first codeword', 'tc2d': 'tc2 distinct', 'tc4d': 'tc4 distinct', 'tc8d': 'tc8 distinct, min-D output',
                 'esD5K5': 'stop at D/L_c ≤ 5 within K=5 extra rounds, min-D output',
                 'esD6K5': 'stop at D/L_c ≤ 6 within K=5 extra rounds, min-D output'}[rule],
        'beam_scan (job 593562), lib 5bfd6e1' if rule == 'tc1' else 'beam_tc (job %s), lib feature/beam-tc-earlystop' % (
            '593702' if rule.startswith('tc') else '593760'))
ESX, ESH = TCC[XB, 'esD5K5'], TCC[HB, 'esD5K5']
for v_ in (ESX, ESH):   # "between the two gated aSCED-48 variants at every SNR"; the gap to the BP-fail gate shrinks with SNR
    assert min(gr(v_, 'bpfail')) > 1 and max(gr(v_, 'it8')) < 1, (v_, gr(v_, 'bpfail'), gr(v_, 'it8'))
    assert all(a > b for a, b in zip(gr(v_, 'bpfail'), gr(v_, 'bpfail')[1:])), gr(v_, 'bpfail')
for s in S4:   # the early-stop beams are the lowest-FER beam points at 3.0 dB (with tc8) and beat the old best beam everywhere
    assert R(ESX, BX, s)['r'] < 1 and R(ESH, BEST['H'], s)['r'] < 1 and R(ESX, TCC[XB, 'tc1'], s)['r'] < 1
LB_SUB_FIG[OSDC] = ('exact OSD order 4 ≈ ML (ML lower bound within %s); RESULTS/osd4_5g, jobs 593996 + 594005; no effort '
                    'counter' % OSD_LB_TXT)
for (bw, w0), cid in FPWC.items():
    LB_SUB_FIG[cid] = ('plain H, after_chunk, unsat_checks (old score), max_unsat; W0 %d (peak %d); early stop D/L_c ≤ 5, '
                       'K=5; RESULTS/beam_fpw (job 593950), lib d691277' % (w0, 2 * w0))
for (lab, bw, w0), cid in PSC.items():
    LB_SUB_FIG[cid] = ('plain H, after_chunk, max_unsat; %s; W0 %d (peak %d); early stop D/L_c ≤ 5, K=5; RESULTS/prune_scores '
                       '(job 594161), lib 2b0c7a3; scoring cost not in the effort' % (PS_DESC[lab], w0, 2 * w0))
_s1_bp_only = []
for s in S4:
    r_ = _rj(os.path.join(WT, PSP['S1', 64, 128, s]['src'], 'result.json'))['oracle']
    _s1_bp_only.append(1 - r_['trials_with_round0'] / r_['trials'])
hcheck('S1 W0 128 plain-BP-only fraction of frames', '%.2f–%.2f' % (min(_s1_bp_only), max(_s1_bp_only)), '0.60–0.97')
assert min(gr(S1H, 'bpfail')) > 1 and max(gr(S1H, 'it8')) < 1
lb_text = (
    'The best beam is now <strong>W 64 with first-prune width W0 128 (at most 256 parallel BP paths) and the S1 prune score '
    'at every prune</strong> (S1 = Bethe −log Z of the candidate\'s BP messages + 2 × channel path metric of its clamped '
    'bits; one fitted scalar), with after_chunk pruning, the max_unsat split and the early stop D/L_c ≤ 5 within K = 5, on '
    'plain H (RESULTS/prune_scores 0005–0008, job 594161, lib feature/prune-scores @2b0c7a3). Its FER is %s at 3.0 / 3.5 / '
    '4.0 / 4.5 dB: %s× aSCED-48 (%.2f / %.2f dB gain at FER 1e-4 / 1e-5) and %s× OSD-4, which is near ML for this code (the '
    'ML lower bound is within %s of it). The old score (unsat_checks) needs W0 1024 (peak 2048) for the same FER: S1 W0 128 / '
    'old W0 1024 = %s, at %s× its average effort. S2 (3-feature fit) at W0 64 (peak 128) is an equivalent alternative '
    '(%s× S1 W0 128). With a genie keeping the correct path at every prune, W0 64 reaches %s× the old W0 1024: pruning '
    'quality, not width, was the bottleneck. Average effort %s BP iterations per frame (plain BP only on %.0f–%.0f%% of '
    'frames; the S1 scoring cost, about one BP-iteration equivalent per candidate per prune, is not included) = %s× '
    'aSCED-48 behind a plain-BP first stage with the BP-fail gate (%s) and %s× behind the 8-iteration gate (%s), both '
    'measured; the ungated aSCED-48 runs its ensemble on every frame and is not used for effort comparisons. The peak of 256 '
    'paths occurs only on the %s of frames that reach the first prune. The best EC (plain H) is still ahead: S1 W0 128 / EC '
    '= %s at 3.5 / 4.0 / 4.5 dB, with EC at %s× the beam\'s effort. Previous best (v5 of this page): W0 256 with the old '
    'score and the same early stop, %s of aSCED-48 on plain H.') % (
    ferl(S1H), rsl(S1H, ASCED, fmt='%.3f'), gain_db(S1H, ASCED, 1e-4), gain_db(S1H, ASCED, 1e-5), rsl(S1H, OSDC),
    OSD_LB_TXT, rsl(S1H, OLD), xl([pt(S1H, s)['eff'] / pt(OLD, s)['eff'] for s in S4]), rsl(S2H, S1H), rsl(GA64, OLD),
    effl_(S1H), 100 * min(_s1_bp_only), 100 * max(_s1_bp_only), xl(gr(S1H, 'bpfail')), gsl('5G', 'bpfail'),
    xl(gr(S1H, 'it8')), gsl('5G', 'it8'), ' / '.join('%.1e' % PSP['S1', 64, 128, s]['frac_trials_pruned'] for s in S4),
    rsl(S1H, ECBEST, EC_SNRS), ' / '.join('%.1f' % (pt(ECBEST, s)['eff'] / pt(S1H, s)['eff']) for s in EC_SNRS),
    rl(TCC[HB, 'esD5K5'], ASCED))


NEXT = [
    ('done', 'Combine acu + max_unsat with first_prune_width 64 (bw16).',
     'Done in the beam-width scan (job 593562): bw16 fpw64 is at %s (H) and %s (H_ext) of fpw16 over 3.0–4.5 dB, at eff× ≤ %.2f.' % (
         rr(bsr('H', 16, 64)), rr(bsr('Hext', 16, 64)), max(bsr('H', 16, 64, key='eff') + bsr('Hext', 16, 64, key='eff'))), None),
    ('done', 'Beam-width scan 16 / 32 / 64 / 128 / 256 of acu + max_unsat on H and H_ext, each with fpw = bw and fpw = 4·bw.',
     'Done (job 593562, 80 points, %d FE or more; not yet in the explorer). The gain saturates around bw64 fpw256: %s '
     '(H) and %s (H_ext) of bw16 at eff× ≤ %.2f; bw128 and bw256 add little. H_ext bw64 fpw256 against aSCED-48: %s at '
     '3.0 / 3.5 / 4.0 / 4.5 dB.' % (
         BS_MINFE, rr(bsr('H', 64, 256)), rr(bsr('Hext', 64, 256)),
         max(bsr('H', 64, 256, key='eff') + bsr('Hext', 64, 256, key='eff')), ' / '.join('%.2f' % x for x in asc_bw64)), None),
    ('done', 'The same on CCSDS(128,64) and CCSDS(256,128).',
     'Done for std bw16, acu + max_unsat bw16 and bw64 fpw256 (job 593562): bw64 fpw256 reaches %s at 4.0 dB on '
     '(256,128) and %s at 4.5 dB on (128,64); it beats aSCED-31 but not EC.' % (
         fer_txt(pt(SCAN['CCSDS256', 'acu64'], 4.0)['fer']), fer_txt(pt(SCAN['CCSDS128', 'acu64'], 4.5)['fer'])), '#ccsds'),
    ('done', 'Explore-then-complete with max_unsat exploration splits.',
     'Done (job 593666, plus state-VNs-first): max_unsat helps plain H most (%s, max |L| completion), state first is '
     '%s worse; best EC is now plain H, normal-only, max_unsat.' % (
         ecl('H', 'dflt', 'maxunsat'), '%.1f–%.1f×' % (
             min(ecr(p, c, 'stateFirst', s)['r'] for p in EC_PCMS for c in EC_COMPS for s in EC_SNRS),
             max(ecr(p, c, 'stateFirst', s)['r'] for p in EC_PCMS for c in EC_COMPS for s in EC_SNRS))), '#ecsplit'),
    ('done', 'target_converged 2 / 4 / 8 (distinct) and cheap early-stop rules for acu + max_unsat (stop_extra_rounds K, '
             'accept by discrepancy).',
     'Done (jobs 593702 + 593760, lib feature/beam-tc-earlystop, default-off options; offline replays in '
     'RESULTS/beam_earlystop, job 593756). Early stop D/L_c ≤ 5, K = 5 on plain H bw64 fpw256 is at %s of aSCED-48 at '
     '3.0–4.5 dB with effort %s (%s× the BP-fail-gated aSCED-48), matching tc8 up to 4.0 dB.%s' % (
         rl(ESH, ASCED), el(ESH), xl(gr(ESH, 'bpfail'), '%.1f'), (' %d tc8 point(s) at 4.5 dB were still running at build time.' % len(TC_PENDING))
         if TC_PENDING else ''), '#earlystop'),
    ('done', 'Fair effort comparison: measured aSCED-48 with a plain-BP first stage.',
     'Done (hungry-benz-b765c0 RESULTS/soft_asced_gated, Simulation_Env; plain BP NMS 0.75, 32 iterations first): '
     'aSCED-48 costs %s BP iterations per frame behind the BP-fail gate and %s behind the 8-iteration gate at 3.0–4.5 dB, '
     'against %s without a first stage; aSCED-31 on CCSDS(256,128) likewise. These runs measure effort, not FER (FER is '
     'taken as the ungated value).' % (gsl('5G', 'bpfail'), gsl('5G', 'it8'),
                                       ' / '.join(eff_txt(pt(ASCED, s_)['eff']) for s_ in S4)), '#read'),
    ('next', 'Gated FER, and a gated beam.',
     'Run the BP-fail-gated aSCED-48 to 200 frame errors at 4.0–4.5 dB: under the 8-iteration gate BP converged to a '
     'wrong codeword in %s frames at 3.0 / 3.5 / 4.0 / 4.5 dB (rate %s at 4.0 / 4.5 dB, against an aSCED-48 FER of %s), '
     'so the gated FER may sit above the ungated one there. Also run the beam behind the same 32-iteration BP stage, so '
     'both decoders share the first stage.' % (
         ' / '.join('%d' % gq('5G', s)['qw'] for s in S4),
         ' / '.join('%.1e' % (gq('5G', s)['qw'] / gq('5G', s)['frames']) for s in (4.0, 4.5)),
         ' / '.join('%.1e' % pt(ASCED, s)['fer'] for s in (4.0, 4.5))), '#read'),
    ('next', 'SNR-scaled acceptance threshold for the early stop.',
     'With a fixed D/L_c ≤ 5 the rule accepts the first codeword almost always at 4.5 dB (eff× %.2f of tc1) and is %s of '
     'tc8 there; a threshold that scales with SNR is the open item.' % (
         tcr(HB, 'esD5K5', 'tc1', 4.5)['er'], '%s±%.2f' % (fx(es_tc8_h[3]['r']), es_tc8_h[3]['s'])), '#earlystop'),
    ('done', 'First-prune width scan W0 16–1024 (W 16 and 64, early stop).',
     'Done (job 593950): FER falls monotonically with W0; at least %.0f%% of correct-path losses happen at the first prune '
     'from W0 ≥ 4W on; W 64 W0 1024 became the old headline.' % (100 * min(FPW_FIRST4)), '#fpw'),
    ('done', 'Prune score from the BP state (small W0 instead of a huge first prune).',
     'Done (jobs 594148, 594159, 594161): S1 at W0 128 is %s× the old W0 1024 at 1/8 of its peak; S2 at W0 64 %s×.' % (
         rsl(S1H, OLD), rsl(S2H, OLD)), '#prunescore'),
    ('done', 'OSD-4 (≈ ML) reference for the 5G code.', 'Done (jobs 593996, 594005), 1.0–4.5 dB, 300+ FE per point.', '#prunescore'),
    ('done', 'EC initial-BP gate on the channel discrepancy.', 'Done (job 594152): FER × %.2f–%.2f of the reference over both gates and 3.5–4.5 dB; best EC stays '
     'close to ML-limited.' % (min(eg_ratio(v, 'ref', s)['r'] for v in ('nd5.5', 'gi8_or_nd6') for s in EG_SNRS),
                               max(eg_ratio(v, 'ref', s)['r'] for v in ('nd5.5', 'gi8_or_nd6') for s in EG_SNRS)), '#ecgate'),
    ('next', 'Complementarity of the beam with aSCED-48.', 'Not done: no cross-test or fallback with the beam exists (shown for '
     'EC only); needs a shared-noise cross-test with the S1 W0 128 beam.', None),
    ('done', 'Prune score, W0 and early stop on CCSDS(128,64) and CCSDS(256,128).',
     'Done (jobs 595302, 595303, 595343): S1 at W0 128 / old W0 1024 = %s on (128,64) but %s on (256,128); the early stop '
     'is FER-neutral on CCSDS.' % (xl(CS_AC['CCSDS128']), xl(CS_AC['CCSDS256'])), '#ccsds'),
    ('done', 'Quantum beam-search score (Ye, Wecker, Delfosse) as prune score.',
     'Done (job 595285): %.2f–%.2f× the FER of unsat_checks, %.2f–%.2f× S1.' % (
         min(QB_VS_OLD), max(QB_VS_OLD), min(QB_VS_S1), max(QB_VS_S1)), '#prunescore'),
    ('next', 'CCSDS(256,128): refit / check the S1 weights offline.',
     'A W0 1024 dump on (256,128) with the exact first-prune replay, to see whether the 5G weight 2 is off there and '
     'whether a refit closes the gap to the old W0 1024.', '#ccsds'),
    ('next', 'CCSDS(256,128): S1 at larger W0 (256–1024).', 'Find the W0 at which S1 matches the old W0 1024 on this code.',
     '#ccsds'),
    ('next', 'CCSDS(256,128): an ML reference.', 'OSD-3 / OSD-4 are far from ML on this code; a higher-order OSD or a '
     'literature ML curve is needed before any gap-to-ML statement.', '#ccsds'),
    ('next', 'Controlled timing of the S1 feature cost; latency distribution (p99, max).',
     'The scoring cost is not in the effort and no latency distribution is recorded.', '#prunescore'),
    ('next', 'Combine the early stop with the EC split-rule result.',
     'Not run yet: e.g. use the max_unsat split and early stop together with explore-then-complete, whose best variant is '
     'now plain H, normal-only, max_unsat.', '#ecsplit'),
]


NEXT_LINK = {'#read': 'See How effort is counted.', '#ccsds': 'See the CCSDS section.', '#ecsplit': 'See the EC split-rule section.',
             '#earlystop': 'See the stopping-rule section.', '#fpw': 'See First-prune width.',
             '#prunescore': 'See Prune scores.', '#ecgate': 'See EC gate.'}


def next_html():
    out = []
    for st, what, res, link in NEXT:
        pill = {'done': '<span class="pill good">done</span>', 'next': '<span class="pill next">next</span>'}.get(
            st, '<span class="pill warn">in progress</span>')
        more = (' <a href="%s">%s</a>' % (link, NEXT_LINK[link])) if link else ''
        out.append('<li>%s %s %s%s</li>' % (pill, E(what), E(res), more))
    return ''.join(out)


# ---------------------------------------------------------------- text-only diagnostics table


def textonly_html():
    out = ['<table><thead><tr><th>Diagnostic</th><th>bw</th><th>tc</th><th>Eb/N0</th><th>FER</th><th>Status</th>'
           '<th>Source</th><th>Notes</th></tr></thead><tbody>']
    for t in TEXT_ONLY:
        invalid = t['label'].startswith('INVALID')
        st = '<span class="pill bad">invalid</span>' if invalid else '<span class="pill warn">no files</span>'
        out.append('<tr%s><td class="wrap">%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td>'
                   '<td class="wrap mono">%s</td><td class="wrap">%s</td></tr>' % (
                       ' class="invalid"' if invalid else '', E(t['label']), t['beam_width'] or '–',
                       t['target_converged'] if t['target_converged'] is not None else '–',
                       '%.1f' % t['snr'] if t['snr'] is not None else '–',
                       fer_txt(t['fer']) if t['fer'] is not None else '–', st, E(t['source']), E(t['notes'])))
    out.append('</tbody></table>')
    return ''.join(out)


# ---------------------------------------------------------------- validation
for c in curves.values():
    if not c['pts']:
        issues.append('curve %s has no points' % c['id'])
    for q in c['pts']:
        for k in ('x', 'fer'):
            v = q[k]
            if k == 'fer' and v is None and c['kind'] == 'gated' and c['code'] != '5G':
                continue   # CCSDS gated aSCED-31: effort only (no FER to 200 FE)
            if v is None or not math.isfinite(v) or (k == 'fer' and v <= 0):
                issues.append('bad %s in %s at %s' % (k, c['id'], q['x']))
        if q['eff'] is not None and not math.isfinite(q['eff']):
            issues.append('bad effort in %s' % c['id'])
for dm in DIMS:
    for cid in dm['curves']:
        if not curves[cid]['pts']:
            issues.append('empty curve in dim %s' % dm['id'])
    for row in dm['rows']:
        if not row['cells']:
            issues.append('pair without common SNR in dim %s: %s vs %s' % (dm['id'], row['v'], row['b']))
        for k, cell in row['cells'].items():
            for f in ('r', 's'):
                if cell[f] is None or not math.isfinite(cell[f]):
                    issues.append('non-finite ratio in %s %s' % (dm['id'], k))

# ---------------------------------------------------------------- serialise for the page
PT_FIELDS = [k for k in POINTS[0].keys()]
page_points = []
for p in POINTS:
    q = dict(p)
    q['code'] = code_short(p['code'])
    page_points.append(q)


def curve_out(c):
    o = dict(id=c['id'], kind=c['kind'], sweep=c['sweep'], code=c['code'], pcm=c['pcm'], cg=c['cg'],
             label=c['label'], desc=c['desc'], epochs=sorted(c['epochs']), commits=sorted(c['commits']), pts=c['pts'])
    if c['kind'] == 'pool':
        o['runs'] = c['runs']
    if c.get('share'):
        o['share'] = c['share']
    return o


DATA = dict(generated=D['generated'], points=page_points, refs=REFS,
            curves=[curve_out(c) for c in curves.values()],
            dims=[{k: v for k, v in dm.items() if k not in ('verdict', 'also', 'card')} for dm in DIMS],
            scatter=scatter, families=FAMILIES,
            plotRefs=[ASCED, EC, BP], refStyles=REF_STYLES, figs=FIGS, esScatter=ES_SCATTER, xyFigs=XYFIGS,
            freeDefault=[P16, BEST['H'], OLD, S1H, ASCED, OSDC])
data_json = json.dumps(DATA, separators=(',', ':'), allow_nan=False).replace('</', '<\\/')


def dim_sections_html():
    out = []
    for dm in DIMS:
        if dm['verdict'] is None:
            continue
        mark = ' <span class="pill warn">crosses comparable groups</span>' if dm['cross'] else ''
        new = ' <span class="pill good">new</span>' if any(curves[c]['sweep'] == 'beam_rules' for c in dm['curves']) else ''
        first = 'Open in the explorer' if not dm['also'] else 'Open %s in the explorer' % ('plain H' if dm['id'].endswith('_h') else 'it')
        btns = '<button type="button" class="btn open-dim" data-dim="%s">%s</button>' % (dm['id'], E(first))
        btns += ''.join(' <button type="button" class="btn open-dim" data-dim="%s">%s</button>' % (d2, E(t)) for d2, t in dm['also'])
        out.append('<section class="card dimsec" id="dim-%s"><header><h2>%s</h2>%s%s</header>'
                   '<p class="sub">%s</p><p class="verdict">%s</p>%s'
                   '<p class="btnrow">%s</p></section>' % (
                       dm['id'], E(dm['card']), new, mark, E(dm['sub']), dm['verdict'],
                       ('<p class="smallprint">%s</p>' % E(dm['note'])) if dm['note'] else '', btns))
    return ''.join(out)


def dim_toc():
    return ''.join('<a href="#dim-%s">%s</a>' % (dm['id'], E(dm['card'])) for dm in DIMS if dm['verdict'] is not None)


NEVER = [
    ('iters_per_round', 'always 5. It is the chunk length between splits and, for after_chunk, the scoring horizon.'),
    ('IR-only split mask; split masks at bw ≠ 16', 'RESULTS/beam_rules swept normal-only, no-state and IR-first masks at bw16; IR-only exists only in a 100k-frame smoke run.'),
    ('warm_start = false', 'only a text-only cold-restart diagnostic, no run with 200 frame errors.'),
    ('split_top_k > 2', 'the lib allows up to 8; stk2 was never combined with after_chunk, unsat_checks, keep-alive or bw64.'),
    ('other clamp values', 'only 30 and 1e6; no truly hard clamp (needs a decoder change).'),
    ('SPA inside beam search', 'every beam point uses MSA 0.75 with flooding; no other norm_factor, no layered schedule.'),
    ('plain-H beam beyond bw16 with the std rules or min |L|', 'plain H beyond bw16 exists only for acu + max_unsat, in '
     'RESULTS/beam_scan (job 593562, bw16–256, not yet in the explorer).'),
    ('CCSDS beyond the scanned configurations', 'RESULTS/beam_scan ran std · min |L| bw16, acu · max_unsat bw16 and '
     'acu · max_unsat bw64 fpw256 over SNR on both codes; RESULTS/ccsds_S1 added bw64 with W0 64 / 128 / 256 / 1024, S1 or '
     'unsat_checks, early stop (see CCSDS); no other width, rule, mask, refitted score or q > 0 with max_unsat.'),
    ('unsat_checks at split_time; after_chunk + unsat_checks with tc > 1 and the min-|L| split; after_chunk at bw32 or bw ≥ 128 with the min-|L| split',
     'after_chunk at bw32, 128 and 256 exists only with max_unsat (RESULTS/beam_scan); tc > 1 with after_chunk only with '
     'max_unsat at bw16 fpw64 and bw64 fpw256 (RESULTS/beam_tc).'),
    ('after_chunk with keep-alive', 'rejected by the lib.'),
    ('max_iterations other than 32 and 1000; target_converged other than 1, 2, 4, 6 and 8; keep-alive at bw ≠ 16',
     'tc2 / tc4 / tc8 counting distinct codewords only (RESULTS/beam_tc); non-distinct counting only in the offline replay.'),
    ('early stop beyond esD5K5 / esD6K5', 'the lib rule (accept_max_discrepancy + stop_extra_rounds) ran only with K = 5 '
     'and D/L_c ≤ 5 (H_ext bw16, H_ext bw64, plain H bw64, CCSDS bw64 in RESULTS/ccsds_S1) or ≤ 6 (H_ext bw64); not at '
     'plain H bw16, no SNR-scaled threshold. Other K, thresholds and rules exist only as offline replays (RESULTS/beam_earlystop).'),
    ('beam width > 64 other than acu + max_unsat', 'bw128 and bw256 ran only with acu + max_unsat in RESULTS/beam_scan '
     '(not yet in the explorer); for split_time, bw256 is a text-only diagnostic; bw48 only in the epoch-A waterfall.'),
    ('beam points at 4.5 dB', 'only the noir bw16 runs, RESULTS/beam_rules (H and H_ext, bw16), RESULTS/beam_scan '
     '(5G acu + max_unsat, CCSDS(128,64)) and RESULTS/beam_tc.'),
    ('split rules other than min |L|, the |L| percentile and max_unsat', 'max_unsat_ratio only in a smoke run; the randomized split policy and a hybrid warm/cold restart were never implemented.'),
    ('max_unsat with beam_initial_iters; split-rule options with tc > 1, stk2 or keep-alive; split masks at bw ≠ 16 or on CCSDS',
     'max_unsat with first_prune_width, at bw16–256 and on CCSDS is covered by RESULTS/beam_scan (job 593562); max_unsat '
     'with tc > 1 and early stop by RESULTS/beam_tc (jobs 593702, 593760).'),
]




def share_html():
    out = ['<table class="share"><thead><tr><th>Configuration</th><th>FER at 3.5 dB</th><th>× std · min |L| · all</th>'
           '<th>Split share normal / state / IR</th></tr></thead><tbody>']
    order = []
    for pcm in PCML:
        for suf in ('std_minllr_all', 'std_maxunsat_all', 'acu_minllr_all', 'acu_maxunsat_all',
                    'std_minllr_%s' % MASKOF[pcm], 'std_maxunsat_%s' % MASKOF[pcm], 'acu_minllr_%s' % MASKOF[pcm],
                    'acu_maxunsat_%s' % MASKOF[pcm], 'acu_minllr_all_init20', 'acu_minllr_all_fpw64'):
            order.append(B(pcm, suf))
        if pcm == 'Hext':
            order += [IRm, IRx]
    assert len(order) == 22 and len(set(order)) == 22
    assert sorted(order) == sorted(c['id'] for c in curves.values() if c['kind'] == 'run' and c['sweep'] == 'beam_rules')
    for cid in order:
        c = curves[cid]
        q = pt(cid, 3.5)
        sh = c['share']['3.5']
        bar = ''.join('<span class="seg-%s" style="width:%.1f%%"></span>' % (k, 100 * x) for k, x in zip(VT, sh) if x > 0)
        pcm = 'Hext' if c['pcm'] == 'H_ext' else 'H'
        r = '1' if cid == BSTD[pcm] else '%s±%.2f' % (fx(R(cid, BSTD[pcm], 3.5)['r']), R(cid, BSTD[pcm], 3.5)['s'])
        out.append('<tr%s><td class="wrap">%s</td><td>%s</td><td>%s</td><td><div class="sharebar" role="img" '
                   'aria-label="normal %s, state %s, IR %s">%s</div><div class="sharenum">%s / %s / %s</div></td></tr>' % (
                       ' class="hlrow"' if cid in BEST.values() else '', E(c['label']), fer_txt(q['fer']), r,
                       pct(sh[0]), pct(sh[1]), pct(sh[2]), bar, pct(sh[0]), pct(sh[1]), pct(sh[2])))
    out.append('</tbody></table>')
    return ''.join(out)


BR_RESULTS = (
    '<p>All 88 points have %d–%d frame errors. Ratios are against std · min |L| · all VNs of the same PCM at 3.0 / 3.5 / '
    '4.0 / 4.5 dB.</p><ul class="plain">'
    '<li><strong>max_unsat split</strong> (split_time + channel_llr): H %s, H_ext %s.</li>'
    '<li><strong>after_chunk + unsat_checks</strong> with min |L|: H %s, H_ext %s.</li>'
    '<li><strong>Both</strong> (acu + max_unsat): H %s, H_ext %s, at effort %s (H) and %s (H_ext) against %s and %s '
    'for std. The two gains roughly multiply.</li>'
    '<li><strong>No state VNs</strong> hurts in every combination (masked / all %s on H, %s on H_ext). In the best '
    'config max_unsat puts %s (H) and %s (H_ext) of its splits on state VNs at 3.5 dB.</li>'
    '<li><strong>IR first</strong> + 20 initial iterations (H_ext acu): min |L| %s, max_unsat %s, worse than acu on all VNs '
    '(%s) and far worse than acu + max_unsat. 20 initial iterations alone change little (%s of acu · min |L|). IR-first '
    'splitting does not help.</li>'
    '<li><strong>first_prune_width 64</strong> under acu · min |L|: H %s, H_ext %s, i.e. %s–%s of acu at eff×%s–%s.</li>'
    '<li><strong>Best beam of this sweep</strong> (H_ext acu + max_unsat, bw16; superseded, see Prune scores) against aSCED-48 (own simulator, pooled; %s): %s, with '
    'effort %s, i.e. %s× aSCED-48 behind a plain-BP first stage with the BP-fail gate (%s, measured) and %s× behind the '
    '8-iteration gate (%s). The ungated aSCED-48 (%s) runs its ensemble on every frame and is not a fair effort '
    'yardstick. Against the best EC on H_ext (%s): %s.</li>'
    '<li><strong>H vs H_ext</strong> under acu + max_unsat: H at %s of H_ext (H FER %s). The IR VNs no longer cost anything '
    'under the better rules.</li></ul>') % (
    min(q['fe'] for c in curves.values() if c['sweep'] == 'beam_rules' and c['kind'] == 'run' for q in c['pts']),
    max(q['fe'] for c in curves.values() if c['sweep'] == 'beam_rules' and c['kind'] == 'run' for q in c['pts']),
    rl(B('H', 'std_maxunsat_all'), BSTD['H']), rl(B('Hext', 'std_maxunsat_all'), BSTD['Hext']),
    rl(B('H', 'acu_minllr_all'), BSTD['H']), rl(B('Hext', 'acu_minllr_all'), BSTD['Hext']),
    rl(BEST['H'], BSTD['H']), rl(BEST['Hext'], BSTD['Hext']), el(BEST['H']), el(BEST['Hext']), el(BSTD['H']), el(BSTD['Hext']),
    mr('H'), mr('Hext'), pct(share(BEST['H'])), pct(share(BEST['Hext'])),
    rl(IRm, BSTD['Hext']), rl(IRx, BSTD['Hext']), rl(AMa, BSTD['Hext']), rl(AI20, AMa),
    rl(B('H', 'acu_minllr_all_fpw64'), BSTD['H']), rl(B('Hext', 'acu_minllr_all_fpw64'), BSTD['Hext']),
    '%.2f' % min(min(rng(B(pc, 'acu_minllr_all_fpw64'), B(pc, 'acu_minllr_all'), S4)) for pc in PCML),
    '%.2f' % max(max(rng(B(pc, 'acu_minllr_all_fpw64'), B(pc, 'acu_minllr_all'), S4)) for pc in PCML),
    er_txt(min(min(rng(B(pc, 'acu_minllr_all_fpw64'), B(pc, 'acu_minllr_all'), S4, 'er')) for pc in PCML)),
    er_txt(max(max(rng(B(pc, 'acu_minllr_all_fpw64'), B(pc, 'acu_minllr_all'), S4, 'er')) for pc in PCML)),
    ' / '.join(fer_txt(pt(ASCED, s_)['fer']) for s_ in S4), rl(BX, ASCED), el(BX),
    xl(gr(BX, 'bpfail')), gsl('5G', 'bpfail'), xl(gr(BX, 'it8')), gsl('5G', 'it8'),
    ' / '.join(eff_txt(pt(ASCED, s_)['eff']) for s_ in S4),
    ' / '.join(fer_txt(pt(EC, s_)['fer']) for s_ in S4), ' / '.join('%.1f×' % R(BX, EC, s_)['r'] for s_ in S4),
    rl(BEST['H'], BEST['Hext']), ' / '.join(fer_txt(pt(BEST['H'], s_)['fer']) for s_ in S4))

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'template.html')) as fh:
    TEMPLATE = fh.read()

n_full = sum(1 for p in POINTS if not p['smoke'])   # includes the CCSDS beam_scan points read directly
n_smoke = sum(1 for p in POINTS if p['smoke'])
min_fe_full = min(p['errors'] for p in POINTS if not p['smoke'])
low_smoke = [p for p in POINTS if p['smoke'] and p['errors'] < 200]

_bp_s4 = [(pt(BP, s_) or pt('ref:bp_paper', s_)) for s_ in S4]
EFF_NOTE = (
    'Every decoder is counted the same way: BP iterations summed over all paths (or ensemble members) that ran in a '
    'frame, averaged over frames. What differs is the first stage. <strong>Beam search</strong> starts with one path, '
    'which is plain BP; it splits only if that path has not converged after its first chunk (5 iterations), so at high '
    'SNR most frames cost what plain BP costs (plain BP NMSA-32: %s iterations per frame, FER %s at 3.0 / 3.5 / 4.0 / '
    '4.5 dB). <strong>The aSCED-48 reference</strong> (own simulator; %s per frame, tc1 %s) has no BP first stage: it '
    'runs its whole ensemble on every frame, so its effort is not comparable with the beam\'s and is labelled <em>no BP '
    'first stage</em>. <strong>Explore-then-complete</strong> has one (it explores only if BP has not converged within 8 '
    'iterations), so beam-vs-EC effort ratios are like for like. <strong>Gated aSCED-48 (measured)</strong>: aSCED-48 '
    'behind plain BP (NMS 0.75 flooding, 32 iterations, included in the effort), from '
    '<code>RESULTS/soft_asced_gated</code> in the hungry-benz-b765c0 worktree (Simulation_Env, FullParallel ML '
    'selection; a different simulator, FER agrees). <em>BP-fail gate</em>: ensemble only when BP fails after 32 '
    'iterations (%s per frame; counted on the frames where BP did not return the transmitted codeword, which differs from '
    'a non-convergence gate only by the rare frames where BP converges to a wrong codeword after more than 8 '
    'iterations). <em>8-it gate</em>, the rule EC uses: ensemble when BP fails or needs more than 8 '
    'iterations (%s). Those runs measure effort, not FER (each stops after 5024 gated frames); the figures draw them at '
    'the ungated aSCED-48 FER. The gated FER is the ungated one plus frames where BP converges to a wrong codeword: '
    'under the 8-it gate %s such frames at 3.0 / 3.5 / 4.0 / 4.5 dB (rate %s at 4.5 dB against an aSCED-48 FER of %s), '
    'so the approximation is weakest at 4.5 dB; under the BP-fail gate it is not measured. aSCED-31 on CCSDS(256,128) '
    'was measured the same way. An earlier version of this page used an estimate (plain-BP effort + BP failure rate × '
    'ungated aSCED-48 effort); the measured runs replace it.') % (
    ' / '.join(eff_txt(b_['eff']) for b_ in _bp_s4), ' / '.join('%.1e' % b_['fer'] for b_ in _bp_s4),
    '%.0f–%.0f' % (min(pt(ASCED, s_)['eff'] for s_ in S4), max(pt(ASCED, s_)['eff'] for s_ in S4)),
    '%.0f–%.0f' % (min(q_['eff'] for q_ in curves['ref:asced48_tc1']['pts']), max(q_['eff'] for q_ in curves['ref:asced48_tc1']['pts'])),
    gsl('5G', 'bpfail'), gsl('5G', 'it8'), ' / '.join('%d' % gq('5G', s_)['qw'] for s_ in S4),
    '%.1e' % (gq('5G', 4.5)['qw'] / gq('5G', 4.5)['frames']), '%.1e' % pt(ASCED, 4.5)['fer'])

subs = {
    '@@EFFNOTE@@': EFF_NOTE,
    '@@DATA@@': data_json,
    '@@GENERATED@@': E(D['generated']),
    '@@NFULL@@': str(n_full),
    '@@NSMOKE@@': str(n_smoke),
    '@@MINFE@@': str(min_fe_full),
    '@@NREFS@@': str(len(REFS)),
    '@@SMOKELOW@@': ', '.join('%s (%d FE)' % (E(p['source_dir']), p['errors']) for p in low_smoke) or 'none',
    '@@LEADERBOARD@@': leaderboard_html(),
    '@@LBTEXT@@': lb_text,
    '@@DIMSECTIONS@@': dim_sections_html(),
    '@@DIMTOC@@': dim_toc(),
    '@@CCSDS@@': ccsds_html(),
    '@@CCSDS1@@': ccsds_s1_html(),
    '@@CCSDSVERDICT@@': CCSDS_VERDICT,
    '@@ECVERDICT@@': ec_verdict_html(),
    '@@ECTABLE@@': ec_table_html(),
    '@@ECFIGS@@': ''.join('<h3>%s</h3>%s' % ('Plain H' if pcm == 'H' else 'H_ext', fig_div('ec_' + pcm.lower())) for pcm in EC_PCMS),
    '@@EARLYSTOP@@': es_html(),
    '@@NTC@@': str(len(TCP) - sum(1 for k in TCP if k[3] == 'tc1')),
    '@@NEXT@@': next_html(),
    '@@NSCAN@@': str(len(POINTS) - N_INVENTORY_POINTS),
    '@@TEXTONLY@@': textonly_html(),
    '@@NEVER@@': ''.join('<li><strong>%s</strong>%s</li>' % (E(a), (': ' + E(b)) if b else '') for a, b in NEVER),
    '@@BRRESULTS@@': BR_RESULTS,
    '@@SHARETABLE@@': share_html(),
    '@@NOEFF@@': ', '.join('%d at %.1f dB' % (no_eff_count[s], s) for s in SC_SNRS),
    '@@FPW@@': fpw_html(),
    '@@PRUNESCORE@@': ps_html(),
    '@@ECGATE@@': ecgate_html(),
    '@@BAX@@': bax_html(),
    '@@ECPS@@': ecps_html(),
    '@@CAVEATS@@': caveats_html(),
    '@@OSDLB@@': E(OSD_LB_TXT),
}
page = TEMPLATE
for k, v in subs.items():
    assert k in page, k
    page = page.replace(k, v)
assert '@@' not in page, 'unreplaced placeholder'
for fid in FIGS:   # every figure spec has exactly one container on the page, and vice versa
    assert page.count('data-fig="%s"' % fid) == 1, fid
assert page.count('data-fig="') == len(FIGS)
for fid in XYFIGS:
    assert page.count('data-xyfig="%s"' % fid) == 1, fid
assert page.count('data-xyfig="') == len(XYFIGS)
for bad in (r'NaN', r'(?<!is )undefined', r'Infinity'):   # ("... is undefined" is prose in the early-stop tables)
    assert not re.search(bad, page), bad
with open(OUT, 'w') as fh:
    fh.write(page)

print('wrote %s (%d bytes)' % (OUT, len(page.encode())))
print('curves: %d (run %d, pooled %d, smoke %d, ref %d)' % (
    len(curves), sum(c['kind'] == 'run' for c in curves.values()), sum(c['kind'] == 'pool' for c in curves.values()),
    sum(c['kind'] == 'smoke' for c in curves.values()), sum(c['kind'] == 'ref' for c in curves.values())))
for c in curves.values():
    if c['kind'] == 'pool':
        print('  pool', c['label'], '<-', ', '.join(c['runs']))
print('handoff cross-check (page value | handoff value):')
for what, got, want in HANDOFF_CHECK:
    print('  %-62s %-14s %s%s' % (what, got, want, '' if got == want or want.startswith(got) else '   <-- differs'))
print('issues:')
for i in issues:
    print('  -', i)
