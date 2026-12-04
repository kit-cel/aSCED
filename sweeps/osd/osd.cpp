// Ordered statistics decoding (OSD-w, Fossorier-Lin 1995) Monte-Carlo for a binary linear code,
// BPSK over AWGN (bit 0 -> +1), all-zero codeword (linear code + symmetric channel + OSD's
// codeword-symmetric metric => error statistics are codeword independent).
//
// Exact OSD-w output = argmin over {c(z_MRB ^ e) : wt(e) <= w on the MRB} of the correlation
// discrepancy D(c) = sum_{i : c_i != z_i} |y_i|  (z = hard decision, MRB = most reliable basis).
// Exact speedups (do not change the OSD-w output):
//   * z is a codeword (H z = 0)  -> D(z) = 0 is the global minimum, OSD returns z (no elimination).
//   * per weight, patterns are enumerated over the MRB sorted by ascending reliability a_0<=a_1<=..;
//     a subtree is cut when (MRB part of D so far) + (smallest completion) >= best D: the MRB part
//     of D(c(z^e)) is exactly sum_{i in e} a_i and the parity part is >= 0, so nothing is lost.
//   * incremental re-encoding: diff(c, z) = diff0 ^ XOR_{i in e} row_i (bit packed, 3 x u64).
// Mode --genie (used for production; equivalence checked by --check on every frame):
//   best D is initialised with D(tx) (tx = all-zero). Then
//     OSD error  <=> (a candidate with D < D(tx) exists) or (tx not in the list: wt(z on MRB) > w)
//     ML-certain <=> a candidate with D < D(tx) exists (the ML decoder then also decides != tx).
//   This is exactly what plain OSD-w reports (plain: error <=> output != 0, ml-certain <=> output != 0
//   and D(out) < D(tx)), but it prunes far more.
//
//   osd --G G.txt --H H.txt --order 4 --snr 3.0 --target-errors 200 [--rate R] [--max-frames N]
//       [--threads T] [--seed S] [--mode plain|genie] [--check] [--out result.json]
//       [--dump N file]        dump first N frames (y, decoded codeword, flags) -- plain mode
//   osd --ml-test G.txt H.txt order snr frames   brute-force ML vs OSD on a small code (k<=20)
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <mutex>
#include <numeric>
#include <random>
#include <string>
#include <vector>
#include <omp.h>

#ifndef OSD_W
#define OSD_W 3
#endif
static const int W = OSD_W;  // 64*W code bits / info bits max (default 3 = 192; -DOSD_W=4 for n = 256)
typedef uint64_t u64;
struct BV { u64 w[W]; };
static inline void bv_zero(BV &a) { for (int i = 0; i < W; ++i) a.w[i] = 0; }
static inline void bv_xor(BV &a, const BV &b) { for (int i = 0; i < W; ++i) a.w[i] ^= b.w[i]; }
static inline bool bv_get(const BV &a, int j) { return (a.w[j >> 6] >> (j & 63)) & 1; }
static inline void bv_set(BV &a, int j) { a.w[j >> 6] |= (u64)1 << (j & 63); }
static inline bool bv_isz(const BV &a) { u64 o = 0; for (int i = 0; i < W; ++i) o |= a.w[i]; return o == 0; }
static inline bool bv_eq(const BV &a, const BV &b) { for (int i = 0; i < W; ++i) if (a.w[i] != b.w[i]) return false; return true; }

static std::vector<std::vector<int>> read_mat(const std::string &fn) {
    std::ifstream f(fn);
    if (!f) { fprintf(stderr, "cannot open %s\n", fn.c_str()); exit(1); }
    std::vector<std::vector<int>> M; std::string line;
    while (std::getline(f, line)) {
        std::vector<int> r; for (char c : line) if (c == '0' || c == '1') r.push_back(c - '0');
        if (!r.empty()) M.push_back(r);
    }
    return M;
}

