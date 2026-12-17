// v0.28 research only: independent re-check of the B+ plan bounds under Q7.
// B+ is NOT part of the dev base (1faf85a); nothing here is activated.
//
// Input: one map per line, 28 digits (region 0..6 of band 0..27), optionally
// followed by a number (ignored). A coalition controls whole bands (all three
// sections of a band). For a map, the signers of region r are the bands of r
// not controlled; the committee is blocked iff the Q7 rule fails:
//   sum(s) >= 19 && sum(max(0, s_(i) - 1), i = 1..5 of sorted s) >= 8.
// Output: for coalition sizes k = 8, 9, 10 the number of k-band coalitions
// that block every map of the first M maps, for M = 44 and M = all.
//
//   g++ -std=c++17 -O2 tools/v28/bplus_check.cpp -o /tmp/bplus_check
//   /tmp/bplus_check < research/v28/bplus/expanded.txt
#include <algorithm>
#include <array>
#include <cstdio>
#include <iostream>
#include <string>
#include <vector>

static bool q7_ok(const std::array<int, 7>& s) {
    int sum = 0;
    for (int x : s) sum += x;
    if (sum < 19) return false;
    std::array<int, 7> t = s;
    std::sort(t.begin(), t.end());
    int d = 0;
    for (int i = 0; i < 5; i++) d += std::max(0, t[i] - 1);
    return d >= 8;
}

int main() {
    std::vector<std::array<int, 28>> maps;
    std::string line;
    while (std::getline(std::cin, line)) {
        if (line.size() < 28) continue;
        std::array<int, 28> m{};
        std::array<int, 7> per{};
        for (int j = 0; j < 28; j++) { m[j] = line[j] - '0'; per.at(m[j])++; }
        for (int r = 0; r < 7; r++) if (per[r] != 4) { std::fprintf(stderr, "bad map\n"); return 2; }
        maps.push_back(m);
    }
    std::printf("maps %zu\n", maps.size());
    for (int k = 8; k <= 10; k++) {
        // enumerate k-subsets of 28 bands by combination indices
        std::array<int, 10> idx{};
        for (int i = 0; i < k; i++) idx[i] = i;
        long long total = 0, block44 = 0, blockall = 0, max44 = 0;
        while (true) {
            total++;
            int blocked = 0, blocked44 = 0;
            for (size_t mi = 0; mi < maps.size(); mi++) {
                std::array<int, 7> s = {4, 4, 4, 4, 4, 4, 4};
                for (int i = 0; i < k; i++) s[maps[mi][idx[i]]]--;
                bool b = !q7_ok(s);
                if (b) { blocked++; if (mi < 44) blocked44++; }
                else if (mi >= 44 && blocked44 < 44) break;  // cannot block all any more
            }
            if (blocked44 == 44) block44++;
            if (blocked44 > max44) max44 = blocked44;
            if (blocked == (int)maps.size()) blockall++;
            int i = k - 1;
            while (i >= 0 && idx[i] == 28 - k + i) i--;
            if (i < 0) break;
            idx[i]++;
            for (int j = i + 1; j < k; j++) idx[j] = idx[j - 1] + 1;
        }
        std::printf("k=%d coalitions=%lld block_all_first44=%lld max_blocked_of_first44=%lld block_all_%zu=%lld\n",
                    k, total, block44, max44, maps.size(), blockall);
    }
}
