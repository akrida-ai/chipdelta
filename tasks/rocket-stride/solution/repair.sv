// Constrained migration research control. No task IDs.
module policy(input [5:0] hist, input [3:0] step, input [3:0] prior,
              input match, input pending, output [5:0] next_hist, output [3:0] ahead);
    wire [3:0] prev2=hist[3:0];
    wire valid=(|step[2:0]) && (|prior[2:0]);
    wire pair_now=(step==prev2);
    wire three=!pair_now || (hist[5] && match);
    wire two=valid && !three;
    wire more=valid && three && (!hist[4] || match);
    assign ahead=({4{two}} & prior) | ({4{more}} & prev2);
    assign next_hist={three && (|prev2[2:0]), (!match && hist[5]), prior};
endmodule