struct Code {
    int k = 0, n = 0, mh = 0;
    std::vector<std::vector<int>> G, H;
    std::vector<BV> Gcol, Grow, Hrow;
    void load(const std::string &gf, const std::string &hf) {
        G = read_mat(gf); H = read_mat(hf);
        k = G.size(); n = G[0].size(); mh = H.size();
        if (n > 64 * W || k > 64 * W) { fprintf(stderr, "code too large\n"); exit(1); }
        Gcol.assign(n, BV()); Grow.assign(k, BV()); Hrow.assign(mh, BV());
        for (auto &b : Gcol) bv_zero(b);
        for (auto &b : Grow) bv_zero(b);
        for (auto &b : Hrow) bv_zero(b);
        for (int r = 0; r < k; ++r) for (int j = 0; j < n; ++j) if (G[r][j]) { bv_set(Gcol[j], r); bv_set(Grow[r], j); }
        for (int r = 0; r < mh; ++r) for (int j = 0; j < n; ++j) if (H[r][j]) bv_set(Hrow[r], j);
        for (int r = 0; r < k; ++r) for (int q = 0; q < mh; ++q) {  // G H^T = 0
            int p = 0; for (int i = 0; i < W; ++i) p ^= __builtin_popcountll(Grow[r].w[i] & Hrow[q].w[i]);
            if (p & 1) { fprintf(stderr, "G H^T != 0\n"); exit(1); }
        }
    }
    bool is_codeword(const BV &c) const {
        for (int r = 0; r < mh; ++r) {
            int p = 0; for (int i = 0; i < W; ++i) p ^= __builtin_popcountll(Hrow[r].w[i] & c.w[i]);
            if (p & 1) return false;
        }
        return true;
    }
};

enum Mode { PLAIN = 0, GENIE = 1, REF = 2 };  // REF: no pruning at all, no syndrome skip

struct Result {
    bool osd_error = false, ml_certain = false, skipped = false, out_valid = true;
    double D_out = 0, D_tx = 0;
    long patterns = 0;
    int z_mrb_weight = 0;
    BV out;  // decoded codeword (original coordinates); valid iff out_valid
};

struct Decoder {
    const Code &C; int order;
    std::vector<int> perm, piv; std::vector<double> rp, a, S; std::vector<BV> M;
    BV best_diff; double best = 0; long patterns = 0; bool prune = true;
    Decoder(const Code &c, int o) : C(c), order(o), perm(c.n), piv(c.k), rp(c.n), a(c.k), S(c.k + 1), M(c.k) {}

