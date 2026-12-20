// Track two lagged stride residues. For locally monotone records the three
// low bits distinguish every legal stride; infer direction from the prior.
module policy(input [5:0] hist, input [3:0] step, input [3:0] prior,
              input match, input pending, output [5:0] next_hist, output [3:0] ahead);
    wire [2:0] s = step[2:0];
    wire [2:0] p = prior[2:0];
    wire [2:0] lag2 = hist[2:0];
    wire [2:0] lag3 = hist[5:3];
    assign next_hist = {lag2, p};
    wire local_run = (|s) && (|p);
    wire match_three = s == lag3;
    wire pair_ok = local_run && !match_three && (s == lag2);
    wire tri_ok = local_run && match_three;
    assign ahead[2:0] = ({3{pair_ok}} & p) | ({3{tri_ok}} & lag2);
    assign ahead[3] = (pair_ok || tri_ok) && prior[3];
endmodule
