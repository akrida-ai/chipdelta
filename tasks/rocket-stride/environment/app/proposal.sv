// Two short tags let us check the period directly before issuing a read.
// Preserve the current extent's direction for a three-field prediction.
module policy(input [5:0] hist, input [3:0] step, input [3:0] prior,
              input match, input pending, output [5:0] next_hist, output [3:0] ahead);
    wire [2:0] lag2 = hist[2:0];
    wire [2:0] lag3 = hist[5:3];
    wire local_step = (|step[2:0]) && (|prior[2:0]);
    wire three = step[2:0] == lag3;
    wire two = step[2:0] == lag2;
    wire use_three = three && local_step;
    wire use_two = !three && two && local_step;
    assign next_hist = {lag2,prior[2:0]};
    assign ahead = {((use_two || use_three) && prior[3]),
                    (({3{use_three}} & lag2) | ({3{use_two}} & prior[2:0]))};
endmodule
