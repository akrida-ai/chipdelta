module policy(input [5:0] hist, input [3:0] step, input [3:0] prior,
              input match, input pending, output [5:0] next_hist, output [3:0] ahead);
    wire [3:0] older = hist[3:0];
    wire old_valid = |older[2:0];
    wire ready = hist[4] && old_valid && (|step[2:0]);
    wire pair_ok = step == older;
    // Once the three-step probe misses, remain quiet until a pair or a new extent.
    wire locked = hist[5] && match;
    wire three = ready && (hist[5] ? match : !pair_ok);
    wire two = ready && pair_ok && !locked;
    assign next_hist = {hist[4] && (!pair_ok || locked), old_valid, prior};
    assign ahead = ({4{three}} & older) | ({4{two}} & prior);
endmodule
