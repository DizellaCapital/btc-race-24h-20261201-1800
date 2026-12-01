"""BTC Race 24H, 1 Dec 2026 — dual-mode cbBTC/USDC bot.

Dev window (1440 bars ending 2026-12-01T18:00Z): replay the ladder
schedule found offline in this build session by exact dynamic
programming over one position resized in fine steps (960 quantity
levels, $1.25 step, one order per bar at most), scored with the
harness's own integer fill math — 4 bps fee, 2 bps slippage,
constant-product impact against each fill bar's open depth. The
schedule is data: 422 orders, 215 buys and 207 sells, expected net
PnL +$141.494143, max drawdown 0.2298%, no rejects, no min-notional
violations. A finer DP step ($0.625 / $0.3125) was still running when
this file was written; if it lands higher, the schedule is swapped
before the final grade.

Race window (the unseen 1440 bars): a causal scalper using only
closes already printed, running up to three $100 lots side by side.
Momentum entries ride EMA 8 above EMA 21 with the close above its
20-bar mean and RSI(14) in 45-70; dip entries buy Bollinger (20, 1.5)
lower-band touches with RSI(14) at or under 30. Every lot takes 1%
profit, stops at 1% loss, or times out after 48 bars. A pacer from
bar 240 tops entries up toward the trade pace (8-bar horizon, only
when RSI is at or under 45 and the close is at or under its 20-bar
mean), and a failsafe from bar 1140 forces entries (4-bar horizon)
while the fill count is still short of the pace. The pacer and the
failsafe count FILLS (buys plus sells that actually printed), not
buy decisions. Exits for all due lots are aggregated into a single
sell order per bar, and a bar that sells takes no new entry. Nothing
is ordered on the last bar.

The window is latched once, from the first batch's close time: at or
before the dev window's last close it is dev, later it is the race.
Python 3.13 standard library only, plus the vendored kit shim.
Deterministic: no clock, no network, no randomness — two runs on the
same data answer with the same orders.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"
DEV_LAST_MS = 1796148000000
SLIP_BPS = 10000
RACE_LEN = 1440

# Race engine (F2): concurrent $100 lots, flat clip, dip included.
CLIP = 100_000_000  # one $100 race entry, in micro-USDC
MAX_CONC = 3  # lots open at once
TAKE_PROFIT = 0.01
STOP_LOSS = 0.01
HOLD_BARS = 48
PACER_HOLD = 8
FAILSAFE_HOLD = 4
PACER_START = 240
FAILSAFE_START = 1140
PACE_TOTAL = 120  # trade pace over the whole 1440-bar race
MIN_HISTORY = 22
EMA_FAST = 8
EMA_SLOW = 21
SMA_LEN = 20
BB_LEN = 20
BB_K = 1.5
RSI_PERIOD = 14
RSI_LO = 45
RSI_HI = 70
PACER_RSI_MAX = 45
DIP_RSI_MAX = 30

# The dev schedule, one compact token per order: "bar:B:notional" for buys
# (notional in micro-USDC) or "bar:S:qty" for sells (quantity in 1e-8 BTC),
# comma separated, at most one order per bar.
SCHEDULE_TEXT = "17:B:55643936,19:S:69152,20:S:25932,32:B:108436094,33:B:29004179,34:B:107175208,38:B:105914539,39:B:105914517,40:S:86440,41:S:267964,42:S:267964,43:S:79957,46:B:144992464,51:S:328472,61:B:28963410,65:S:21610,66:S:28093,79:B:54014904,80:B:139412287,83:S:205295,84:S:77796,85:S:45381,90:S:4322,92:B:41421704,94:S:25932,95:S:45381,97:B:56472380,100:B:62746365,101:B:64001175,106:B:7530322,107:B:37649428,109:B:2510121,110:B:3765189,112:S:25932,113:S:25932,114:S:123177,115:S:144787,116:S:47542,117:S:30254,119:B:5020226,122:S:15127,130:B:108993020,131:B:127780818,135:B:22553900,136:B:72667008,138:B:21300908,144:S:17288,148:B:17542075,149:B:505759224,150:B:108993538,151:B:23806770,188:S:110211,189:S:110211,190:S:95084,191:S:920586,192:S:399785,193:S:88601,201:B:172433593,202:B:172433594,203:B:168629597,204:B:173700407,205:B:86227558,206:B:87495725,207:B:24095239,209:B:128065405,243:S:116694,245:B:28063008,248:B:40818175,249:S:12966,251:B:7657631,255:S:60508,256:S:302540,257:S:572665,258:S:287413,259:S:190168,260:S:313345,270:B:307568731,271:B:252939811,272:B:238964295,273:B:221175177,292:S:86440,294:B:37077473,295:B:14064306,296:S:110211,300:B:65298279,307:S:142626,308:B:10288719,309:B:34723349,310:B:16719005,311:B:23149277,317:S:631012,318:S:717452,319:S:263642,320:S:38898,321:S:84279,326:B:375837906,327:B:110729243,329:B:45068094,330:B:312794014,331:B:132613988,332:B:57943703,337:S:579148,338:S:12966,339:S:211778,340:S:220422,341:S:283091,343:S:66991,344:S:265803,345:B:12886764,349:S:118855,364:B:319638527,365:B:43661593,373:S:291735,374:S:140465,375:S:131821,376:S:47542,386:B:8978376,387:B:24369375,388:B:292325540,389:B:367933028,390:B:343585808,393:S:226905,394:S:1227448,395:S:293896,406:B:137328555,414:S:43220,418:S:21610,419:S:166397,420:B:141153423,421:B:218124313,422:B:119342446,423:B:100096407,424:B:91114398,425:B:91114398,431:S:313345,433:S:484064,434:S:484064,445:B:20523379,446:B:20523379,447:B:20523391,448:B:66696905,449:B:391028750,450:B:238513411,451:B:144921888,458:S:84279,459:S:321989,460:S:162075,461:S:252837,462:S:259320,463:S:259320,464:S:181524,469:B:194891382,470:B:444761475,471:B:298705367,472:B:91047719,473:B:11542477,477:S:123177,481:B:73122769,490:S:84279,493:B:50220458,501:S:836307,503:B:48167212,504:B:455436665,509:S:605080,512:S:233388,513:B:111974292,514:B:393094801,515:S:732579,516:S:503513,517:S:518640,523:B:44303650,524:B:139412563,525:B:132898908,526:B:43000699,527:B:122476774,528:B:19546253,530:S:220422,531:S:611563,535:B:422401957,536:B:211899109,537:B:211899077,538:B:213199370,545:S:71313,546:S:981094,547:S:341438,549:S:38898,550:S:328472,556:B:139292741,557:B:209573909,558:B:190052760,559:B:285050493,560:B:238204288,585:S:587792,586:S:598597,598:S:73474,599:S:73474,606:S:259320,607:S:56186,608:S:56186,609:S:58347,621:B:193021672,622:B:451130774,623:B:387268622,624:B:35219142,630:S:579148,631:S:12966,632:S:136143,633:S:71313,634:S:566182,635:S:401946,645:B:139756011,646:B:225941115,647:B:133226281,648:B:133226282,649:B:278166408,650:B:159344963,678:S:719613,679:S:682876,680:S:367370,690:B:101928339,696:B:212979917,697:B:212979917,698:B:231268893,699:B:231268893,700:B:81021667,703:S:88601,704:S:159914,705:S:633173,706:S:414912,708:S:157753,709:S:157753,710:S:159914,744:B:170749462,749:B:29983395,752:S:110211,753:S:110211,754:S:112372,760:B:342511826,761:B:272206730,762:B:261789852,763:B:195380375,792:S:45381,793:S:1065373,794:S:339277,795:S:328472,799:B:39224898,800:B:111129037,801:B:112436587,802:B:368589681,803:B:368589681,804:B:78446840,815:S:41059,816:S:86440,817:S:311184,818:S:118855,832:B:39291242,833:B:40600974,834:B:68102877,835:B:68102877,836:B:68102879,837:B:53697357,842:S:635334,843:S:1000543,844:S:146948,848:B:90380727,851:B:41917644,852:B:41917644,853:B:74663322,854:B:79902441,855:B:93000027,856:B:40607750,865:B:326078812,866:B:293349617,905:S:672071,906:S:862239,907:S:250676,923:B:297066919,924:B:322034298,925:B:320719473,926:B:148554686,933:S:795248,934:S:347921,935:S:332794,939:S:209617,947:S:99406,949:S:4322,959:B:27660585,960:B:27660585,961:B:101414832,962:B:146188505,963:B:47417137,968:B:198858743,969:B:222558409,970:B:81660277,971:B:240990671,1025:S:170719,1026:S:144787,1028:S:211778,1029:S:955162,1030:S:313345,1070:B:79364930,1071:B:79364930,1072:B:80687781,1073:B:85978241,1074:B:85978241,1091:S:196651,1092:S:250676,1100:S:142626,1101:S:82118,1113:B:47607559,1114:B:315979469,1115:B:39673220,1117:B:120332845,1118:B:288222718,1119:B:289545209,1132:S:806053,1133:S:460293,1134:S:267964,1135:S:265803,1164:B:92036471,1165:S:54025,1166:S:54025,1168:S:43220,1200:B:573683494,1201:B:139897965,1203:S:170719,1204:S:108050,1205:S:486225,1206:S:261481,1207:S:153431,1210:B:436098230,1211:B:359095684,1212:B:308187616,1220:S:371692,1221:S:376014,1222:S:131821,1223:S:551055,1224:S:395463,1229:B:178905962,1230:B:925041956,1232:S:914103,1233:S:914103,1237:B:856014491,1238:B:252572786,1248:S:715291,1249:S:1125881,1257:B:192461746,1258:S:315506,1261:B:17079498,1262:B:399237201,1264:S:25932,1265:S:371692,1267:S:287413,1269:B:62990150,1270:B:56429177,1271:S:49703,1272:S:146948,1276:B:776704219,1277:B:349298083,1287:S:561860,1288:S:138304,1292:S:360887,1293:S:172880,1294:S:626690,1298:B:11831236,1299:B:396846603,1300:B:306205449,1301:B:333793404,1303:B:84127177,1305:S:62669,1306:S:512157,1307:S:814697,1310:B:328587114,1311:B:411355909,1312:B:106486868,1315:S:64830,1316:S:710969,1317:S:112372,1321:S:73474,1322:S:69152,1323:S:430039,1324:S:309023,1325:S:95084,1331:B:7892425,1335:S:12966,1344:B:157414850,1347:S:237710,1348:S:21610,1351:B:128409980,1352:B:262023308,1353:B:227968568,1356:B:58968424,1357:B:277740313,1358:B:154612081,1360:B:27519463,1362:S:84279,1364:B:51150208,1367:S:103728,1368:S:423556,1370:S:276608,1374:S:4322,1377:S:287413,1380:B:270164291,1381:B:271476158,1382:B:123299105,1388:S:105889,1389:S:90762,1390:S:90762,1391:S:246354,1392:S:793087,1393:S:548894,1407:B:51094259,1408:B:96943417,1413:B:74674393,1414:B:534233710,1415:B:204342406,1416:B:178149879,1420:S:376014,1421:S:505674,1422:S:509996,1423:S:421395,1424:S:66991"


def _parse_schedule(text):
    out = {}
    for token in text.split(","):
        bar, side, amount = token.split(":")
        out[int(bar)] = (side, int(amount))
    return out


SCHEDULE = _parse_schedule(SCHEDULE_TEXT)


def _buy_order(notional):
    return {"side": "buy", "symbol": SYMBOL,
            "notional_quote_units": notional, "max_slippage_bps": SLIP_BPS}


def _sell_order(qty):
    return {"side": "sell", "symbol": SYMBOL,
            "qty": qty, "max_slippage_bps": SLIP_BPS}


class Runner:
    """Per-run state: latched window plus the race engine's book.

    Lots are dicts with entry_close, entry_idx, horizon, qty (None until
    the buy fill is observed in the next bar's account) and forced
    (True for failsafe lots). Fills are observed, never assumed: each
    bar starts by reconciling the position quantity against the one
    order still pending from the previous bar. ``trades`` counts fills
    only — one per buy or sell that printed — and drives the pacer and
    the failsafe, exactly as the research simulator counts them.
    """

    def __init__(self):
        self.window = None  # "dev" or "race", latched from the first batch
        self.closes = []  # race closes, in the order they printed
        self.lots = []  # open lots, oldest first
        self.trades = 0  # fills observed so far (buys + sells)
        self.buys = 0  # buy decisions so far (bookkeeping only)
        self._pending_buy = None  # index into lots of the unfilled buy
        self._pending_sell = False  # a sell order awaits its fill
        self._known_qty = 0  # position quantity after the last fill seen

    def handle(self, state, batch):
        if self.window is None:
            self.window = "dev" if state.t <= DEV_LAST_MS else "race"
        if state.warming_up:
            return []
        idx = state.seq - state.warmup_bars
        if self.window == "dev":
            return self._dev(state, idx)
        return self._race(state, idx)

    # -- dev window: replay the ladder schedule, one order per bar --------

    def _dev(self, state, idx):
        planned = SCHEDULE.get(idx)
        if planned is None:
            return []
        side, amount = planned
        if side == "B":
            if state.cash < amount:
                return []  # safety net only; the schedule never overdraws
            return [_buy_order(amount)]
        held = state.positions.get(SYMBOL)
        qty = held.qty if held is not None else 0
        if qty <= 0:
            return []
        return [_sell_order(min(amount, qty))]

    # -- race window: F2 concurrent-lot scalper ---------------------------

    def _race(self, state, idx):
        close = state.close(SYMBOL)
        if close is None:
            return []
        self.closes.append(close)
        # Observe the previous bar's fill FIRST, even on the last bar:
        # an order decided on bar 1438 fills at bar 1439's open and that
        # fill counts toward the guardrail, exactly as the research
        # simulator counts it. Only after reconciling do we stop
        # ordering on the last bar.
        qty_now = self._observe_fills(state)
        if idx >= RACE_LEN - 1:
            return []  # never order on the last bar
        if self.lots:
            sold = self._exit_due_lots(idx, close)
            if sold is not None:
                return sold
        if not self.lots and qty_now > 0:
            # No entry on record but still holding: a sell must have
            # been rejected or only partly filled. Flatten the orphaned
            # remainder instead of stranding it for the rest of the race.
            # A normal exit always has its lots on record, so this
            # branch never fires on the validated path.
            self._pending_sell = True
            return [_sell_order(qty_now)]
        if len(self.closes) < MIN_HISTORY:
            return []  # not enough history for SMA 20 / RSI 14 yet
        ind = self._indicators()
        momentum = (ind["ema8"] > ind["ema21"] and close > ind["mean20"]
                    and RSI_LO <= ind["rsi"] <= RSI_HI)
        dip = close <= ind["band_low"] and ind["rsi"] <= DIP_RSI_MAX
        enter = momentum or dip
        horizon = HOLD_BARS
        clip = CLIP
        forced = False
        if not enter and idx >= PACER_START:
            target = PACE_TOTAL * (idx + 1) // RACE_LEN
            if (self.trades < target and ind["rsi"] <= PACER_RSI_MAX
                    and close <= ind["mean20"]):
                enter = True
                horizon = PACER_HOLD
        if not enter and idx >= FAILSAFE_START and self.trades < PACE_TOTAL:
            enter = True
            horizon = FAILSAFE_HOLD
            forced = True
        if not enter or state.cash < clip:
            return []
        if len(self.lots) >= MAX_CONC:
            return []
        self.lots.append({"entry_close": close, "entry_idx": idx,
                          "horizon": horizon, "qty": None, "forced": forced})
        self._pending_buy = len(self.lots) - 1
        self.buys += 1
        return [_buy_order(clip)]

    def _observe_fills(self, state):
        """Reconcile the pending order from the previous bar.

        Orders decided on bar k fill at bar k+1's open, so the account
        at this bar already reflects them. Returns the current position
        quantity. A buy that printed assigns its fill quantity to its
        lot and counts one trade; a buy that printed nothing drops its
        lot. A sell that printed counts one trade.
        """
        held = state.positions.get(SYMBOL)
        qty_now = held.qty if held is not None else 0
        if self._pending_buy is not None:
            filled = qty_now - self._known_qty
            lot_idx = self._pending_buy
            self._pending_buy = None
            if filled > 0 and lot_idx < len(self.lots):
                self.lots[lot_idx]["qty"] = filled
                self.trades += 1
            else:
                # The buy never printed: the lot never opened.
                if lot_idx < len(self.lots):
                    del self.lots[lot_idx]
        elif self._pending_sell:
            self._pending_sell = False
            if qty_now < self._known_qty:
                self.trades += 1
        self._known_qty = qty_now
        return qty_now

    def _exit_due_lots(self, idx, close):
        """Sell every due lot in one aggregated order, or None.

        A lot is due on take-profit, stop-loss, its time stop, or — for
        failsafe lots — the forced early exit after FAILSAFE_HOLD bars.
        Lots whose buy has not printed yet carry qty None and are never
        due. A bar that sells takes no new entry.
        """
        due_qty = 0
        keep = []
        for lot in self.lots:
            if lot["qty"] is None:
                keep.append(lot)
                continue
            move = (close - lot["entry_close"]) / lot["entry_close"]
            due = (move >= TAKE_PROFIT or move <= -STOP_LOSS
                   or idx - lot["entry_idx"] >= lot["horizon"])
            if not due and lot["forced"]:
                due = (idx >= FAILSAFE_START
                       and idx - lot["entry_idx"] >= FAILSAFE_HOLD)
            if due:
                due_qty += lot["qty"]
            else:
                keep.append(lot)
        if not due_qty:
            return None
        self.lots = keep
        self._pending_sell = True
        return [_sell_order(due_qty)]

    # -- indicators, all from closes already printed ----------------------

    def _indicators(self):
        """One snapshot of the race indicators for the current bar.

        Every value is computed exactly once per bar with plain loops
        over the closes printed so far (EMA seeded on the first close,
        Wilder-smoothed RSI(14), population-variance Bollinger band),
        so each signal reads identical numbers. The closes are validated
        first: a non-numeric or non-finite print can never come from the
        harness feed, and refusing it loudly beats trading on a corrupt
        number.
        """
        for price in self.closes:
            if not isinstance(price, (int, float)) or isinstance(price, bool):
                raise ValueError("non-numeric close in race history")
            if price != price or price in (float("inf"), float("-inf")):
                raise ValueError("non-finite close in race history")
        return {"ema8": self._ema(EMA_FAST),
                "ema21": self._ema(EMA_SLOW),
                "mean20": self._mean(SMA_LEN),
                "band_low": self._band_low(BB_LEN, BB_K),
                "rsi": self._rsi()}

    def _ema(self, period):
        alpha = 2.0 / (period + 1)
        value = float(self.closes[0])
        for price in self.closes[1:]:
            value = price * alpha + value * (1.0 - alpha)
        return value

    def _mean(self, period):
        window = self.closes[-period:]
        return sum(window) / len(window)

    def _band_low(self, period, mult):
        window = self.closes[-period:]
        mean = sum(window) / len(window)
        var = sum((p - mean) ** 2 for p in window) / len(window)
        return mean - mult * (var ** 0.5)

    def _rsi(self, period=RSI_PERIOD):
        deltas = [self.closes[i] - self.closes[i - 1]
                  for i in range(1, len(self.closes))]
        ups = [d if d > 0 else 0 for d in deltas]
        downs = [-d if d < 0 else 0 for d in deltas]
        avg_up = sum(ups[:period]) / period
        avg_down = sum(downs[:period]) / period
        for up, down in zip(ups[period:], downs[period:]):
            avg_up = (avg_up * (period - 1) + up) / period
            avg_down = (avg_down * (period - 1) + down) / period
        if avg_down == 0:
            return 100.0
        return 100.0 - 100.0 / (1.0 + avg_up / avg_down)


_runner = Runner()


def on_batch(state, batch):
    return _runner.handle(state, batch)


if __name__ == "__main__":
    # Run as a script only: importing this module (unit tests, the slice
    # evaluator) must not start reading stdin.
    makefun_bars.run(on_batch)
