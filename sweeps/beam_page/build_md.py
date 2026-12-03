import json, math
from collections import defaultdict
WT="/home/pj9034/aSCED/.claude/worktrees/beam_search"
d=json.load(open(WT+"/sweeps/plot_data/beam_results.json"))
P=[p for p in d['points'] if not p['smoke']]
R=d['references']

def sel(**kw):
    out=[]
    for p in P:
        ok=True
        for k,v in kw.items():
            if k=='src':
                if p['source_dir'].split('/')[1]!=v: ok=False
            elif k=='tag':
                if p['tag']!=v: ok=False
            elif k=='score':
                if not p['score_policy'].startswith(v): ok=False
            elif k=='q':
                if (p['split_percentile'] or 0)!=v: ok=False
            else:
                if p[k]!=v: ok=False
        if ok: out.append(p)
    return out

def curve(ps):
    by=defaultdict(list)
    for p in ps: by[p['snr']].append(p)
    c={}
    for snr,l in by.items():
        E=sum(p['errors'] for p in l); T=sum(p['trials'] for p in l)
        eff=[p['effort'] for p in l if p['effort'] is not None]
        efT=sum(p['effort']*p['trials'] for p in l if p['effort'] is not None)/sum(p['trials'] for p in l if p['effort'] is not None) if eff else None
        c[snr]=dict(fer=E/T,E=E,T=T,eff=efT,n=len(l),src=sorted(set(p['source_dir'].split('/')[1] for p in l)),libs=sorted(set(p['lib_commit'] for p in l)))
    return c

BASE=dict(code=d['points'][0]['code'],pcm='H_ext',num_ad_blocks=2,prune_timing='split_time',split_top_k=1,keep_alive=False,clamp_llr=30.0,iters_per_round=5,cn_update='msa')
def from_q0(code,q):
    return curve([p for p in P if p['source_dir'].split('/')[1]=='split_pct' and p['code']==code and (p['split_percentile'] or 0)==q])
def base(bw=16,tc=1,mi=1000,**kw):
    """Earlier sweeps only: RESULTS/beam_rules is kept out of these pools (its duplicates are checked in section 1)."""
    a=dict(BASE); a.update(beam_width=bw,target_converged=tc,max_iterations=mi,score='channel_llr',q=0); a.update(kw)
    return [p for p in sel(**a) if p['source_dir'].split('/')[1]!='beam_rules']
def br(tag):
    return curve(sel(src='beam_rules',tag=tag))

def fmt(x):
    if x is None: return "–"
    return f"{x:.3g}"
def fe(E): return f"{E}" + (" ⚠" if E<200 else "")

lines=[]
def L(s=""): lines.append(s)

def compare(title, variants, baseline, bname, note=None):
    """variants: list of (label, curve); baseline curve"""
    L(f"**{title}** — baseline: {bname}")
    if note: L(f"\n{note}\n")
    snrs=sorted(set(s for _,c in variants for s in c) | set(baseline))
    L("")
    L("| Variant | " + " | ".join(f"{s:g} dB" for s in snrs) + " |")
    L("|---|" + "---|"*len(snrs))
    row="| baseline | "
    for s in snrs:
        b=baseline.get(s)
        row+= (f"{fmt(b['fer'])} ({fe(b['E'])} FE, eff {fmt(b['eff'])}) | " if b else "– | ")
    L(row)
    for lab,c in variants:
        row=f"| {lab} | "
        for s in snrs:
            v=c.get(s); b=baseline.get(s)
            if not v: row+="– | "; continue
            t=f"{fmt(v['fer'])} ({fe(v['E'])} FE"
            if v['eff'] is not None: t+=f", eff {fmt(v['eff'])}"
            t+=")"
            if b:
                r=v['fer']/b['fer']; sig=math.sqrt(1/v['E']+1/b['E'])
                t+=f" **×{r:.2f}**±{r*sig:.2f}"
                if v['eff'] is not None and b['eff']: t+=f", eff×{v['eff']/b['eff']:.2f}"
            row+=t+" | "
        L(row)
    L("")

# --------------------------------------------------------------- header
L("# Beam-search FER inventory (aSCED project)")
L("")
L(f"Generated {d['generated']} from `RESULTS/` of the `beam_search` worktree; data in `sweeps/plot_data/beam_results.json`.")
L("Read-only inventory: nothing was rerun. Only beam architecture rows (split / score / prune) are inventoried; explore-then-complete (EC),")
L("fallback and aSCED-only rows appear only as references. SNR = Eb/N0 (dB). effort = average total BP iterations per frame over all paths.")
L("Ratios are variant FER / baseline FER at the same SNR, ± one sigma from Poisson counts (sqrt(1/FE_v + 1/FE_b)); eff× = effort ratio.")
L("⚠ marks a point with < 200 frame errors.")
L("")
# --------------------------------------------------------------- counts
L("## 0. Counts and provenance")
L("")
cnt=defaultdict(lambda: dict(n=0,minE=10**9,maxE=0,snr=set(),libs=set(),dates=set(),venv=set(),job=set()))
for p in d['points']:
    k=p['source_dir'].split('/')[1]
    c=cnt[k]; c['n']+=1; c['minE']=min(c['minE'],p['errors']); c['maxE']=max(c['maxE'],p['errors']); c['snr'].add(p['snr'])
    c['libs'].add(f"{p['lib_branch']}@{p['lib_commit']}"); c['dates'].add(p['date'][:10]); c['venv'].add(p['venv']); c['job'].add(str(p['slurm_job']))
L(f"Beam points: **{len(d['points'])}** ({len(P)} full-run + {len(d['points'])-len(P)} smoke). References: **{len(R)}** points. Text-only diagnostics (no files): {len(d['text_only_diagnostics'])}.")
L("")
L("| Source (RESULTS/…) | points | SNRs (dB) | FE range | lib | venv | SLURM | date |")
L("|---|---|---|---|---|---|---|---|")
for k,c in sorted(cnt.items()):
    L(f"| {k} | {c['n']} | {', '.join(f'{s:g}' for s in sorted(c['snr']))} | {c['minE']}–{c['maxE']} | {'; '.join(sorted(c['libs']))} | {'; '.join(sorted(c['venv']))} | {', '.join(sorted(c['job']))} | {', '.join(sorted(c['dates']))} |")