    inline double disc(const BV &d, double cutoff) const {
        double D = 0;
        for (int i = 0; i < W; ++i) {
            u64 x = d.w[i];
            while (x) { D += rp[(i << 6) + __builtin_ctzll(x)]; if (D >= cutoff) return D; x &= x - 1; }
        }
        return D;
    }
    // choose `left` more MRB positions with order index >= start (order index t <-> row k-1-t)
    void rec(int left, int start, double part, const BV &d) {
        const int k = C.k;
        for (int t = start; t <= k - left; ++t) {
            if (prune && part + (S[t + left] - S[t]) >= best) break;  // a ascending => later t no better
            BV dd = d; bv_xor(dd, M[k - 1 - t]);
            if (left == 1) {
                ++patterns;
                double D = disc(dd, prune ? best : 1e300);
                if (D < best) { best = D; best_diff = dd; }
            } else rec(left - 1, t + 1, part + a[t], dd);
        }
    }
    Result decode(const std::vector<double> &y, Mode mode) {
        const int n = C.n, k = C.k;
        Result R; prune = (mode != REF);
        BV z; bv_zero(z); double Dtx = 0;
        for (int i = 0; i < n; ++i) if (y[i] < 0) { bv_set(z, i); Dtx -= y[i]; }
        R.D_tx = Dtx;
        if (mode != REF && C.is_codeword(z)) {
            R.skipped = true; R.out = z; R.D_out = 0;
            R.osd_error = !bv_isz(z); R.ml_certain = R.osd_error;  // D(z)=0 < D(tx) when z != 0
            return R;
        }
        std::iota(perm.begin(), perm.end(), 0);
        std::sort(perm.begin(), perm.end(), [&](int i, int j) { return std::fabs(y[i]) > std::fabs(y[j]); });
        BV zp; bv_zero(zp);
        for (int p = 0; p < n; ++p) { rp[p] = std::fabs(y[perm[p]]); if (y[perm[p]] < 0) bv_set(zp, p); }
        for (int r = 0; r < k; ++r) bv_zero(M[r]);
        for (int p = 0; p < n; ++p) {
            const BV &col = C.Gcol[perm[p]];
            for (int i = 0; i < W; ++i) { u64 x = col.w[i]; while (x) { int b = __builtin_ctzll(x); M[(i << 6) + b].w[p >> 6] |= (u64)1 << (p & 63); x &= x - 1; } }
        }
        int r = 0;  // Gauss-Jordan with pivots in reliability order -> MRB
        for (int p = 0; p < n && r < k; ++p) {
            int s = -1; for (int i = r; i < k; ++i) if (bv_get(M[i], p)) { s = i; break; }
            if (s < 0) continue;
            std::swap(M[r], M[s]);
            for (int i = 0; i < k; ++i) if (i != r && bv_get(M[i], p)) bv_xor(M[i], M[r]);
            piv[r++] = p;
        }
        if (r != k) { fprintf(stderr, "rank deficiency %d\n", r); exit(2); }
        BV d0 = zp;  // diff(c0, z), c0 = re-encoding of z on the MRB
        for (int i = 0; i < k; ++i) if (bv_get(zp, piv[i])) { bv_xor(d0, M[i]); ++R.z_mrb_weight; }
        for (int t = 0; t < k; ++t) { a[t] = rp[piv[k - 1 - t]]; S[t + 1] = S[t] + a[t]; }
        // D(tx) recomputed with the same summation order disc() uses for the tx candidate (diff = zp),
        // so "candidate D < D(tx)" is not fooled by floating-point summation order.
        Dtx = disc(zp, 1e300); R.D_tx = Dtx;
        patterns = 1;
        double D0 = disc(d0, 1e300);
        if (mode == GENIE) { best = Dtx; best_diff = zp; if (D0 < best) { best = D0; best_diff = d0; } }
        else { best = D0; best_diff = d0; }
        for (int w = 1; w <= order && w <= k; ++w) rec(w, 0, 0.0, d0);
        R.patterns = patterns; R.D_out = best;
        BV cp = best_diff; bv_xor(cp, zp);  // codeword in permuted coordinates
        bv_zero(R.out);
        for (int p = 0; p < n; ++p) if (bv_get(cp, p)) bv_set(R.out, perm[p]);
        if (mode == GENIE) {
            bool better = best < Dtx;
            R.ml_certain = better;
            R.osd_error = better || R.z_mrb_weight > order;
            R.out_valid = better || R.z_mrb_weight <= order;  // else: OSD output is some (worse) cw != 0
        } else {
            R.osd_error = !bv_isz(R.out);
            R.ml_certain = R.osd_error && best < Dtx;
        }
        return R;
    }
};

static double now() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }

static void gen_frame(std::mt19937_64 &rng, std::normal_distribution<double> &nd, double sigma, std::vector<double> &y) {
    for (auto &v : y) v = 1.0 + sigma * nd(rng);
}

// brute-force ML over all 2^k codewords vs OSD-order (k small)
static int ml_test(const std::string &gf, const std::string &hf, int order, double snr, long frames) {
    Code C; C.load(gf, hf);
    double R = (double)C.k / C.n, sigma = std::sqrt(1.0 / (2.0 * R * std::pow(10.0, snr / 10.0)));
    const bool brute = C.k <= 20;  // otherwise only pruned-vs-unpruned and genie-vs-plain checks
    std::vector<BV> cws(brute ? (1L << C.k) : 1);
    bv_zero(cws[0]);
    for (long m = 0; brute && m < (1L << C.k); ++m) { bv_zero(cws[m]); for (int r = 0; r < C.k; ++r) if ((m >> r) & 1) bv_xor(cws[m], C.Grow[r]); }
    Decoder dec(C, order);
    std::mt19937_64 rng(12345); std::normal_distribution<double> nd(0, 1);
    std::vector<double> y(C.n);
    long agree = 0, ml_err = 0, osd_err = 0, ref_mismatch = 0, genie_mismatch = 0;
    for (long f = 0; f < frames; ++f) {
        gen_frame(rng, nd, sigma, y);
        double bestD = 1e300; long bm = 0;
        for (long m = 0; brute && m < (long)cws.size(); ++m) {
            double D = 0; for (int i = 0; i < C.n; ++i) if (bv_get(cws[m], i) != (y[i] < 0)) D += std::fabs(y[i]);
            if (D < bestD) { bestD = D; bm = m; }
        }
        Result Rp = dec.decode(y, PLAIN), Rr = dec.decode(y, REF), Rg = dec.decode(y, GENIE);
        if (brute && bv_eq(Rp.out, cws[bm])) ++agree;
        if (!brute) agree += C.is_codeword(Rp.out) && (!Rp.osd_error || Rp.ml_certain || Rp.D_out > Rp.D_tx);
        if (!bv_eq(Rp.out, Rr.out)) ++ref_mismatch;
        if (Rp.osd_error != Rg.osd_error || Rp.ml_certain != Rg.ml_certain) ++genie_mismatch;
        ml_err += (bm != 0); osd_err += Rp.osd_error;
    }
    printf("ml-test k=%d n=%d order=%d snr=%.2f frames=%ld: %s %ld/%ld, ML errors %ld, OSD errors %ld, "
           "pruned!=unpruned %ld, genie!=plain %ld\n", C.k, C.n, order, snr, frames,
           brute ? "OSD==bruteforce-ML" : "OSD output valid codeword & consistent", agree, frames, brute ? ml_err : -1L, osd_err,
           ref_mismatch, genie_mismatch);
    return 0;
}

