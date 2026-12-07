// OSD-w on GIVEN frames (beam <-> aSCED-48 cross-test, RESULTS/beam_asced_cross/): reuses sweeps/osd/osd.cpp
// (Code, Decoder, exact pruned OSD, PLAIN mode = the exact OSD-w output) unchanged; only a new main().
//   bacross_osd --G G_tx.txt --H H_tx.txt --order 4 --in y.f64 --num N --out res.bin [--threads T]
// in : N x n float64, BPSK amplitudes RELATIVE to the transmitted codeword (y_i (1 - 2 c_i): the sent word
//      maps to all-zero; OSD's metric is codeword-symmetric), n = #columns of G (132 transmitted bits).
// out: per frame  float64 D_out, float64 D_tx, uint8 osd_error, uint8 ml_certain, uint8 out[n] (relative)
//      (plain mode: osd_error <=> output != sent; ml_certain <=> output != sent and D(out) < D(sent)).
#define main osd_main_unused
#include "osd/osd.cpp"
#undef main

int main(int argc, char **argv) {
    std::string gf, hf, inf, outf; int order = 4; long num = -1; int threads = 0;
    for (int i = 1; i < argc; ++i) {
        std::string s = argv[i];
        auto nx = [&]() { if (i + 1 >= argc) { fprintf(stderr, "missing value for %s\n", s.c_str()); exit(1); } return std::string(argv[++i]); };
        if (s == "--G") gf = nx(); else if (s == "--H") hf = nx(); else if (s == "--order") order = std::stoi(nx());
        else if (s == "--in") inf = nx(); else if (s == "--out") outf = nx(); else if (s == "--num") num = std::stol(nx());
        else if (s == "--threads") threads = std::stoi(nx());
        else { fprintf(stderr, "unknown arg %s\n", s.c_str()); return 1; }
    }
    Code C; C.load(gf, hf);
    if (threads > 0) omp_set_num_threads(threads);
    std::vector<double> Y((size_t)num * C.n);
    FILE *f = fopen(inf.c_str(), "rb");
    if (!f || fread(Y.data(), sizeof(double), Y.size(), f) != Y.size()) { fprintf(stderr, "bad input\n"); return 2; }
    fclose(f);
    const size_t rec = 2 * sizeof(double) + 2 + C.n;
    std::vector<unsigned char> O((size_t)num * rec);
#pragma omp parallel
    {
        Decoder dec(C, order);
        std::vector<double> y(C.n);
#pragma omp for schedule(dynamic, 1)
        for (long t = 0; t < num; ++t) {
            for (int i = 0; i < C.n; ++i) y[i] = Y[(size_t)t * C.n + i];
            Result R = dec.decode(y, PLAIN);
            unsigned char *p = &O[(size_t)t * rec];
            memcpy(p, &R.D_out, sizeof(double)); memcpy(p + 8, &R.D_tx, sizeof(double));
            p[16] = R.osd_error; p[17] = R.ml_certain;
            for (int i = 0; i < C.n; ++i) p[18 + i] = bv_get(R.out, i);
        }
    }
    FILE *g = fopen(outf.c_str(), "wb"); fwrite(O.data(), 1, O.size(), g); fclose(g);
    return 0;
}
