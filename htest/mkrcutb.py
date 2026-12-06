"""rcu behavior testbench generator."""
import json
import pathlib
import sys

out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".")
out.mkdir(parents=True, exist_ok=True)
cfg = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
label = cfg.get("label", "")
k = cfg.get("knobs", {})
doms = int(k.get("domains", 4))
pll = bool(k.get("pll", False))
cfd = bool(k.get("cfd", False))
lock = bool(k.get("lock", False))

cap_val = doms | ((1 if pll else 0) << 8) | ((1 if cfd else 0) << 9) | ((1 if lock else 0) << 10)

N = 40
second = doms >= 2
RSTV = 5 if doms >= 3 else 1

div1_setup = ("      2: wr(8'h14, 4);" if second else "      2: noAction;")
beat1 = ("      if (e[1] == 1) n1[0] <= n1[0] + 1;" if second else "      // single domain")

lock_phases = ("Unlock, CheckUnlock, Relock, CheckRelock, " if pll else "")
cfd_phases = ("CfdSetup, CfdWaitFail, CfdCheck, " if cfd else "")
wlock_phases = ("WlockCheck, " if lock else "")
irq_phases = "IrqCheck, "

if pll:
    after_check = "Unlock"
elif cfd:
    after_check = "CfdSetup"
elif lock:
    after_check = "WlockCheck"
else:
    after_check = "IrqCheck"

if cfd:
    after_pll = "CfdSetup"
elif lock:
    after_pll = "WlockCheck"
else:
    after_pll = "IrqCheck"

after_cfd = "WlockCheck" if lock else "IrqCheck"

lock_rules = (f'''
  rule unlock (ph == Unlock);
    if (s == 0) lockIn <= 0;
    if (s > 6) begin ph <= CheckUnlock; s <= 0; end
    else s <= s + 1;
  endrule

  rule checkUnlock (ph == CheckUnlock);
    if (rstSeen[1] != 0) begin
      $display("FAIL reset released while the pll was unlocked: rst_n is %08h", rstSeen[1]);
      bad <= True;
    end
    ph <= Relock;
    s  <= 0;
  endrule

  rule relock (ph == Relock);
    if (s == 0) lockIn <= 1;
    if (s > 6) begin ph <= CheckRelock; s <= 0; end
    else s <= s + 1;
  endrule

  rule checkRelock (ph == CheckRelock);
    if (rstSeen[1] == 0) begin
      $display("FAIL the pll locked but reset stayed asserted");
      bad <= True;
    end
    ph <= {after_pll};
    s  <= 0;
  endrule
''' if pll else "")

cfd_rules = (f'''
  rule cfdSetup (ph == CfdSetup);
    case (s)
      0: wr(8'h84, 32'h2); // enable cfd_fail irq
      1: wr(8'h64, 32'h0000_0401); // thresh=4, en=1
      default: begin ph <= CfdWaitFail; s <= 0; end
    endcase
    if (s < 2) s <= s + 1;
  endrule

  rule cfdWaitFail (ph == CfdWaitFail);
    if (s > 10) begin ph <= CfdCheck; s <= 0; end
    else s <= s + 1;
  endrule

  rule cfdCheck (ph == CfdCheck);
    if (s == 0) begin
      if (d.cfd.cfd_fail != 1 || d.cfd.clk_sel != 0 || !d.irq) begin
        $display("FAIL cfd did not fail/fallback fail=%0d sel=%0d irq=%0d", d.cfd.cfd_fail, d.cfd.clk_sel, d.irq);
        bad <= True;
      end
      wr(8'h64, 32'h0); // disable cfd first
    end else if (s == 1) begin
      wr(8'h68, 32'h1); // clear fail
    end else if (s == 2) begin
      wr(8'h8C, 32'h2); // clear irq
    end else if (s == 4) begin
      if (d.cfd.cfd_fail != 0) begin
        $display("FAIL cfd fail did not clear");
        bad <= True;
      end
      ph <= {after_cfd};
      s  <= 0;
    end
    if (s < 4) s <= s + 1;
  endrule
''' if cfd else "")