L("")
L("Lib provenance evidence (per point in `lib_evidence`):")
seen=set()
for p in d['points']:
    k=(p['lib_commit'],p['lib_evidence'])
    if k in seen: continue
    seen.add(k); L(f"- `{p['lib_commit']}`: {p['lib_evidence']}")
L("")
L("Fixed in every beam point unless the table says otherwise: MSA 0.75, flooding, early stopping, `iters_per_round` 5, `warm_start` true, "
  "`eligible_vns` empty (= all VNs, including punctured state VNs and IR VNs), `affine_offset` 0, frame error = any of the n (or n_ext) "
  "positions wrong (`Simulation_Env(..., \"all\")`), random codewords (`init(..., False)`), clamp_llr 30, split rule min |LLR_total|, "
  "split_time pruning, channel_llr score, target_converged 1, max_iterations 1000, 5G code on H_ext (num_ad_blocks 2, 110×176).")
L("RESULTS/beam_rules (lib 5bfd6e1) also varies `split_policy` (min_abs_llr / max_unsat), the split mask (`split_allowed`, `split_priority`), "
  "`beam_initial_iters` and `first_prune_width`; every other point has split_mask all, beam_initial_iters = iters_per_round (5) and first_prune_width = beam_width.")
L("`oracle_trace` is on in RESULTS/oracle, oracle_prune_timing, noir, split_pct and beam_rules; the lib documents it as observational only (bit-identical decisions).")
L("")

_mn=min(P,key=lambda p:p['errors'])
L(f"All {len(P)} full-run beam points have ≥ 200 frame errors (minimum {_mn['errors']}, waterfall beam16_capped32 @ 4.0 dB). The 88 RESULTS/beam_rules points have {min(p['errors'] for p in P if '/beam_rules/' in p['source_dir'])}–{max(p['errors'] for p in P if '/beam_rules/' in p['source_dir'])} FE (300-FE target). Of the 5 smoke points, `split_pct_smoke/0008_beam_bw16_q0_snr4` has 196 FE; smoke points are flagged `smoke: true` and are not used in the tables below.")
L("")
KEYROWS=[]
def keyrow(dim, lab, v, b, bname, verdict):
    cells=[]
    for snr in (3.0,3.5,4.0):
        if snr in v and snr in b:
            r=v[snr]['fer']/b[snr]['fer']; sg=r*math.sqrt(1/v[snr]['E']+1/b[snr]['E'])
            e=(f", eff×{v[snr]['eff']/b[snr]['eff']:.2g}" if v[snr]['eff'] is not None and b[snr]['eff'] else "")
            cells.append(f"×{r:.2f}±{sg:.2f}{e}")
        else: cells.append("–")
    KEYROWS.append(f"| {dim} | {lab} | {bname} | " + " | ".join(cells) + f" | {verdict} |")
# --------------------------------------------------------------- reproducibility
L("## 1. Baseline reproducibility across runs and lib versions")
L("")
L("The default config (bw 16, tc 1, max_it 1000, split_time, channel_llr, clamp 30, H_ext nb 2) was run 6 times on 5 lib commits; bw 32 three times. Per-run FER (FE, lib):")
L("")
L("| Config | SNR | pooled FER | chi² / dof | runs |")
L("|---|---|---|---|---|")
for bw in (16,32):
    by=defaultdict(list)
    for p in base(bw=bw): by[p['snr']].append(p)
    for snr,ps in sorted(by.items()):
        E=sum(p['errors'] for p in ps); T=sum(p['trials'] for p in ps); f=E/T
        chi=sum((p['errors']-f*p['trials'])**2/(f*p['trials']) for p in ps)
        L(f"| bw{bw} | {snr:g} | {f:.3g} | {chi:.1f} / {len(ps)-1} | " + "; ".join(f"{p['source_dir'].split('/')[1]}/{p['tag']}: {p['fer']:.3g} ({p['errors']}, {p['lib_commit']})" for p in ps) + " |")
L("")
L("All runs agree within statistics except a mild outlier: RESULTS/oracle bw16 at 3.5 dB (2.11e-3) is 0.87× the pooled 2.41e-3 (chi² 9.6 on 5 dof, p ≈ 0.09). "
  "So lib commits 4636e7b … 55185f3 behave the same for the default beam config, which is why `comparable_group` does not split by lib. "
  "Below, the baseline is the **pooled** curve of all identical-config runs unless a same-run baseline is named; same-run ratios are given where they differ materially.")
L("")
B16=curve(base()); B32=curve(base(bw=32))
L("**RESULTS/beam_rules repeats three earlier configs** (job 593156, lib 5bfd6e1, 300-FE target). They agree with the earlier runs, so the results page pools them; source_dir keeps them apart. The tables in this file keep the earlier pools (without beam_rules) so that their numbers stay as before.")
L("")
L("| beam_rules row | earlier runs (pooled) | SNR | beam_rules FER (FE) | earlier FER (FE) | ratio ± 1σ | chi² / dof with beam_rules |")
L("|---|---|---|---|---|---|---|")
_chk=[("Hext_bw16_std_minllr_all","bw16 default H_ext (6 runs)",base()),
      ("H_bw16_std_minllr_all","noir H_beam_bw16",sel(src='noir',pcm='H')),
      ("Hext_bw16_acu_minllr_all","oracle_prune_timing ac_unsat_bw16",base(prune_timing='after_chunk',score='unsat_checks'))]
