package Rcu;

import Vector::*;
import RegIf::*;
import RcuRegs::*;

function Reg#(t) roReg(t init) = interface Reg;
  method t _read = init;
  method Action _write(t _) = noAction;
endinterface;

// 本包不认识任何总线：对外只给中立的 RegIf，接哪种总线由 wrap 或装配决定。
typedef struct {
  Bool pll;
  Bool cfd;
  Bool lock;
} RcuCfg;

// 门控给的是**使能**不是时钟：真正的门控单元是 PDK 里的 ICG，由装配处例化，
// 这里只出控制线。自己在逻辑里与一个时钟做与，会得到带毛刺的时钟。
interface RcuPins#(numeric type domains);
  (* always_ready, result = "clk_en"  *) method Bit#(domains) clk_en;
  (* always_ready, result = "rst_n"   *) method Bit#(domains) rst_n;
  (* always_ready, result = "pll_en"  *) method Bit#(1) pll_en;
  (* always_ready, result = "pll_m"   *) method Bit#(7) pll_m;
  (* always_ready, result = "pll_r"   *) method Bit#(6) pll_r;
  (* always_ready, always_enabled, prefix = "" *)
  method Action pll_locked((* port = "pll_locked" *) Bit#(1) v);
endinterface

interface RcuCfdPins;
  (* always_ready, always_enabled, prefix = "" *)
  method Action ext_clk_beat((* port = "ext_clk_beat" *) Bit#(1) v);
  (* always_ready, result = "clk_sel"  *) method Bit#(1) clk_sel;
  (* always_ready, result = "cfd_fail" *) method Bit#(1) cfd_fail;
endinterface

interface RcuIfc#(numeric type aw, numeric type dw, numeric type domains);
  interface RegIf#(aw, dw) regs;
  interface RcuPins#(domains) pins;
  interface RcuCfdPins cfd;
  (* always_ready *) method Bool irq;
endinterface

module mkRcu#(RcuCfg cfg)(RcuIfc#(aw, dw, domains))
    provisos (Mul#(TDiv#(dw, 8), 8, dw), Add#(_a, 8, aw), Add#(_b, domains, dw),
              Add#(_c, 8, dw), Add#(_d, 7, dw), Add#(_e, 6, dw), Add#(_f, 1, dw),
              Add#(_g, 32, dw), Add#(_h, 2, dw));

  RcuRegsIfc#(aw, dw, domains) r <- mkRcuRegs(RcuRegsCfg {
      pll: cfg.pll, cfd: cfg.cfd, lock: cfg.lock });

  // 每个域一个分频计数器，计到 div 就放一拍使能
  Vector#(domains, Reg#(Bit#(8))) cnt <- replicateM(mkReg(0));
  Reg#(Bit#(domains)) beat <- mkReg(0);

  rule divide;
    Bit#(domains) b = 0;
    for (Integer i = 0; i < valueOf(domains); i = i + 1) begin
      Bit#(8) top = (r.div[i] == 0) ? 0 : r.div[i] - 1;
      if (cnt[i] >= top) begin
        cnt[i] <= 0;
        b[i] = 1;
      end else
        cnt[i] <= cnt[i] + 1;
    end
    beat <= b;
  endrule

  Wire#(Bit#(1)) locked <- mkBypassWire;
  Reg#(Bit#(1)) prevLocked = roReg(0);
  if (cfg.pll) begin
    prevLocked <- mkReg(0);
    rule lockStatus;
      r.pllcfg_lock_in(locked);
      prevLocked <= locked;
    endrule
  end

  Wire#(Bit#(1)) extBeatW <- mkDWire(0);
  Reg#(Bit#(1)) prevBeat = roReg(0);
  Reg#(Bit#(8)) cfdCnt   = roReg(0);
  if (cfg.cfd) begin
    prevBeat <- mkReg(0);
    cfdCnt   <- mkReg(0);
    rule cfd_monitor;
      prevBeat <= extBeatW;
      Bool edgeBeat = (extBeatW == 1 && prevBeat == 0);
      Bit#(1) sel = (r.cfd_cfg_en == 1 && r.cfd_sts_fail == 0) ? 1 : 0;
      r.cfd_sts_clk_sel_in(sel);
      if (r.cfd_cfg_en == 0 || r.cfd_sts_fail == 1 || edgeBeat) begin
        cfdCnt <= 0;
      end else if (cfdCnt >= r.cfd_cfg_thresh) begin
        r.cfd_sts_fail_set(1);
        cfdCnt <= 0;
      end else begin
        cfdCnt <= cfdCnt + 1;
      end
    endrule
  end

  Reg#(Bool) lockedReg = roReg(False);
  Wire#(Maybe#(Bit#(32))) keyW <- mkDWire(tagged Invalid);
  if (cfg.lock) begin
    lockedReg <- mkReg(False);
    rule drive_lock_sts;
      r.lock_sts_locked_in(pack(lockedReg));
    endrule
    rule track_key;
      if (keyW matches tagged Valid .k)
        lockedReg <= (k != 32'h5243_554B);
    endrule
  end

  Reg#(Bit#(2)) irqRaw <- mkReg(0);
  Reg#(Bit#(2)) irqClrPend[2] <- mkCReg(2, 0);
  Reg#(Bit#(2)) irqSetPend[2] <- mkCReg(2, 0);
  Wire#(Bit#(2)) irqClrW <- mkDWire(0);
  Wire#(Bit#(2)) irqSetW <- mkDWire(0);

  rule mark_irq;
    if (irqClrW != 0) irqClrPend[1] <= irqClrPend[1] | irqClrW;
    if (irqSetW != 0) irqSetPend[1] <= irqSetPend[1] | irqSetW;
  endrule

  rule drive_irq_regs;
    r.irq_raw_in(irqRaw);
    r.irq_sts_in(irqRaw & r.irq_en);
  endrule

  rule update_irq;
    Bit#(1) pllChgEv = (cfg.pll && locked != prevLocked) ? 1 : 0;
    Bit#(1) cfdFailEv = (cfg.cfd && r.cfd_cfg_en == 1 && r.cfd_sts_fail == 1) ? 1 : 0;
    Bit#(2) hwEv = { cfdFailEv, pllChgEv };
    Bit#(2) nextIrq = (irqRaw & ~irqClrPend[0]) | irqSetPend[0] | hwEv;
    irqRaw <= nextIrq;
    irqClrPend[0] <= 0;
    irqSetPend[0] <= 0;
  endrule

  Bit#(8) d8 = fromInteger(valueOf(domains));
  rule drive_id;
    r.arch_id_in(32'h0600_0010);
    r.cap_in({ 21'h0, pack(cfg.lock), pack(cfg.cfd), pack(cfg.pll), d8 });
    r.version_in(32'h0001_0000);
  endrule

  // 复位要等时钟稳。PLL 没锁定就放开，逻辑会在时钟还没稳的时候开始跑——
  // 「复位时序」这四个字指的就是这件事，而 pll_locked 此前只被拿去填状态位。
  // 倍频为一时不过 PLL，不必等；特性关掉时这一支整个不例化。
  function Bit#(domains) rstOut();
    Bit#(domains) o = r.rstn;
    if (cfg.pll && r.pllcfg_mult != 1 && locked == 0) o = 0;
    return o;
  endfunction

  function Bool isProtected(Bit#(8) a) =
      (a == 8'h00 || a == 8'h04 || (a >= 8'h10 && a < 8'h50) || a == 8'h60 || a == 8'h64);

  interface RegIf regs;
    method ActionValue#(RegRsp#(dw)) access(RegReq#(aw, dw) req);
      Bit#(8) a = truncate(req.addr);
      if (cfg.lock && req.write && a == 8'h70) begin
        keyW <= tagged Valid truncate(req.wdata);
        return RegRsp { rdata: 0, err: False };
      end else if (cfg.lock && lockedReg && req.write && isProtected(a)) begin
        return RegRsp { rdata: 0, err: False };
      end else begin
        if (req.write && a == 8'h8C) irqClrW <= truncate(req.wdata);
        if (req.write && a == 8'h90) irqSetW <= truncate(req.wdata);
        let rsp <- r.regs.access(req);
        return rsp;
      end
    endmethod
  endinterface

  interface RcuPins pins;
    method Bit#(domains) clk_en = r.gate & beat;
    method Bit#(domains) rst_n  = rstOut();
    // 配了非一的倍频就当作要用 PLL
    method Bit#(1) pll_en = (cfg.pll && r.pllcfg_mult != 1) ? 1 : 0;
    method Bit#(7) pll_m  = cfg.pll ? r.pllcfg_mult : 1;
    method Bit#(6) pll_r  = cfg.pll ? r.pllcfg_divr : 1;
    method Action pll_locked(Bit#(1) v); locked._write(v); endmethod
  endinterface

  interface RcuCfdPins cfd;
    method Action ext_clk_beat(Bit#(1) v);
      if (cfg.cfd) extBeatW._write(v);
    endmethod
    method Bit#(1) clk_sel = (cfg.cfd && r.cfd_cfg_en == 1 && r.cfd_sts_fail == 0) ? 1 : 0;
    method Bit#(1) cfd_fail = cfg.cfd ? r.cfd_sts_fail : 0;
  endinterface

  method Bool irq = (irqRaw & r.irq_en) != 0;
endmodule

endpackage
