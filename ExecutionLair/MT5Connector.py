import logging

logger = logging.getLogger("tradingbot.mt5")


class MT5Connector:
    def __init__(self, account: int, password: str, server: str):
        import MetaTrader5 as mt5

        self._mt5 = mt5
        if not mt5.initialize():
            raise RuntimeError("initialize failed")
        authorized = mt5.login(account, password=password, server=server)
        if not authorized:
            mt5.shutdown()
            raise RuntimeError("login failed")
        logger.info("terminal session started")

    def send_market_order(self, symbol: str, direction: str, volume: float, sl=None, tp=None, magic=12345):
        mt5 = self._mt5
        if not mt5.symbol_select(symbol, True):
            logger.error("symbol select failed for %s", symbol)
            return {"ok": False, "retcode": None}

        info = mt5.symbol_info(symbol)
        tick = mt5.symbol_info_tick(symbol)
        if info is None or tick is None:
            logger.error("no symbol info for %s", symbol)
            return {"ok": False, "retcode": None}

        side = direction.lower()
        if side not in {"buy", "sell"}:
            return {"ok": False, "retcode": None}

        price = tick.ask if side == "buy" else tick.bid
        order_type = mt5.ORDER_TYPE_BUY if side == "buy" else mt5.ORDER_TYPE_SELL
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": float(volume),
            "type": order_type,
            "price": price,
            "sl": sl or 0.0,
            "tp": tp or 0.0,
            "deviation": 20,
            "magic": magic,
            "comment": "tradingbot",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": self._filling(info),
        }
        result = mt5.order_send(request)
        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            code = None if result is None else result.retcode
            logger.error("order rejected for %s retcode=%s", symbol, code)
            return {"ok": False, "retcode": code}
        logger.info("order filled %s %s volume=%s", symbol, side, volume)
        return {"ok": True, "retcode": result.retcode}

    def close_all_positions(self, symbol: str | None = None) -> int:
        mt5 = self._mt5
        positions = mt5.positions_get(symbol=symbol) if symbol else mt5.positions_get()
        if not positions:
            return 0
        closed = 0
        for position in positions:
            close_type = mt5.ORDER_TYPE_SELL if position.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
            tick = mt5.symbol_info_tick(position.symbol)
            if tick is None:
                continue
            price = tick.bid if position.type == mt5.ORDER_TYPE_BUY else tick.ask
            info = mt5.symbol_info(position.symbol)
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": position.symbol,
                "volume": position.volume,
                "type": close_type,
                "position": position.ticket,
                "price": price,
                "deviation": 20,
                "magic": position.magic,
                "comment": "tradingbot-close",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": self._filling(info) if info else mt5.ORDER_FILLING_RETURN,
            }
            result = mt5.order_send(request)
            if result is not None and result.retcode == mt5.TRADE_RETCODE_DONE:
                closed += 1
            else:
                code = None if result is None else result.retcode
                logger.error("close rejected for %s retcode=%s", position.symbol, code)
        return closed

    def shutdown(self) -> None:
        self._mt5.shutdown()
        logger.info("terminal session closed")

    @staticmethod
    def _filling(info) -> int:
        import MetaTrader5 as mt5

        mode = getattr(info, "filling_mode", 0) or 0
        if mode & 1:
            return mt5.ORDER_FILLING_FOK
        if mode & 2:
            return mt5.ORDER_FILLING_IOC
        return mt5.ORDER_FILLING_RETURN