for tag,lab,old in _chk:
    new=sel(src='beam_rules',tag=tag); oc=curve(old)
    for p in sorted(new,key=lambda p:p['snr']):
        if p['snr'] not in oc: continue
        o=oc[p['snr']]; r=p['fer']/o['fer']; sg=r*math.sqrt(1/p['errors']+1/o['E'])
        ps=[q for q in old if q['snr']==p['snr']]+[p]; E=sum(q['errors'] for q in ps); T=sum(q['trials'] for q in ps); f=E/T
        chi=sum((q['errors']-f*q['trials'])**2/(f*q['trials']) for q in ps)
        L(f"| {tag} | {lab} | {p['snr']:g} | {p['fer']:.3g} ({p['errors']}) | {o['fer']:.3g} ({o['E']}) | ×{r:.2f}±{sg:.2f} | {chi:.1f} / {len(ps)-1} |")
L("")
A48_=None
keyrow("beam width","bw32",B32,B16,"bw16 pooled","helps, 1.3–1.5× effort")
keyrow("beam width","bw64 (oracle)",curve(base(bw=64)),B16,"bw16 pooled","helps most at high SNR, ~2× effort below 4 dB")
keyrow("iteration budget","max_it 32",curve(base(mi=32)),B16,"bw16 max1000","same FER ≤3 dB, 1.1–1.2× worse ≥3.5 dB, much cheaper")
keyrow("target_converged","tc 6 (pooled 3 runs)",curve(base(tc=6)),B16,"bw16 tc1","≤10% gain (only at 4 dB, 3σ), 7–130× effort")
keyrow("keep-alive","R=10 rounds",curve(sel(src='diversity',tag='ka_rounds10_clamp30')),B16,"bw16 tc1 (other runs)","within ~10% of tc1; 2–35× effort from 3 dB on")
keyrow("clamp","1e6 vs 30 (tc6)",curve(sel(src='diversity',tag='sc_channel_llr_clamp1e+06_tc6')),curve(sel(src='diversity',tag='sc_channel_llr_clamp30_tc6')),"clamp 30 tc6, same job","no gain; worse at 4 dB")
keyrow("score (split_time)","total_llr (tc6)",curve(sel(src='diversity',tag='sc_total_llr_clamp30_tc6')),curve(sel(src='diversity',tag='sc_channel_llr_clamp30_tc6')),"channel_llr tc6, same job","much worse")
keyrow("prune timing","after_chunk, channel_llr, bw16",curve(base(prune_timing='after_chunk',score='channel_llr')),curve(sel(src='oracle',beam_width=16)),"oracle bw16 split_time","1.1–1.5× better, 1.1–1.5× effort")
keyrow("prune timing + score","after_chunk, unsat_checks, bw16",curve(base(prune_timing='after_chunk',score='unsat_checks')),curve(sel(src='oracle',beam_width=16)),"oracle bw16 split_time","**2.4–3.2× better at 0.2–0.5× effort**")
keyrow("prune timing + score","after_chunk, unsat_checks, bw16",curve(base(prune_timing='after_chunk',score='unsat_checks')),B16,"bw16 pooled (6 runs)","**2.5–3.1× better** vs pooled")
keyrow("prune timing + score","after_chunk, unsat_checks, bw64",curve(base(bw=64,prune_timing='after_chunk',score='unsat_checks')),curve(sel(src='oracle',beam_width=64)),"oracle bw64 split_time","**1.9–2.4× better at 0.1–0.5× effort**")
keyrow("quad split","stk2, bw16 tc1",curve(sel(src='phase3',tag='quad_bw16_stk2_tc1')),curve(sel(src='phase3',tag='quad_bw16_stk1_tc1')),"stk1, same job","worse (1.8–2.9×) at ~2× effort")
keyrow("num_ad_blocks","nb 1 (bw32)",curve(sel(src='phase3',tag='numblocks_1')),B32,"nb 2 bw32 pooled","slightly better (0.86–0.91×)")
keyrow("num_ad_blocks","nb 10 (bw32)",curve(sel(src='phase3',tag='numblocks_10')),B32,"nb 2 bw32 pooled","flat to 1.1× worse")
keyrow("IR VNs","plain H (no IR VNs), bw16",curve(sel(src='noir',pcm='H')),curve(sel(src='noir',tag='Hext_beam_bw16')),"H_ext bw16, same job","plain H better (0.69–0.86×), less effort")
keyrow("split percentile","q = 0.05 (5G)",from_q0(d['points'][0]['code'],0.05),from_q0(d['points'][0]['code'],0.0),"q = 0, same job","tie; q up to 0.2 ties on 5G, 1.2–1.4× worse on CCSDS")
for _pcm,_pl in (("H","plain H"),("Hext","H_ext")):
    _b=br(f"{_pcm}_bw16_std_minllr_all"); _bn=f"{_pl} std_minllr_all, same job"
    keyrow("split rule (beam_rules)",f"max_unsat, split_time ({_pl})",br(f"{_pcm}_bw16_std_maxunsat_all"),_b,_bn,"0.49–0.68× FER at 0.4–0.7× effort")
    keyrow("split rule × pruning (beam_rules)",f"after_chunk + unsat_checks, min |L| ({_pl})",br(f"{_pcm}_bw16_acu_minllr_all"),_b,_bn,"0.34–0.48× FER at 0.1–0.7× effort")
    keyrow("split rule × pruning (beam_rules)",f"after_chunk + unsat_checks + max_unsat ({_pl})",br(f"{_pcm}_bw16_acu_maxunsat_all"),_b,_bn,"**best bw16 beam: 0.19–0.27× FER at 0.1–0.6× effort**")