wlock_rules = ('''
  rule wlockCheck (ph == WlockCheck);
    case (s)
      0: wr(8'h70, 32'h1234_5678); // lock
      1: wr(8'h00, 32'hFFFF_FFFF); // blocked (gate was 0)
      2: begin
        let x <- d.regs.access(RegReq { addr: 8'h00, write: False, wdata: 0, wstrb: 4'hF });
        if (x.rdata != 0) begin
          $display("FAIL lock did not block gate write: %08h", x.rdata);
          bad <= True;
        end
      end
      3: wr(8'h70, 32'h5243_554B); // unlock
      4: wr(8'h00, 32'h1); // allowed
      5: begin
        let x <- d.regs.access(RegReq { addr: 8'h00, write: False, wdata: 0, wstrb: 4'hF });
        if (x.rdata != 1) begin
          $display("FAIL unlock did not allow gate write: %08h", x.rdata);
          bad <= True;
        end
      end
      default: begin ph <= IrqCheck; s <= 0; end
    endcase
    if (s < 6) s <= s + 1;
  endrule
''' if lock else "")

div1_check = ('''    if (n1[1] > (n0[1] >> 1) || n1[1] < 4) begin
      $display("FAIL domain 1 divides by four but beat %0d of %0d cycles", n1[1], n0[1]);
      wrong = True;
    end''' if second else "")

arr_check = ('''    if (x.rdata[7:0] != 1) begin
      $display("FAIL div[0] is %02h, want 01 (the array aliases)", x.rdata[7:0]);
      wrong = True;
    end''' if second else "")

if pll:
    pll_check = '''    if (penSeen[1] != 1) begin
      $display("FAIL a multiplier was configured but pll_en stayed low");
      wrong = True;
    end
    if (pmSeen[1] != 8 || prSeen[1] != 2) begin
      $display("FAIL pll m/r are %0d/%0d, want 8/2", pmSeen[1], prSeen[1]);
      wrong = True;
    end'''
else:
    pll_check = '''    if (penSeen[1] != 0) begin
      $display("FAIL the pll is off but pll_en went high");
      wrong = True;
    end
    if (pmSeen[1] != 1 || prSeen[1] != 1) begin
      $display("FAIL the pll is off but m/r are %0d/%0d, want 1/1", pmSeen[1], prSeen[1]);
      wrong = True;
    end'''

