// Emulates Beam_Search_Decoder::prune_to_width (lib feature/isit-ablation): std::nth_element on idx = 0..n-1
// with comparator score[a] < score[b], keep idx[0..width-1]. Input (binary, little endian):
// int64 G; then per group: int64 n, int64 cons_pos, n doubles. Output: one uint8 per group (1 = consistent kept).
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <numeric>
#include <vector>
int main(int argc, char **argv) {
    FILE *in = std::fopen(argv[1], "rb"); FILE *out = std::fopen(argv[2], "wb");
    const size_t width = std::strtoul(argv[3], nullptr, 10);
    int64_t G; std::fread(&G, 8, 1, in);
    std::vector<double> s; std::vector<size_t> idx;
    for (int64_t g = 0; g < G; ++g) {
        int64_t n, c; std::fread(&n, 8, 1, in); std::fread(&c, 8, 1, in);
        s.resize(n); std::fread(s.data(), 8, n, in);
        uint8_t kept = 1;
        if ((size_t)n > width) {
            idx.resize(n); std::iota(idx.begin(), idx.end(), 0);
            std::nth_element(idx.begin(), idx.begin() + width, idx.end(),
                             [&](size_t a, size_t b) { return s[a] < s[b]; });
            idx.resize(width);
            kept = std::find(idx.begin(), idx.end(), (size_t)c) != idx.end();
        }
        std::fwrite(&kept, 1, 1, out);
    }
    std::fclose(in); std::fclose(out);
}