keyrow("split mask (beam_rules)","no state VNs, acu + max_unsat (H_ext)",br("Hext_bw16_acu_maxunsat_noState"),br("Hext_bw16_acu_maxunsat_all"),"acu + max_unsat, all VNs","worse (1.5–1.7×); state VNs must stay eligible")
keyrow("IR first (beam_rules)","IR first + 20 initial it, acu + max_unsat (H_ext)",br("Hext_bw16_acu_maxunsat_irFirst_init20"),br("Hext_bw16_acu_maxunsat_all"),"acu + max_unsat, all VNs","much worse (2.3–2.6×)")
keyrow("first_prune_width (beam_rules)","64, acu min |L| (H_ext)",br("Hext_bw16_acu_minllr_all_fpw64"),br("Hext_bw16_acu_minllr_all"),"acu min |L|, fpw 16","0.73–0.82× at about equal effort")
L("## Key table")
L("")
L("FER ratio (variant / baseline) ± 1 sigma, and effort ratio, at 3.0 / 3.5 / 4.0 dB. 5G code, H_ext nb 2 unless stated. Full tables in section 2. The beam_rules rows (section 2.13) are against the std_minllr_all row of the same PCM in the same job.")
L("")
L("| Dimension | Variant | Baseline | 3.0 dB | 3.5 dB | 4.0 dB | Verdict |")
L("|---|---|---|---|---|---|---|")
for r in KEYROWS: L(r)
L("")
L("Against aSCED-48 (own simulator; section 3): the best beam point, after_chunk + unsat_checks at bw 64, is 0.77× / 0.91× / 1.19× / 1.83× aSCED-48 at 2.5 / 3.0 / 3.5 / 4.0 dB with 1–12% of its effort (oracle outcome counts: its errors are still dominated by the correct path being pruned, 108–231 of 257–360 per point); the default bw 16 is 3.4–8.3× above aSCED-48 at 3.0–4.0 dB; the best EC decoder is 0.13–0.22× aSCED-48 at 3.0–4.5 dB. "
  "Since RESULTS/beam_rules, the best bw16 beam is after_chunk + unsat_checks with the max_unsat split rule on all VNs (section 2.13); its comparison with aSCED-48 is at the end of section 3.")
L("")

# --------------------------------------------------------------- dimensions
L("## 2. Dimensions that were varied")
L("")
L("### 2.1 Beam width")
L("")
L("Held fixed: defaults (tc 1, max_it 1000, split_time, channel_llr, clamp 30, stk 1). Rows: waterfall beam{16,32,48}_generous (2.0–4.0), phase3 quad_bw{16,32}_stk1_tc1 and mpg_beam16_max1000_tc1 (2.0–4.0), numblocks_2 (bw32), oracle bw16/bw64 rows 1–8 (2.5–4.0), noir Hext_beam_bw16 rows 13–16 (3.0–4.5), split_pct beam q0 rows 1, 8.")
L("")
compare("bw 32 / 48 / 64 vs bw 16 (split_time, channel_llr)", [("bw32 (pooled, 3 runs)",B32),("bw48 (waterfall)",curve(base(bw=48))),("bw64 (oracle)",curve(base(bw=64)))], B16, "bw16 pooled (6 runs)",
        note="bw48 is from the epoch-A waterfall only (no effort instrumented).")
for pol,lab in (("channel_llr","after_chunk channel_llr"),("total_llr","after_chunk total_llr"),("unsat_checks","after_chunk unsat_checks")):
    compare(f"bw 64 vs bw 16 within {lab} (RESULTS/oracle_prune_timing, same run)", [("bw64",curve(base(bw=64,prune_timing='after_chunk',score=pol)))], curve(base(prune_timing='after_chunk',score=pol)), f"bw16 {lab}")
compare("bw 32 vs bw 16 at target_converged 6 (phase3 quad, same run)", [("bw32 tc6",curve(sel(src='phase3',tag='quad_bw32_stk1_tc6')))], curve(base(tc=6)), "bw16 tc6 pooled (phase3 mpg+quad, diversity sc_channel_llr_clamp30_tc6)")
compare("bw 32 vs bw 16 at split_top_k 2 (phase3 quad)", [("bw32 stk2 tc1",curve(sel(src='phase3',tag='quad_bw32_stk2_tc1')))],
        curve(sel(src='phase3',tag='quad_bw16_stk2_tc1')), "bw16 stk2 tc1 (same job)")
compare("bw 32 vs bw 16 at split_top_k 2, tc 6 (phase3 quad)", [("bw32 stk2 tc6",curve(sel(src='phase3',tag='quad_bw32_stk2_tc6')))],
        curve(sel(src='phase3',tag='quad_bw16_stk2_tc6')), "bw16 stk2 tc6 (same job)")
L("Text-only (no files, ~1000 trials, far below 200 FE; `text_only_diagnostics`): tc 6, bw 16/64/256 at 3.0 dB = 1.29e-2 / 6.95e-3 / 3.70e-3, at 4.0 dB = 3.33e-4 / 1.45e-4 / 5.67e-5; effort ~7.7× for 16× beam width.")
L("")
L("### 2.2 Iteration budget (max_iterations 32 vs 1000)")
L("")
L("Held fixed: defaults. Rows: waterfall beam{16,32,48}_capped32 vs _generous (2.0–4.0, lib 4636e7b, 8 threads); phase3 mpg_beam16_max32_tc{1,6} rows 51–55, 66–70 vs max1000 rows 56–60, 71–75.")
L("")
compare("max_it 32 vs 1000, bw16 tc1", [("bw16 max32 (pooled waterfall + phase3)",curve(base(mi=32)))], B16, "bw16 max1000 pooled")
compare("max_it 32 vs 1000, bw32", [("bw32 max32 (waterfall)",curve(base(bw=32,mi=32)))], B32, "bw32 max1000 pooled")
compare("max_it 32 vs 1000, bw48 (waterfall, same run)", [("bw48 max32",curve(base(bw=48,mi=32)))], curve(base(bw=48)), "bw48 max1000 (waterfall)")
compare("max_it 32 vs 1000, bw16 tc6 (phase3)", [("bw16 max32 tc6",curve(base(tc=6,mi=32)))], curve(base(tc=6)), "bw16 max1000 tc6 pooled")