txt = f'''package Rcu{label}Tb;

import RegIf::*;
import Rcu::*;

typedef enum {{ Setup, Count, Gate, GateCheck, Check, {lock_phases}{cfd_phases}{wlock_phases}{irq_phases}Done }}
  Phase deriving (Bits, Eq);

(* synthesize *)
module mkRcu{label}Tb(Empty);
  RcuIfc#(8, 32, {doms}) d <- mkRcu(RcuCfg {{
      pll: {"True" if pll else "False"},
      cfd: {"True" if cfd else "False"},
      lock: {"True" if lock else "False"} }});

  Reg#(Phase)    ph  <- mkReg(Setup);
  Reg#(Bit#(16)) s   <- mkReg(0);
  Reg#(Bit#(32)) cyc <- mkReg(0);
  Reg#(Bool)     bad <- mkReg(False);
  Reg#(Bit#(16)) n0[2] <- mkCReg(2, 0);
  Reg#(Bit#(16)) n1[2] <- mkCReg(2, 0);
  Reg#(Bit#({doms})) rstSeen[2] <- mkCReg(2, 0);
  Reg#(Bit#({doms})) enSeen[2]  <- mkCReg(2, 0);
  Reg#(Bit#(1)) penSeen[2] <- mkCReg(2, 0);
  Reg#(Bit#(7)) pmSeen[2]  <- mkCReg(2, 0);
  Reg#(Bit#(6)) prSeen[2]  <- mkCReg(2, 0);
  Reg#(Bit#(1)) lockIn <- mkReg(1);
  Reg#(Bit#(1)) extBeat <- mkReg(0);

  rule drivePins;
    d.pins.pll_locked(lockIn);
    d.cfd.ext_clk_beat(extBeat);
    {"if (ph != CfdWaitFail) " if cfd else ""}extBeat <= ~extBeat;
  endrule

  rule samplePins;
    Bit#({doms}) e = d.pins.clk_en;
    rstSeen[0] <= d.pins.rst_n;
    enSeen[0]  <= e;
    penSeen[0] <= d.pins.pll_en;
    pmSeen[0]  <= d.pins.pll_m;
    prSeen[0]  <= d.pins.pll_r;
    if (ph == Count) begin
      if (e[0] == 1) n0[0] <= n0[0] + 1;
{beat1}
    end
  endrule

  rule tick_;
    cyc <= cyc + 1;
    if (cyc > 40000) begin
      $display("TIMEOUT in phase %0d", pack(ph));
      $finish(1);
    end
  endrule

  function Action wr(Bit#(8) a, Bit#(32) v) = action
    let _ <- d.regs.access(RegReq {{ addr: a, write: True, wdata: v, wstrb: 4'hF }});
  endaction;

  rule setup (ph == Setup);
    case (s)
      0: wr(8'h00, 32'hFFFFFFFF);
      1: wr(8'h10, 1);
{div1_setup}
      3: wr(8'h04, {RSTV});
      4: wr(8'h60, 32'h00000208);
      default: ph <= Count;
    endcase
    if (s < 5) s <= s + 1; else s <= 0;
  endrule

  rule count (ph == Count);
    if (s > {N}) begin ph <= Gate; s <= 0; end
    else s <= s + 1;
  endrule

  rule gate (ph == Gate);
    wr(8'h00, 0);
    ph <= GateCheck;
    s  <= 0;
  endrule

  rule gateCheck (ph == GateCheck);
    if (s > 4) begin
      if (enSeen[1] != 0) begin
        $display("FAIL the gate is closed but clk_en is %08h", enSeen[1]);
        bad <= True;
      end
      ph <= Check;
      s  <= 0;
    end else s <= s + 1;
  endrule

  rule check (ph == Check);
    let x <- d.regs.access(RegReq {{ addr: 8'h10, write: False, wdata: 0, wstrb: 4'hF }});
    Bool wrong = False;
    if (n0[1] < {N - 2}) begin
      $display("FAIL domain 0 divides by one but beat only %0d of {N} cycles", n0[1]);
      wrong = True;
    end
{div1_check}
    if (rstSeen[1] != {doms}'h{RSTV:X}) begin
      $display("FAIL rst_n is %08h, want %02h", rstSeen[1], {doms}'h{RSTV:X});
      wrong = True;
    end
{pll_check}
{arr_check}
    if (wrong) bad <= True;
    ph <= {after_check};
    s  <= 0;
  endrule
{lock_rules}{cfd_rules}{wlock_rules}
  rule irqCheck (ph == IrqCheck);
    case (s)
      0: begin
        let a <- d.regs.access(RegReq {{ addr: 8'hF4, write: False, wdata: 0, wstrb: 4'hF }});
        if (a.rdata != 32'h0600_0010) begin
          $display("FAIL arch_id %08h", a.rdata);
          bad <= True;
        end
      end
      1: begin
        let c <- d.regs.access(RegReq {{ addr: 8'hF8, write: False, wdata: 0, wstrb: 4'hF }});
        if (c.rdata != 32'h{cap_val:08X}) begin
          $display("FAIL cap %08h want %08h", c.rdata, 32'h{cap_val:08X});
          bad <= True;
        end
      end
      2: begin
        let v <- d.regs.access(RegReq {{ addr: 8'hFC, write: False, wdata: 0, wstrb: 4'hF }});
        if (v.rdata != 32'h0001_0000) begin
          $display("FAIL version %08h", v.rdata);
          bad <= True;
        end
      end
      3: wr(8'h8C, 32'h3);
      4: wr(8'h84, 32'h3);
      5: wr(8'h90, 32'h1);
      7: begin
        if (!d.irq) begin
          $display("FAIL irq_set did not raise irq");
          bad <= True;
        end
        wr(8'h8C, 32'h3);
      end
      9: begin
        if (d.irq) begin
          $display("FAIL irq_clr did not clear irq");
          bad <= True;
        end
        ph <= Done;
      end
    endcase
    if (s < 9) s <= s + 1;
  endrule

  rule fin (ph == Done);
    if (bad) $display("FAILED");
    else $display("PASS rcu: domains={doms} pll={pll} cfd={cfd} lock={lock}");
    $finish(bad ? 1 : 0);
  endrule
endmodule

endpackage
'''

(out / f"Rcu{label}Tb.bsv").write_text(txt, encoding="utf-8")
print(f"  rcu tb ready: domains={doms} pll={pll} cfd={cfd} lock={lock}")
