// Train on repeated pairs; after pair evidence disappears, probe a triad once.
module policy(input [5:0] hist, input [3:0] step, input [3:0] prior,
              input match, input pending, output [5:0] next_hist, output [3:0] ahead);
    wire [3:0] older = hist[3:0];
    wire pair_now = step == older;
    wire old_known = |older[2:0];
    wire pair_select = pair_now && hist[4];
    wire take_pair = pair_select && old_known;
    wire take_tri = (!hist[4] && hist[5]) || (match && !pair_select);
    assign ahead = (prior & {4{take_pair}}) | (older & {4{take_tri}});
    assign next_hist = {hist[4] && (|step[2:0]), pair_now || !old_known, prior};
endmodule