L("### 2.3 target_converged")
L("")
L("Held fixed: defaults; the stopping rule stops when tc paths have frozen and returns the lowest-score frozen path (ranking added in 4aa5770; all tc>1 runs are on 95a687a or later). Rows: phase3 mpg_beam16_max{32,1000}_tc6, quad_bw{16,32}_stk{1,2}_tc6; diversity sc_channel_llr_clamp30_tc6 rows 1–5.")
L("")
compare("tc 6 vs tc 1, bw16 max1000", [("tc6 phase3 mpg (95a687a)",curve(sel(src='phase3',tag='mpg_beam16_max1000_tc6'))),("tc6 phase3 quad (95a687a)",curve(sel(src='phase3',tag='quad_bw16_stk1_tc6'))),("tc6 diversity clamp30 (719d4fb)",curve(sel(src='diversity',tag='sc_channel_llr_clamp30_tc6')))], B16, "bw16 tc1 pooled")
compare("tc 6 vs tc 1, bw32 (phase3 quad)", [("bw32 tc6",curve(sel(src='phase3',tag='quad_bw32_stk1_tc6')))], B32, "bw32 tc1 pooled")
compare("tc 6 vs tc 1, bw16 max32 (phase3 mpg)", [("max32 tc6",curve(sel(src='phase3',tag='mpg_beam16_max32_tc6')))], curve(base(mi=32)), "bw16 max32 tc1 pooled")
compare("tc 6 vs tc 1 at split_top_k 2 (phase3 quad)", [("bw16 stk2 tc6",curve(sel(src='phase3',tag='quad_bw16_stk2_tc6')))], curve(sel(src='phase3',tag='quad_bw16_stk2_tc1')), "bw16 stk2 tc1")
compare("tc 6 vs tc 1, bw32 stk2 (phase3 quad)", [("bw32 stk2 tc6",curve(sel(src='phase3',tag='quad_bw32_stk2_tc6')))], curve(sel(src='phase3',tag='quad_bw32_stk2_tc1')), "bw32 stk2 tc1")

L("### 2.4 Keep-alive after convergence (max_split_rounds)")
L("")
L("Held fixed: bw16, channel_llr, split_time, max_it 1000 (target_converged is ignored in this mode). Rows: diversity 21–55 (ka_rounds{3,5,10,20,40}_clamp30, ka_rounds{5,20}_clamp1e+06), 2.0–4.0 dB, lib 719d4fb. "
  "No keep-alive-off control was run in the same job; the bw16 tc1 baseline comes from other runs (pooled, 4636e7b…55185f3).")
L("")
compare("keep-alive rounds R vs bw16 tc1 (no keep-alive)", [(f"ka R={r} clamp30",curve(sel(src='diversity',tag=f'ka_rounds{r}_clamp30'))) for r in (3,5,10,20,40)], B16, "bw16 tc1 pooled")
compare("keep-alive R=10 vs bw16 tc6", [("ka R=10 clamp30",curve(sel(src='diversity',tag='ka_rounds10_clamp30')))], curve(base(tc=6)), "bw16 tc6 pooled")

L("### 2.5 Clamp strength (clamp_llr 30 vs 1e6 'hard')")
L("")
L("Held fixed: bw16, max_it 1000, split_time; all in RESULTS/diversity (same job 575488, lib 719d4fb), 2.0–4.0 dB. Note: 1e6 is not a truly hard clamp under min-sum (scale invariance; 9.2% of clamps still overridden).")
L("")
compare("clamp 1e6 vs 30, tc6 channel_llr", [("clamp 1e6",curve(sel(src='diversity',tag='sc_channel_llr_clamp1e+06_tc6')))], curve(sel(src='diversity',tag='sc_channel_llr_clamp30_tc6')), "clamp 30 tc6 channel_llr (same job)")
compare("clamp 1e6 vs 30, tc6 total_llr", [("clamp 1e6",curve(sel(src='diversity',tag='sc_total_llr_clamp1e+06_tc6')))], curve(sel(src='diversity',tag='sc_total_llr_clamp30_tc6')), "clamp 30 tc6 total_llr (same job)")
compare("clamp 1e6 vs 30, keep-alive R=5", [("clamp 1e6",curve(sel(src='diversity',tag='ka_rounds5_clamp1e+06')))], curve(sel(src='diversity',tag='ka_rounds5_clamp30')), "ka R=5 clamp 30 (same job)")
compare("clamp 1e6 vs 30, keep-alive R=20", [("clamp 1e6",curve(sel(src='diversity',tag='ka_rounds20_clamp1e+06')))], curve(sel(src='diversity',tag='ka_rounds20_clamp30')), "ka R=20 clamp 30 (same job)")

L("### 2.6 Score policy")
L("")
L("split_time (score right after the split, before any BP on the new clamp): diversity rows 1–20, tc6, bw16, lib 719d4fb (after the total_llr lineage fix). "
  "after_chunk (children iterate one chunk, then re-score and prune): oracle_prune_timing rows 1–24, tc1, bw16/64, lib 97a2dd8.")
L("")
compare("total_llr vs channel_llr, split_time, tc6, clamp 30 (same job)", [("total_llr",curve(sel(src='diversity',tag='sc_total_llr_clamp30_tc6')))], curve(sel(src='diversity',tag='sc_channel_llr_clamp30_tc6')), "channel_llr tc6 clamp 30")
compare("total_llr vs channel_llr, split_time, tc6, clamp 1e6 (same job)", [("total_llr",curve(sel(src='diversity',tag='sc_total_llr_clamp1e+06_tc6')))], curve(sel(src='diversity',tag='sc_channel_llr_clamp1e+06_tc6')), "channel_llr tc6 clamp 1e6")
for bw in (16,64):
    compare(f"after_chunk score policies, bw{bw} (same job)", [("total_llr",curve(base(bw=bw,prune_timing='after_chunk',score='total_llr'))),("unsat_checks",curve(base(bw=bw,prune_timing='after_chunk',score='unsat_checks')))],
            curve(base(bw=bw,prune_timing='after_chunk',score='channel_llr')), f"after_chunk channel_llr bw{bw}")

