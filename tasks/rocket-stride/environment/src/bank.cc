// Research memory target for the UNMODIFIED 4-hart RV64 ExampleRocketSystem.
// One external data bank per disjoint 1 MiB region, with an optional one-line
// lookahead, one serialized server per bank, FIFO response channel across banks.
// Immutable chains: prefetch events model resource use & latency, NOT values.
#include "VSoC.h"
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <fstream>
#include <vector>
#include <deque>
#include <array>
#include <algorithm>
#include <stdexcept>
using namespace std;
using u64 = uint64_t;
using u32 = uint32_t;
constexpr u32 RAM = 0x80000000u, IO = 0x10000000u, END = 0x10008000u, POOL = RAM + 0x100000;
static vector<uint8_t> mem(8 * 1024 * 1024, 0);
static array<uint16_t, 65536> lut;
static bool verbose = false;
static int done = 0, lat = 0, finished[4] = {};
static u64 result[4] = {};
static void check(bool ok, const char* msg) {
  if (!ok) throw runtime_error(msg);
}
static u64 read64(u32 a) {
  a &= ~7u;
  if (a == IO) return 0x01f0909300100093ULL;      // li ra,1; slli ra,ra,31
  if (a == IO + 8) return 0x0000001300008067ULL;  // jr ra; nop
  if (a >= IO && a < IO + 256) return 0x0000001300000013ULL;
  check(a - RAM < mem.size(), "read range");
  u64 v = 0;
  memcpy(&v, &mem[a - RAM], 8);
  return v;
}
static void write64(u32 a, u64 d, unsigned w, int t) {
  check(w == 255 && a >= END && a < END + 32 && a % 8 == 0, "unexpected write");
  int h = (a - END) / 8;
  check(!finished[h], "duplicate result");
  result[h] = d;
  finished[h] = t + 1;
  ++done;
}
struct Bank {
  int hist = 0, prev = 8, last = -1, target = -1, fill_at = 0;
  int demand = 0, spec = 0, ready = 0, late = 0, blocked = 0, stolen = 0;
  int request(int t, int lane, int row) {
    bool match = target == row;
    bool pending = target != -1 && fill_at > t;
    ++demand;
    int due;
    if (match) {
      due = max(t + 2, fill_at);
      if (pending)
        ++late;
      else
        ++ready;
    } else {
      if (pending) {
        ++blocked;
        stolen += fill_at - t;
      }
      due = max(t, fill_at) + lat;
    }
    int d = last < 0 || abs(row - last) > 7 ? 8 : (row - last) & 15;
    int index = (pending << 15) | (match << 14) | (prev << 10) | (d << 6) | hist;
    int y = lut.at(index);
    check(y < 1024, "policy width");
    int ahead = y >> 6;
    if (ahead >= 8) ahead -= 16;
    hist = y & 63;
    last = row;
    prev = d;
    target = -1;
    fill_at = 0;
    if (ahead && row + ahead >= 0 && row + ahead < 16384) {
      ++spec;
      target = row + ahead;
      fill_at = due + lat;
    }
    if (verbose) printf("D %d %d %d %04x %d %d %d\n", t, lane, row, index, ahead, due, fill_at);
    return due;
  }
};
static Bank banks[4];
struct Read {
  u32 addr;
  int due, id, beats, size;
};
struct Port {
  bool io;
  deque<Read> q;
  int reads = 0, beats = 0, code_reads = 0, maxq = 0;
  int b_at = 0, wid = 0, wc = 0, ws = 0;
  u32 wa = 0;
  bool b = false;
#define AXI(name, bus)                                                              \
  void name(VSoC& d, int t, bool drive) {                                           \
    if (drive) {                                                                    \
      d.bus##_ar_ready = q.size() < (io ? 1 : 8);                                   \
      d.bus##_aw_ready = !wc && !b;                                                 \
      d.bus##_w_ready = wc > 0;                                                     \
      d.bus##_b_valid = b && t >= b_at;                                             \
      d.bus##_b_bits_id = wid;                                                      \
      d.bus##_b_bits_resp = 0;                                                      \
      d.bus##_r_valid = !q.empty() && t >= q.front().due;                           \
      d.bus##_r_bits_id = q.empty() ? 0 : q.front().id;                             \
      d.bus##_r_bits_last = !q.empty() && q.front().beats == 1;                     \
      d.bus##_r_bits_resp = 0;                                                      \
      d.bus##_r_bits_data = d.bus##_r_valid ? read64(q.front().addr) : 0;           \
      return;                                                                       \
    }                                                                               \
    if (d.bus##_ar_valid && d.bus##_ar_ready) {                                     \
      u32 a = d.bus##_ar_bits_addr;                                                 \
      int n = d.bus##_ar_bits_len + 1, sz = 1 << d.bus##_ar_bits_size;              \
      check(sz <= 8 && (n == 1 || d.bus##_ar_bits_burst == 1), "unsupported read"); \
      int due = t + (io ? 2 : lat);                                                 \
      ++reads;                                                                      \
      if (!io && a >= POOL && a < POOL + 0x400000u) {                               \
        check(n == 8 && sz == 8 && !(a & 63), "record must be one cache line");     \
        int lane = (a - POOL) >> 20;                                                \
        due = banks[lane].request(t, lane, (a >> 6) & 16383);                       \
      } else if (!io) {                                                             \
        check(a >= RAM && a < RAM + 65536, "unexpected demand");                    \
        ++code_reads;                                                               \
      }                                                                             \
      q.push_back({a, due, d.bus##_ar_bits_id, n, sz});                             \
      maxq = max(maxq, int(q.size()));                                              \
    }                                                                               \
    if (d.bus##_r_valid && d.bus##_r_ready) {                                       \
      Read& r = q.front();                                                          \
      ++beats;                                                                      \
      r.addr += r.size;                                                             \
      if (!--r.beats) q.pop_front();                                                \
    }                                                                               \
    if (d.bus##_aw_valid && d.bus##_aw_ready) {                                     \
      wa = d.bus##_aw_bits_addr;                                                    \
      wid = d.bus##_aw_bits_id;                                                     \
      wc = d.bus##_aw_bits_len + 1;                                                 \
      ws = 1 << d.bus##_aw_bits_size;                                               \
      check(wc == 1 && ws == 8, "unexpected write burst");                          \
    }                                                                               \
    if (d.bus##_w_valid && d.bus##_w_ready) {                                       \
      check(d.bus##_w_bits_last && wc == 1, "last");                                \
      write64(wa, d.bus##_w_bits_data, d.bus##_w_bits_strb, t);                     \
      wc = 0;                                                                       \
      b = true;                                                                     \
      b_at = t + 1;                                                                 \
    }                                                                               \
    if (d.bus##_b_valid && d.bus##_b_ready) b = false;                              \
  }
  AXI(ram, mem_axi4_0)
  AXI(device, mmio_axi4_0)
};
static void load(const char* path, void* dst, size_t len, bool exact = true) {
  ifstream in(path, ios::binary | ios::ate);
  check(in.good(), "missing file");
  size_t n = in.tellg();
  check(n > 0 && (exact ? n == len : n <= len), "file length");
  in.seekg(0);
  in.read((char*)dst, n);
  check(in.good(), "short file");
}
int main(int argc, char** argv) {
  try {
    check(argc >= 5, "system firmware image logic-table latency [trace]");
    load(argv[1], mem.data(), 65536, false);
    load(argv[2], &mem[0x100000], 0x400000);
    load(argv[3], lut.data(), lut.size() * 2);
    lat = atoi(argv[4]);
    check(lat >= 4 && lat <= 256, "unsupported bank latency");
    verbose = argc > 5;
    VerilatedContext ctx;
    ctx.threads(1);
    ctx.commandArgs(argc, argv);
    ctx.randReset(0);
    VSoC d(&ctx);
    Port ram{false}, io{true};
    d.interrupts = 0;
    d.debug_clockeddmi_dmi_req_valid = 0;
    d.debug_clockeddmi_dmi_resp_ready = 1;
    d.l2_frontend_bus_axi4_0_ar_valid = 0;
    d.l2_frontend_bus_axi4_0_aw_valid = 0;
    d.l2_frontend_bus_axi4_0_w_valid = 0;
    d.l2_frontend_bus_axi4_0_r_ready = 1;
    d.l2_frontend_bus_axi4_0_b_ready = 1;
    int t;
    for (t = -16; t < 500000 && done < 4; t++) {
      d.reset = d.debug_reset = d.debug_clockeddmi_dmiReset = t < 0;
      d.resetctrl_hartIsInReset_0 = d.resetctrl_hartIsInReset_1 = d.resetctrl_hartIsInReset_2 =
          d.resetctrl_hartIsInReset_3 = t < 0;
      d.debug_dmactiveAck = d.debug_dmactive;
      d.clock = d.debug_clock = d.debug_clockeddmi_dmiClock = 0;
      ram.ram(d, t, true);
      io.device(d, t, true);
      ctx.timeInc(1);
      d.eval();
      if (t >= 0) {
        ram.ram(d, t, false);
        io.device(d, t, false);
      }
      d.clock = d.debug_clock = d.debug_clockeddmi_dmiClock = 1;
      ctx.timeInc(1);
      d.eval();
    }
    d.final();
    check(done == 4, "timeout: all four results not received");
    printf(
        "{\"cycles\":%d,\"code_reads\":%d,\"axi_reads\":%d,\"axi_beats\":%d,\"queue_peak\":%d,"
        "\"lanes\":[",
        t, ram.code_reads, ram.reads, ram.beats, ram.maxq);
    for (int i = 0; i < 4; i++) {
      auto& k = banks[i];
      printf(
          "%s{\"sig\":\"%016llx\",\"finish\":%d,\"demand\":%d,\"prefetch\":%d,\"ready\":%d,"
          "\"late\":%d,\"blocked\":%d,\"stall\":%d,\"external\":%d}",
          i ? "," : "", (unsigned long long)result[i], finished[i], k.demand, k.spec, k.ready,
          k.late, k.blocked, k.stolen, k.demand + k.spec - k.ready - k.late);
    }
    puts("]}");
  } catch (exception& e) {
    fprintf(stderr, "simulation error: %s\n", e.what());
    return 2;
  }
}