int main(int argc, char **argv) {
    std::string gf, hf, out, dumpf; int order = 4; double snr = 3.0, rate = -1; long target = 200;
    long maxf = (long)1e15; int threads = 0; unsigned long long seed = 1; Mode mode = GENIE; bool check = false;
    long ndump = 0;
    for (int i = 1; i < argc; ++i) {
        std::string s = argv[i];
        auto nx = [&]() { if (i + 1 >= argc) { fprintf(stderr, "missing value for %s\n", s.c_str()); exit(1); } return std::string(argv[++i]); };
        if (s == "--ml-test") { std::string g = nx(), h = nx(); int o = std::stoi(nx()); double sn = std::stod(nx()); long fr = std::stol(nx()); return ml_test(g, h, o, sn, fr); }
        else if (s == "--G") gf = nx(); else if (s == "--H") hf = nx(); else if (s == "--order") order = std::stoi(nx());
        else if (s == "--snr") snr = std::stod(nx()); else if (s == "--rate") rate = std::stod(nx());
        else if (s == "--target-errors") target = std::stol(nx()); else if (s == "--max-frames") maxf = std::stol(nx());
        else if (s == "--threads") threads = std::stoi(nx()); else if (s == "--seed") seed = std::stoull(nx());
        else if (s == "--mode") { std::string m = nx(); mode = m == "plain" ? PLAIN : m == "genie" ? GENIE : m == "ref" ? REF : (fprintf(stderr, "bad mode\n"), exit(1), PLAIN); }
        else if (s == "--check") check = true; else if (s == "--out") out = nx();
        else if (s == "--dump") { ndump = std::stol(nx()); dumpf = nx(); }
        else { fprintf(stderr, "unknown arg %s\n", s.c_str()); return 1; }
    }
    Code C; C.load(gf, hf);
    if (rate < 0) rate = (double)C.k / C.n;
    // channel_code_lib2 Simulation_Env, SNR_type "Eb/N0": sigma = sqrt(1 / (2 r Eb/N0)), r = k / n_transmitted
    double sigma = std::sqrt(1.0 / (2.0 * rate * std::pow(10.0, snr / 10.0)));
    if (threads > 0) omp_set_num_threads(threads);
    int T = omp_get_max_threads();
    fprintf(stderr, "OSD-%d k=%d n=%d R=%.6f Eb/N0=%.3f dB sigma=%.6f threads=%d mode=%s check=%d\n", order, C.k, C.n,
            rate, snr, sigma, T, mode == GENIE ? "genie" : mode == PLAIN ? "plain" : "ref", (int)check);

    std::atomic<long> frames{0}, errors{0}, mlc{0}, nonml{0}, skips{0}, pats{0}, mismatches{0}, invalid{0}, dumped{0};
    std::atomic<bool> stop{false};
    std::mutex io;
    FILE *df = ndump > 0 ? fopen(dumpf.c_str(), "w") : nullptr;
    double t0 = now(), last_ck = t0;
    auto write_json = [&](bool final_) {
        if (out.empty()) return;
        long F = frames, E = errors, L = mlc;
        std::string tmp = out + ".tmp";
        FILE *f = fopen(tmp.c_str(), "w");
        fprintf(f, "{\n  \"decoder\": \"OSD-%d\",\n  \"order\": %d,\n  \"snr\": %.4f,\n  \"snr_type\": \"Eb/N0\",\n"
                   "  \"rate\": %.8f,\n  \"sigma\": %.8f,\n  \"k\": %d,\n  \"n_transmitted\": %d,\n"
                   "  \"codeword\": \"all-zero\",\n  \"mode\": \"%s\",\n  \"trials\": %ld,\n  \"errors\": %ld,\n"
                   "  \"fer\": %.6e,\n  \"ml_lower_bound_errors\": %ld,\n  \"ml_lower_bound_fer\": %.6e,\n"
                   "  \"non_ml_errors\": %ld,\n  \"hard_decision_codeword_skips\": %ld,\n"
                   "  \"avg_patterns_evaluated\": %.4f,\n  \"target_errors\": %ld,\n  \"threads\": %d,\n"
                   "  \"seed\": %llu,\n  \"wall_seconds\": %.2f,\n  \"core_seconds_per_frame\": %.4e,\n"
                   "  \"complete\": %s\n}\n",
                order, order, snr, rate, sigma, C.k, C.n, mode == GENIE ? "genie" : mode == PLAIN ? "plain" : "ref",
                F, E, F ? (double)E / F : 0.0, L, F ? (double)L / F : 0.0, (long)nonml, (long)skips,
                F ? (double)pats / F : 0.0, target, T, seed, now() - t0, F ? (now() - t0) * T / F : 0.0,
                final_ ? "true" : "false");
        fclose(f); rename(tmp.c_str(), out.c_str());
    };
#pragma omp parallel
    {
        int tid = omp_get_thread_num();
        std::mt19937_64 rng(seed * 1000003ULL + (unsigned long long)tid * 7919ULL + 17);
        std::normal_distribution<double> nd(0, 1);
        Decoder dec(C, order);
        std::vector<double> y(C.n);
        const long B = 100;
        while (!stop.load(std::memory_order_relaxed)) {
            long le = 0, ll = 0, ln = 0, ls = 0, lp = 0;
            for (long b = 0; b < B; ++b) {
                gen_frame(rng, nd, sigma, y);
                Result R = dec.decode(y, check ? PLAIN : mode);
                if (check) {
                    Result Rg = dec.decode(y, GENIE);
                    if (Rg.osd_error != R.osd_error || Rg.ml_certain != R.ml_certain) ++mismatches;
                    if (!C.is_codeword(R.out)) ++invalid;
                    if (R.osd_error && !R.ml_certain && R.D_out < R.D_tx) ++invalid;
                }
                le += R.osd_error; ll += R.ml_certain; ln += (R.osd_error && !R.ml_certain);
                ls += R.skipped; lp += R.patterns;
                if (df && dumped < ndump) {
                    std::lock_guard<std::mutex> g(io);
                    if (dumped < ndump) {
                        ++dumped;
                        fprintf(df, "%d %d %.10g %.10g ", (int)R.osd_error, (int)R.ml_certain, R.D_out, R.D_tx);
                        for (int i = 0; i < C.n; ++i) fputc('0' + bv_get(R.out, i), df);
                        for (int i = 0; i < C.n; ++i) fprintf(df, " %.10g", y[i]);
                        fputc('\n', df);
                    }
                }
            }
            frames += B; errors += le; mlc += ll; nonml += ln; skips += ls; pats += lp;
            if (errors >= target || frames >= maxf) stop = true;
            if (tid == 0 && now() - last_ck > 300) { last_ck = now(); std::lock_guard<std::mutex> g(io); write_json(false);
                fprintf(stderr, "[%.0fs] frames %ld errors %ld ml-lb %ld\n", now() - t0, (long)frames, (long)errors, (long)mlc); }
        }
    }
    if (df) fclose(df);
    write_json(true);
    long F = frames, E = errors;
    printf("OSD-%d Eb/N0=%.2f frames=%ld errors=%ld FER=%.4e ml_lb_errors=%ld ML-LB FER=%.4e non_ml=%ld skips=%ld "
           "avg_patterns=%.1f wall=%.1fs core_us/frame=%.2f", order, snr, F, E, (double)E / F, (long)mlc,
           (double)mlc / F, (long)nonml, (long)skips, (double)pats / F, now() - t0, (now() - t0) * T / F * 1e6);
    if (check) printf(" CHECK: genie-vs-plain mismatches=%ld invalid=%ld", (long)mismatches, (long)invalid);
    printf("\n");
    return (check && (mismatches || invalid)) ? 3 : 0;
}