L("### 2.7 Prune timing (after_chunk vs split_time)")
L("")
L("Rows: oracle_prune_timing 1–24 (after_chunk; lib 97a2dd8, SLURM 575781, 2026-11-19 23:49) vs oracle 1–8 (split_time; lib 5e84be4, SLURM 575652, 22:20). "
  "**Comparability check (the example in the brief):** both use `sweeps/oracle_task_runner.py` `make_config` unchanged (5G H_ext nb 2, 110×176, MSA 0.75, 5 it/round, max_it 1000, warm start, clamp 30, tc 1, oracle_trace on, `Simulation_Env(66, 176, \"all\")`, 200-FE target, 20M cap, 32 threads). "
  "Same code and same PCM; the lib differs by exactly one commit (97a2dd8 adds after_chunk + unsat_checks; split_time is documented bit-identical). "
  "The only caveat is that the split_time run itself is the low outlier at 3.5 dB (section 1), so the same-run ratio overstates the gain by ~15% there; ratios against the pooled baseline are given too. "
  "Also note after_chunk runs up to 2× beam_width paths per chunk, so bw16 after_chunk is closer in work per round to bw32 split_time; the effort column shows what it actually cost.")
L("")
for bw in (16,64):
    sr=curve(sel(src='oracle',beam_width=bw))
    compare(f"after_chunk vs split_time, bw{bw}, vs same-day oracle run", [(f"after_chunk {s}",curve(base(bw=bw,prune_timing='after_chunk',score=s))) for s in ('channel_llr','total_llr','unsat_checks')], sr, f"RESULTS/oracle bw{bw} split_time channel_llr")
compare("after_chunk bw16 vs pooled split_time bw16 / bw32", [("after_chunk unsat bw16",curve(base(prune_timing='after_chunk',score='unsat_checks'))),("after_chunk channel_llr bw16",curve(base(prune_timing='after_chunk',score='channel_llr')))], B16, "bw16 split_time pooled (6 runs)")
compare("after_chunk unsat bw16 vs split_time bw32 (similar per-round path count)", [("after_chunk unsat bw16",curve(base(prune_timing='after_chunk',score='unsat_checks')))], B32, "bw32 split_time pooled")

L("### 2.8 Quad split (split_top_k 2)")
L("")
L("Rows: phase3 81–120 (quad_bw{16,32}_stk{1,2}_tc{1,6}), num_ad_blocks 2, max_it 1000, lib 95a687a, 2.0–4.0 dB. Same job for each pair.")
L("")
for bw in (16,32):
    for tc in (1,6):
        compare(f"stk2 vs stk1, bw{bw} tc{tc}", [("stk2",curve(sel(src='phase3',tag=f'quad_bw{bw}_stk2_tc{tc}')))], curve(sel(src='phase3',tag=f'quad_bw{bw}_stk1_tc{tc}')), f"stk1 bw{bw} tc{tc} (same job)")

L("### 2.9 Number of IR-VN blocks (num_ad_blocks)")
L("")
L("Rows: phase3 1–50 (numblocks_1 … numblocks_10), bw32, tc1, max_it 1000, stk1. n_ext = 154 + 11·nb, transmitted n = 132 always (IR VNs are punctured). "
  "Each nb is a different decoder PCM, hence its own `comparable_group`. **Lib caveat:** nb 1–6, 10 (2.5–4.0 dB) ran on 95a687a (2026-11-09); nb 7–9 crashed there and were rerun with nb 10 @ 2.0 dB on a2c7aec (2026-11-13), after the GF2 slice heap-overflow fix. Section 1 shows no lib effect on the default config.")
L("")
compare("nb vs nb 2 (bw32)", [(f"nb {nb}",curve(sel(src='phase3',tag=f'numblocks_{nb}'))) for nb in (1,3,4,5,6,7,8,9,10)], B32, "nb 2 bw32 pooled (numblocks_2, quad_bw32_stk1_tc1, waterfall beam32_generous)")

L("### 2.10 IR VNs at all: plain H (88×154) vs H_ext (110×176)")
L("")
L("Rows: noir 9–12 (H) vs 13–16 (H_ext), same job 589072, lib 03f759c, bw16 defaults, 300-FE target. On H, `eligible_vns` = all 154 VNs incl. the 22 punctured state VNs; frame error over all 154 positions.")
L("")
compare("H vs H_ext, bw16 (same job)", [("plain H",curve(sel(src='noir',pcm='H')))], curve(sel(src='noir',tag='Hext_beam_bw16')), "H_ext bw16 (noir, same job)")
compare("H vs H_ext, bw16 (pooled H_ext)", [("plain H",curve(sel(src='noir',pcm='H')))], B16, "H_ext bw16 pooled")

L("### 2.11 Split percentile q (split_policy abs_llr_percentile)")
L("")
L("Rows: split_pct 1–14 (5G H_ext bw16, 3.5 / 4.0 dB), 29–35 (CCSDS(256,128) bw16 MSA 0.75, 3.5 dB), 43–49 (CCSDS(128,64) bw16 MSA 0.75, 4.0 dB); lib 55185f3, SLURM 589092, 300-FE target. Baseline q = 0 from the same job (bit-identical to min_abs_llr).")
L("")
from_q=lambda code,q: curve([p for p in P if p['source_dir'].split('/')[1]=='split_pct' and p['code']==code and (p['split_percentile'] or 0)==q])
for code in sorted(set(p['code'] for p in P if p['source_dir'].split('/')[1]=='split_pct')):
    compare(f"q vs q=0, {code}", [(f"q={q:g}",from_q(code,q)) for q in (0.01,0.02,0.05,0.075,0.1,0.2)], from_q(code,0.0), "q=0 (same job)")

