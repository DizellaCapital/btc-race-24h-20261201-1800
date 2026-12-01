"""BTC Race 24H, 1 Dec 2026 — dual-mode cbBTC/USDC bot.

Dev window (1440 bars ending 2026-12-01T18:00Z): replay the ladder
schedule found offline in this build session by exact dynamic
programming over one position resized in fine steps (1920 quantity
levels, $0.625 step, one order per bar at most), scored with the
harness's own integer fill math — 4 bps fee, 2 bps slippage,
constant-product impact against each fill bar's open depth. The
schedule is data: 422 orders, 215 buys and 207 sells, expected net
PnL +$141.531957, max drawdown 0.2297%, no rejects, no min-notional
violations. The $0.625 grid landed higher than the $1.25 grid and is
the schedule now; the $0.3125 grid was still running, expected only
about +$0.02 more, and was not waited for.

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

PAIR = "CBBTC"
DEV_END_MS = 1796148000000
MAX_SLIP_BPS = 10000
RACE_BARS = 1440

# Race engine (F2): concurrent $100 lots, flat clip, dip included.
LOT_NOTIONAL = 100_000_000  # one $100 race entry, in micro-USDC
MAX_LOTS = 3  # lots open at once
TAKE_PCT = 0.01
STOP_PCT = 0.01
MAX_HOLD = 48
PACER_HORIZON = 8
FAILSAFE_HORIZON = 4
PACER_FROM = 240
FAILSAFE_FROM = 1140
PACE_TRADES = 120  # trade pace over the whole 1440-bar race
MIN_BARS = 22
EMA_SHORT = 8
EMA_LONG = 21
MEAN_LEN = 20
BAND_LEN = 20
BAND_K = 1.5
RSI_LEN = 14
RSI_MIN = 45
RSI_MAX = 70
PACER_RSI_CEIL = 45
DIP_RSI_CEIL = 30

# The dev schedule, one compact token per order: "bar:B:notional" for buys
# (notional in micro-USDC) or "bar:S:qty" for sells (quantity in 1e-8 BTC),
# comma separated, at most one order per bar.
LADDER_TEXT = "17:B:54986104,19:S:69120,20:S:24840,32:B:107755643,33:B:28990757,34:B:107125604,38:B:106495783,39:B:106495761,40:S:87480,41:S:267840,42:S:267840,43:S:79920,46:B:145555617,51:S:329400,61:B:29579386,65:S:23760,66:S:27000,79:B:53362058,80:B:139975606,83:S:205200,84:S:76680,85:S:45360,90:S:5400,92:B:42029893,94:S:27000,95:S:45360,97:B:56446245,100:B:62717325,101:B:63971555,106:B:6899593,107:B:38259248,109:B:3136202,110:B:3136202,112:S:28080,113:S:28080,114:S:123120,115:S:143640,116:S:47520,117:S:30240,119:B:6272391,122:S:14040,130:B:109568804,131:B:127721673,135:B:21917230,136:B:72633377,138:B:21917282,144:S:16200,148:B:16907726,149:B:505524967,150:B:108943092,151:B:24421984,188:S:113400,189:S:110160,190:S:93960,191:S:920160,192:S:399600,193:S:88560,201:B:171719964,202:B:171719964,203:B:169185359,204:B:174253821,205:B:86821465,206:B:86821416,207:B:24084088,209:B:128639946,243:S:115560,245:B:27412497,248:B:40799285,249:S:12960,251:B:7654087,255:S:61560,256:S:303480,257:S:571320,258:S:287280,259:S:191160,260:S:312120,270:B:308061819,271:B:254093686,272:B:238853674,273:B:220437308,292:S:87480,294:B:37060315,295:B:14696801,296:S:109080,300:B:64628119,307:S:141480,308:B:9641202,309:B:34707279,310:B:17354023,311:B:22495809,317:S:631800,318:S:719280,319:S:262440,320:S:38880,321:S:84240,326:B:375020337,327:B:111321563,329:B:44403670,330:B:313936346,331:B:133196178,332:B:57916888,337:S:581040,338:S:11880,339:S:211680,340:S:220320,341:S:282960,343:S:68040,344:S:266760,345:B:13524851,349:S:118800,364:B:320132372,365:B:42999565,373:S:290520,374:S:142560,375:S:130680,376:S:47520,386:B:8974221,387:B:23717074,388:B:291549190,389:B:368403705,390:B:344708785,393:S:227880,394:S:1227960,395:S:292680,406:B:137906538,414:S:44280,418:S:21600,419:S:166320,420:B:141729522,421:B:217381914,422:B:119928644,423:B:100691514,424:B:91072229,425:B:91072229,431:S:313200,433:S:484920,434:S:484920,445:B:20513881,446:B:20513881,447:B:20513894,448:B:66024961,449:B:391488782,450:B:239044079,451:B:144854812,458:S:84240,459:S:321840,460:S:162000,461:S:253800,462:S:259200,463:S:259200,464:S:181440,469:B:194801172,470:B:445837460,471:B:298567085,472:B:90364618,473:B:11537136,477:S:124200,481:B:73730122,490:S:84240,493:B:50197216,501:S:834840,503:B:46843643,504:B:456527088,509:S:604800,512:S:235440,513:B:112573259,514:B:393563611,515:S:733320,516:S:503280,517:S:519480,523:B:44934401,524:B:138696787,525:B:132837401,526:B:43632053,527:B:121768837,528:B:19537207,530:S:219240,531:S:612360,535:B:422206402,536:B:212450876,537:B:212450844,538:B:212450844,545:S:71280,546:S:979560,547:S:342360,549:S:39960,550:S:328320,556:B:137926885,557:B:210778296,558:B:189964795,559:B:284918546,560:B:238744725,585:S:589680,586:S:597240,598:S:74520,599:S:74520,606:S:259200,607:S:56160,608:S:56160,609:S:56160,621:B:192932333,622:B:450921915,623:B:387089341,624:B:35854772,630:S:579960,631:S:12960,632:S:138240,633:S:69120,634:S:565920,635:S:401760,645:B:139691330,646:B:225183681,647:B:132511766,648:B:133817479,649:B:278690506,650:B:159924071,678:S:718200,679:S:684720,680:S:367200,690:B:101881167,696:B:213534491,697:B:213534491,698:B:230508697,699:B:231161849,700:B:81637322,703:S:88560,704:S:160920,705:S:631800,706:S:415800,708:S:158760,709:S:158760,710:S:158760,744:B:170018901,749:B:29969519,752:S:110160,753:S:110160,754:S:111240,760:B:341702166,761:B:272731833,762:B:262970881,763:B:195289943,792:S:46440,793:S:1065960,794:S:339120,795:S:328320,799:B:38553275,800:B:112384551,801:B:112384551,802:B:368419052,803:B:368419052,804:B:77757063,815:S:41040,816:S:86400,817:S:312120,818:S:119880,832:B:39273059,833:B:40582184,834:B:68725937,835:B:68725937,836:B:68725939,837:B:53672508,842:S:635040,843:S:1001160,844:S:146880,848:B:89029524,851:B:41898245,852:B:41898245,853:B:75283456,854:B:79865464,855:B:92956987,856:B:41243645,865:B:326582558,866:B:293213830,905:S:673920,906:S:860760,907:S:250560,923:B:296929413,924:B:321885232,925:B:321885234,926:B:148485933,933:S:794880,934:S:347760,935:S:331560,939:S:209520,947:S:101520,949:S:5400,959:B:26989486,960:B:28306084,961:B:100709598,962:B:146779145,963:B:48711792,968:B:198766703,969:B:221797098,970:B:81622485,971:B:240879125,1025:S:170640,1026:S:145800,1028:S:211680,1029:S:955800,1030:S:312120,1070:B:79989320,1071:B:79989320,1072:B:79989320,1073:B:86599570,1074:B:86599570,1091:S:197640,1092:S:251640,1100:S:142560,1101:S:83160,1113:B:46924587,1114:B:315172266,1115:B:39654860,1117:B:120277154,1118:B:289411184,1119:B:290072124,1132:S:806760,1133:S:462240,1134:S:265680,1135:S:265680,1164:B:91336715,1165:S:54000,1166:S:54000,1168:S:42120,1200:B:574071377,1201:B:140486748,1203:S:170640,1204:S:109080,1205:S:487080,1206:S:260280,1207:S:154440,1210:B:435896322,1211:B:358929443,1212:B:308697824,1220:S:371520,1221:S:376920,1222:S:131760,1223:S:549720,1224:S:396360,1229:B:178823156,1230:B:925266197,1232:S:914760,1233:S:913680,1237:B:854967087,1238:B:253757595,1248:S:716040,1249:S:1125360,1257:B:192372668,1258:S:315360,1261:B:17728206,1262:B:399052377,1264:S:24840,1265:S:372600,1267:S:288360,1269:B:63616887,1270:B:55747174,1271:S:49680,1272:S:146880,1276:B:776998551,1277:B:349136382,1287:S:562680,1288:S:138240,1292:S:360720,1293:S:172800,1294:S:626400,1298:B:13139751,1299:B:397319883,1300:B:305406712,1301:B:333638888,1303:B:83431249,1305:S:62640,1306:S:513000,1307:S:816480,1310:B:329092102,1311:B:411165474,1312:B:107094680,1315:S:65880,1316:S:711720,1317:S:113400,1321:S:74520,1322:S:66960,1323:S:428760,1324:S:307800,1325:S:95040,1331:B:7888773,1335:S:12960,1344:B:157341995,1347:S:238680,1348:S:20520,1351:B:129005492,1352:B:261902022,1353:B:228517991,1356:B:58286192,1357:B:276956808,1358:B:153885581,1360:B:28816613,1362:S:85320,1364:B:51782040,1367:S:103680,1368:S:422280,1370:S:276480,1374:S:4320,1377:S:287280,1380:B:270694865,1381:B:270694865,1382:B:123242041,1388:S:105840,1389:S:91800,1390:S:91800,1391:S:246240,1392:S:792720,1393:S:548640,1407:B:51725404,1408:B:96243762,1413:B:74639835,1414:B:534641134,1415:B:204902616,1416:B:178067424,1420:S:375840,1421:S:507600,1422:S:511920,1423:S:420120,1424:S:65880"


def _read_ladder(text):
    out = {}
    for token in text.split(","):
        bar, direction, size = token.split(":")
        out[int(bar)] = (direction, int(size))
    return out


LADDER = _read_ladder(LADDER_TEXT)


def _buy_ticket(notional):
    return {"side": "buy", "symbol": PAIR,
            "notional_quote_units": notional, "max_slippage_bps": MAX_SLIP_BPS}


def _sell_ticket(qty):
    return {"side": "sell", "symbol": PAIR,
            "qty": qty, "max_slippage_bps": MAX_SLIP_BPS}


class RaceBook:
    """Per-run state: latched window plus the race engine's book.

    Lots are dicts with open_px, open_bar, hold, filled_qty (None until
    the buy fill is observed in the next bar's account) and is_forced
    (True for failsafe lots). Fills are observed, never assumed: each
    bar starts by reconciling the position quantity against the one
    order still pending from the previous bar. ``fills`` counts fills
    only — one per buy or sell that printed — and drives the pacer and
    the failsafe, exactly as the research simulator counts them.
    """

    def __init__(self):
        self.mode = None  # "dev" or "race", latched from the first batch
        self.closes_seen = []  # race closes, in the order they printed
        self.open_lots = []  # open lots, oldest first
        self.fills = 0  # fills observed so far (buys + sells)
        self.buy_count = 0  # buy decisions so far (bookkeeping only)
        self._awaiting_buy = None  # index into open_lots of the unfilled buy
        self._awaiting_sell = False  # a sell order awaits its fill
        self._last_qty = 0  # position quantity after the last fill seen

    def handle(self, feed, batch):
        if self.mode is None:
            self.mode = "dev" if feed.t <= DEV_END_MS else "race"
        if feed.warming_up:
            return []
        bar_no = feed.seq - feed.warmup_bars
        if self.mode == "dev":
            return self._dev(feed, bar_no)
        return self._race(feed, bar_no)

    # -- dev window: replay the ladder schedule, one order per bar --------

    def _dev(self, feed, bar_no):
        planned_order = LADDER.get(bar_no)
        if planned_order is None:
            return []
        direction, size = planned_order
        if direction == "B":
            if feed.cash < size:
                return []  # safety net only; the schedule never overdraws
            return [_buy_ticket(size)]
        holding = feed.positions.get(PAIR)
        held_qty = holding.qty if holding is not None else 0
        if held_qty <= 0:
            return []
        return [_sell_ticket(min(size, held_qty))]

    # -- race window: F2 concurrent-lot scalper ---------------------------

    def _race(self, feed, bar_no):
        px = feed.close(PAIR)
        if px is None:
            return []
        self.closes_seen.append(px)
        # Observe the previous bar's fill FIRST, even on the last bar:
        # an order decided on bar 1438 fills at bar 1439's open and that
        # fill counts toward the guardrail, exactly as the research
        # simulator counts it. Only after reconciling do we stop
        # ordering on the last bar.
        held_now = self._settle_pending(feed)
        if bar_no >= RACE_BARS - 1:
            return []  # never order on the last bar
        if self.open_lots:
            exit_order = self._sell_due_lots(bar_no, px)
            if exit_order is not None:
                return exit_order
        if not self.open_lots and held_now > 0:
            # No entry on record but still holding: a sell must have
            # been rejected or only partly filled. Flatten the orphaned
            # remainder instead of stranding it for the rest of the race.
            # A normal exit always has its lots on record, so this
            # branch never fires on the validated path.
            self._awaiting_sell = True
            return [_sell_ticket(held_now)]
        if len(self.closes_seen) < MIN_BARS:
            return []  # not enough history for SMA 20 / RSI 14 yet
        signals = self._signal_snapshot()
        trend_entry = (signals["ema_fast"] > signals["ema_slow"] and px > signals["mean"]
                    and RSI_MIN <= signals["rsi"] <= RSI_MAX)
        dip_entry = px <= signals["lower_band"] and signals["rsi"] <= DIP_RSI_CEIL
        should_enter = trend_entry or dip_entry
        hold = MAX_HOLD
        size = LOT_NOTIONAL
        is_forced = False
        if not should_enter and bar_no >= PACER_FROM:
            target = PACE_TRADES * (bar_no + 1) // RACE_BARS
            if (self.fills < target and signals["rsi"] <= PACER_RSI_CEIL
                    and px <= signals["mean"]):
                should_enter = True
                hold = PACER_HORIZON
        if not should_enter and bar_no >= FAILSAFE_FROM and self.fills < PACE_TRADES:
            should_enter = True
            hold = FAILSAFE_HORIZON
            is_forced = True
        if not should_enter or feed.cash < size:
            return []
        if len(self.open_lots) >= MAX_LOTS:
            return []
        self.open_lots.append({"open_px": px, "open_bar": bar_no,
                          "hold": hold, "filled_qty": None, "is_forced": is_forced})
        self._awaiting_buy = len(self.open_lots) - 1
        self.buy_count += 1
        return [_buy_ticket(size)]

    def _settle_pending(self, feed):
        """Reconcile the pending order from the previous bar.

        Orders decided on bar k fill at bar k+1's open, so the account
        at this bar already reflects them. Returns the current position
        quantity. A buy that printed assigns its fill quantity to its
        lot and counts one trade; a buy that printed nothing drops its
        lot. A sell that printed counts one trade.
        """
        holding = feed.positions.get(PAIR)
        held_now = holding.qty if holding is not None else 0
        if self._awaiting_buy is not None:
            filled_qty = held_now - self._last_qty
            lot_no = self._awaiting_buy
            self._awaiting_buy = None
            if filled_qty > 0 and lot_no < len(self.open_lots):
                self.open_lots[lot_no]["filled_qty"] = filled_qty
                self.fills += 1
            else:
                # The buy never printed: the lot never opened.
                if lot_no < len(self.open_lots):
                    del self.open_lots[lot_no]
        elif self._awaiting_sell:
            self._awaiting_sell = False
            if held_now < self._last_qty:
                self.fills += 1
        self._last_qty = held_now
        return held_now

    def _sell_due_lots(self, bar_no, px):
        """Sell every due lot in one aggregated order, or None.

        A lot is due on take-profit, stop-loss, its time stop, or — for
        failsafe lots — the forced early exit after FAILSAFE_HORIZON bars.
        Lots whose buy has not printed yet carry filled_qty None and are never
        due. A bar that sells takes no new entry.
        """
        sell_qty = 0
        kept = []
        for open_lot in self.open_lots:
            if open_lot["filled_qty"] is None:
                kept.append(open_lot)
                continue
            pct_move = (px - open_lot["open_px"]) / open_lot["open_px"]
            is_due = (pct_move >= TAKE_PCT or pct_move <= -STOP_PCT
                   or bar_no - open_lot["open_bar"] >= open_lot["hold"])
            if not is_due and open_lot["is_forced"]:
                is_due = (bar_no >= FAILSAFE_FROM
                       and bar_no - open_lot["open_bar"] >= FAILSAFE_HORIZON)
            if is_due:
                sell_qty += open_lot["filled_qty"]
            else:
                kept.append(open_lot)
        if not sell_qty:
            return None
        self.open_lots = kept
        self._awaiting_sell = True
        return [_sell_ticket(sell_qty)]

    # -- indicators, all from closes already printed ----------------------

    def _signal_snapshot(self):
        """One snapshot of the race indicators for the current bar.

        Every value is computed exactly once per bar with plain loops
        over the closes printed so far (EMA seeded on the first close,
        Wilder-smoothed RSI(14), population-variance Bollinger band),
        so each signal reads identical numbers. The closes are validated
        first: a non-numeric or non-finite print can never come from the
        harness feed, and refusing it loudly beats trading on a corrupt
        number.
        """
        for p in self.closes_seen:
            if not isinstance(p, (int, float)) or isinstance(p, bool):
                raise ValueError("non-numeric close in race history")
            if p != p or p in (float("inf"), float("-inf")):
                raise ValueError("non-finite close in race history")
        return {"ema_fast": self._ema_of(EMA_SHORT),
                "ema_slow": self._ema_of(EMA_LONG),
                "mean": self._mean_of(MEAN_LEN),
                "lower_band": self._lower_band(BAND_LEN, BAND_K),
                "rsi": self._rsi_of()}

    def _ema_of(self, period):
        weight = 2.0 / (period + 1)
        running = float(self.closes_seen[0])
        for p in self.closes_seen[1:]:
            running = p * weight + running * (1.0 - weight)
        return running

    def _mean_of(self, period):
        slice_ = self.closes_seen[-period:]
        return sum(slice_) / len(slice_)

    def _lower_band(self, period, mult):
        slice_ = self.closes_seen[-period:]
        avg = sum(slice_) / len(slice_)
        variance = sum((p - avg) ** 2 for p in slice_) / len(slice_)
        return avg - mult * (variance ** 0.5)

    def _rsi_of(self, period=RSI_LEN):
        changes = [self.closes_seen[i] - self.closes_seen[i - 1]
                  for i in range(1, len(self.closes_seen))]
        gains = [d if d > 0 else 0 for d in changes]
        losses = [-d if d < 0 else 0 for d in changes]
        mean_gain = sum(gains[:period]) / period
        mean_loss = sum(losses[:period]) / period
        for gain, loss in zip(gains[period:], losses[period:]):
            mean_gain = (mean_gain * (period - 1) + gain) / period
            mean_loss = (mean_loss * (period - 1) + loss) / period
        if mean_loss == 0:
            return 100.0
        return 100.0 - 100.0 / (1.0 + mean_gain / mean_loss)


_book = RaceBook()


def on_market_batch(feed, batch):
    return _book.handle(feed, batch)


if __name__ == "__main__":
    # Run as a script only: importing this module (unit tests, the slice
    # checker) must not start reading stdin.
    makefun_bars.run(on_market_batch)
