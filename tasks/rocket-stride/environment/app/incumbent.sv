// Current implementation. Require two confirmations of a two-delta pattern.
module policy(input [5:0] hist, input [3:0] step, input [3:0] prior,
              input match, input pending, output [5:0] next_hist, output [3:0] ahead);
    wire confirm = (step == hist[3:0]) && (step != 4'd8);
    assign next_hist = {1'b0, confirm, prior};
    assign ahead = (confirm && hist[4] && prior != 4'd8) ? prior : 4'd0;
endmodule