L("### 2.13 Split rules, split masks, initial BP and first-prune width (RESULTS/beam_rules)")
L("")
L("Rows: beam_rules 1–88 (job 593156, lib feature/beam-split-rules @5bfd6e1, .venv-bsr, runner sweeps/beamrules_task_runner.py on the noir beam_bw16 decoder), bw16, tc1, max_it 1000, clamp 30, 3.0 / 3.5 / 4.0 / 4.5 dB, 300-FE target. "
  "std = split_time + channel_llr; acu = after_chunk + unsat_checks. minllr = split on min |L|; maxunsat = split on the VN in the most unsatisfied checks (ties to smaller |L|). "
  "Masks: all; normal = normal VNs only (H); noState = normal + IR VNs (H_ext); irFirst = noState with IR VNs split first. init20 = 20 BP iterations before the first split (default 5); fpw64 = first prune at width 64 (default 16). "
  "Baseline: the std_minllr_all row of the same PCM, same job. forbidden_splits = 0 in every row.")
L("")
for _pcm,_pl in (("H","plain H (88×154)"),("Hext","H_ext (110×176)")):
    _b=br(f"{_pcm}_bw16_std_minllr_all")
    compare(f"Split rule × pruning, all VNs, {_pl}", [(t,br(f"{_pcm}_bw16_{t}")) for t in ("std_maxunsat_all","acu_minllr_all","acu_maxunsat_all")], _b, f"{_pcm} std_minllr_all (same job)")
    _m="normal" if _pcm=="H" else "noState"
    for c in ("std_minllr","std_maxunsat","acu_minllr","acu_maxunsat"):
        compare(f"Split mask {_m} vs all under {c}, {_pl}", [(f"{c}_{_m}",br(f"{_pcm}_bw16_{c}_{_m}"))], br(f"{_pcm}_bw16_{c}_all"), f"{_pcm} {c}_all (same job)")
    compare(f"Initial BP / first-prune width under acu min |L|, {_pl}", [(t,br(f"{_pcm}_bw16_{t}")) for t in ("acu_minllr_all_init20","acu_minllr_all_fpw64")], br(f"{_pcm}_bw16_acu_minllr_all"), f"{_pcm} acu_minllr_all (same job)")
compare("IR first (+ 20 initial iterations), H_ext acu", [(t,br(f"Hext_bw16_{t}")) for t in ("acu_minllr_irFirst_init20","acu_maxunsat_irFirst_init20","acu_minllr_all_init20","acu_minllr_noState","acu_maxunsat_noState","acu_minllr_all","acu_maxunsat_all")], br("Hext_bw16_std_minllr_all"), "Hext std_minllr_all (same job)")
compare("IR first vs no-state mask (same rule), H_ext acu", [("acu_minllr_irFirst_init20",br("Hext_bw16_acu_minllr_irFirst_init20"))], br("Hext_bw16_acu_minllr_noState"), "Hext acu_minllr_noState")
compare("IR first vs no-state mask (max_unsat), H_ext acu", [("acu_maxunsat_irFirst_init20",br("Hext_bw16_acu_maxunsat_irFirst_init20"))], br("Hext_bw16_acu_maxunsat_noState"), "Hext acu_maxunsat_noState")
compare("plain H vs H_ext under acu + max_unsat, all VNs (cross PCM)", [("H acu_maxunsat_all",br("H_bw16_acu_maxunsat_all"))], br("Hext_bw16_acu_maxunsat_all"), "Hext acu_maxunsat_all (same job)")
L("Split share by VN type (normal / state / IR) at 3.5 dB, all split events on all paths over all frames (`split_share_by_vn_type`):")
L("")
L("| Row | normal | state | IR | FER at 3.5 dB |")
L("|---|---|---|---|---|")
for _t in sorted({p['tag'] for p in P if '/beam_rules/' in p['source_dir']}):
    _p=[p for p in P if p['tag']==_t and p['snr']==3.5 and '/beam_rules/' in p['source_dir']][0]; _sh=_p['split_share_by_vn_type']
    L(f"| {_t} | {_sh['normal']:.2f} | {_sh['state']:.2f} | {_sh['ir']:.2f} | {_p['fer']:.3g} |")
L("")
L("### 2.12 Cold restart (warm_start false)")
L("")
L("Only a text-only diagnostic (2026-11-13, branch diag/target-converged-check @a2c7aec, tc 6, bw 16, ~4000 trials): '16–58× worse FER' than warm start. No result files; no FER numbers were recorded. Not in `points`.")
L("")

# --------------------------------------------------------------- vs references
L("## 3. Beam variants against the references")
L("")
def refcurve(kind,code,pcm=None,label=None):
    by=defaultdict(list)
    for r in R:
        if r['kind']==kind and r['code']==code and (pcm is None or r['pcm']==pcm) and (label is None or r['label']==label): by[r['snr']].append(r)
    c={}
    for s,l in by.items():
        E=sum(r['errors'] for r in l); T=sum(r['trials'] for r in l)
        eff=sum(r['effort']*r['trials'] for r in l if r['effort'] is not None)/T if all(r['effort'] is not None for r in l) else None
        c[s]=dict(fer=E/T,E=E,T=T,eff=eff)
    return c
code5=d['points'][0]['code']
A48=refcurve('aSCED-48',code5)
L("aSCED-48 (own simulator, fixed_sequential mpg16 tc6) pooled over phase3 rows 76–80, fallback rows 23–25 and cross_test shards; EC = best EC (R8 + gate + normal-only + degree norm) on H_ext, oracle_ec_combo 14–16 + noir 18.")
L("")
compare("Best beam variants vs aSCED-48", [
    ("bw16 default (pooled)",B16),("bw32 default (pooled)",B32),("bw64 split_time (oracle)",curve(base(bw=64))),
    ("after_chunk unsat bw16",curve(base(prune_timing='after_chunk',score='unsat_checks'))),
    ("after_chunk unsat bw64",curve(base(bw=64,prune_timing='after_chunk',score='unsat_checks'))),
    ("plain H bw16 (noir)",curve(sel(src='noir',pcm='H'))),
    ("EC best (reference)",refcurve('EC R8+gate',code5,label='EC R8 + gate(>8 it) + normal-only + degree norm a0.5 extr (best EC)'))], A48, "aSCED-48 own simulator (pooled)")
compare("Best split-rule beam (RESULTS/beam_rules) vs aSCED-48", [
    ("H_ext acu + max_unsat, all VNs, bw16",br("Hext_bw16_acu_maxunsat_all")),("plain H acu + max_unsat, all VNs, bw16",br("H_bw16_acu_maxunsat_all")),
    ("H_ext std_minllr_all (beam_rules)",br("Hext_bw16_std_minllr_all"))], A48, "aSCED-48 own simulator (pooled)")
for code in ("CCSDS(256,128)","CCSDS(128,64)"):
    bc=from_q(code,0.0)
    L(f"**{code}** beam bw16 MSA (split_pct q=0): " + "; ".join(f"{s:g} dB {fmt(v['fer'])} ({v['E']} FE, eff {fmt(v['eff'])})" for s,v in sorted(bc.items())) + ". References at the same SNR: " +
      "; ".join(f"{r['label']}: {fmt(r['fer'])}" for r in R if r['code']==code and r['snr'] in bc and r['kind']!='ML') + ".")
    L("")

# --------------------------------------------------------------- never swept
L("## 4. Beam-decoder options never swept (as of this inventory)")
L("")
for s in [
 "`iters_per_round` (always 5) — the chunk length between splits; also the after_chunk scoring horizon.",
 "`warm_start` = false at ≥200 FE (only the text-only cold-restart diagnostic).",
 "`eligible_vns` restriction: now swept through `split_allowed` / `split_priority` in RESULTS/beam_rules (normal only, no state VNs, IR first); IR-only splitting and masks at bw ≠ 16 were never run at 200 FE (IR-only only in a 100k-frame smoke run).",
 "`split_top_k` > 2 (lib allows up to 8); stk 2 combined with after_chunk, unsat_checks, keep-alive or bw 64.",
 "`score_policy` unsat_checks with split_time; unsat_checks / after_chunk with tc > 1; after_chunk at bw 32 or ≥ 128; total_llr with keep-alive.",
 "after_chunk with keep-alive (rejected by the lib) — not testable without a lib change.",
 "`clamp_llr` values other than 30 and 1e6; truly hard clamps (needs a decoder change).",
 "`max_iterations` other than 32 and 1000; target_converged other than 1 and 6; keep-alive at bw ≠ 16.",
 "beam width > 64 at ≥ 200 FE (bw 256 only in the text-only diagnostic); bw 48 only in the epoch-A waterfall (no effort).",
 "BP variant inside beam search: SPA (CCSDS beam rows used MSA only), other `norm_factor`, layered scheduling (not supported by the beam decoder).",
 "Beam search on plain H at any width but 16 (beam_rules ran plain H with several split rules, all at bw16); beam on H_ext with `block_offset` ≠ 0.",
 "`max_unsat_ratio` split policy (smoke only); max_unsat with first_prune_width or beam_initial_iters ≠ default; split-rule options under split_top_k 2, tc > 1 or keep-alive; any split-rule option on CCSDS.",
 "CCSDS beam curves over SNR (one SNR per code only: 3.5 dB for (256,128), 4.0 dB for (128,64)); beam points at 4.5 dB exist only for noir bw16 (H, H_ext) and RESULTS/beam_rules.",
 "`split_policy` other than min_abs_llr / abs_llr_percentile / max_unsat; the planned randomized split policy and hybrid warm/cold restart were never implemented.",
]:
    L(f"- {s}")
L("")
L("## 5. Files not attributed / not included")
L("")
L("Every beam `result.json` (and the 6 waterfall `run_result.json`) under `RESULTS/` was attributed to a manifest row and runner. Not included, by design or because they hold no beam FER:")
for s in [
 "`RESULTS/beam_search_ir_vn_waterfall/nmsa_fresh` — plain NMSA BP, used as a reference.",
 "`RESULTS/phase3/*mpg_sequential*` (10) and `RESULTS/fig_x_zc11_r4_seq_fixed_sequential_mpg16_n132/` — aSCED-48 fixed_sequential runs (references; the latter is the raw output of the phase3 sequential rows).",
 "`RESULTS/cross_test/collect` (EC R6 c16 + aSCED-48 shards; aSCED-48 used as reference), `cross_test/decode*` (npz replays, no FER file).",
 "`RESULTS/noir/0001–0008, 0017–0018`, `split_pct` EC rows 15–28, 36–42, 50–56, and all of alpha, irblocks, oracle_ec*, ccsds_*, ccsds128_ec*, fallback*, ec_keepexp_replay, ir_prior_replay, decim_calibration, split_pct_diag: explore-then-complete / fallback / diagnostics.",
 "Directories without result.json (unfinished or crashed, all EC or reference runs): 41 in irblocks (rows 10, 12, 14–20, 38–69; SLURM 592856/593105 still running or pending at inventory time), alpha_smoke/0001, ccsds_combo_probe 0001/0003/0007, ccsds_combo_smoke 0007; `ccsds128_asced31/snr*` use the Simulation_Env layout (stats.json) and are read as references.",
 "No beam-search FER files were found outside this worktree (searched /home/pj9034/aSCED/RESULTS and every other worktree's RESULTS for `average_beam_search_effort` / `beam_search` meta).",
 "Text-only numbers in `sweeps/build_plotting_style_data.py` (bw 16/64/256 tc6 diagnostic, keep-alive smoke, invalid pre-719d4fb total_llr) are kept separately under `text_only_diagnostics`, not as points.",
]:
    L(f"- {s}")
L("")
i0=lines.index("## Key table"); i1=lines.index("## 2. Dimensions that were varied")
block=lines[i0:i1]; rest=lines[:i0]+lines[i1:]
j=rest.index("## 0. Counts and provenance")
lines=rest[:j]+block+rest[j:]
open(WT+"/sweeps/plot_data/beam_inventory.md","w").write("\n".join(lines)+"\n")
print(len(lines))
