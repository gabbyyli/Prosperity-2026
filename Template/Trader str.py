from datamodel import OrderDepth, UserId, TradingState, Order
from typing import List, Dict
import string
import json


class Trader:

    # ==================== Download cache, initiate, update, and dump ====================

    def load_cache_from_state(self, state: TradingState) -> dict:
        """
        cache[product] = {
                "last_timestamp": int
                "mid_history": []*20
                "imb_history": []*5
            }
        """
        if state.traderData:
            return json.loads(state.traderData)
        return {}

    def init_product_cache(self, cache: dict, product: str) -> None:
        if product not in cache:
            cache[product] = {
                "last_timestamp": None,
                "mid_history": [],
                "imb_history": [],
            }

    def update_cache(self, cache:dict, product:str, timestamp:int, market: dict):
        """
        cache[product] = {
                "last_timestamp": int
                "mid_history": []*20
                "imb_history": []*5
            }
        """
        self.init_product_cache(cache, product)
        prod_cache = cache[product]

        if prod_cache["last_timestamp"] == timestamp:
            return
        
        prod_cache["mid_history"].append(market["mid"])
        prod_cache["imb_history"].append(market["imbalance"])

        prod_cache["mid_history"] = prod_cache["mid_history"][-20:]
        prod_cache["imb_history"] = prod_cache["imb_history"][-5:]

        prod_cache["timestamp"] = timestamp

    def dump_cache(self, cache: dict) -> str:
        return json.dumps(cache)

    # ==================== Load market data from state ====================

    def load_data_from_state(self, state: TradingState, product: str, order_depth: OrderDepth):
        if not order_depth.buy_orders or not order_depth.sell_orders:
            return None
        best_bid = max(order_depth.buy_orders.keys())

        best_ask = min(order_depth.sell_orders.keys())

        best_bid_vol = order_depth.buy_orders[best_bid]

        best_ask_vol = -order_depth.sell_orders[best_ask]

        mid = (best_ask + best_bid)/2

        total_best_vol = best_ask_vol + best_bid_vol

        imbalance = (best_bid_vol - best_ask_vol)/total_best_vol if total_best_vol != 0 else 0.0

        micro = (best_bid_vol*best_ask + best_ask_vol*best_bid)/total_best_vol if total_best_vol != 0 else mid

        micro_dev = micro - mid

        position = state.position.get(product, 0)

        return {
            "best_bid": best_bid,
            "best_ask": best_ask,
            "bid_vol": best_bid_vol,
            "ask_vol": best_ask_vol,
            "mid": mid,
            "imbalance": imbalance,
            "micro_dev": micro_dev,
            "position": position,
        }

    # ==================== Compute features ====================
    def compute_features(self, cache: dict, product: str, market: dict) -> dict:
        prod_cache = cache[product]
        mid_hist = prod_cache["mid_history"]
        imb_hist = prod_cache["imb_history"]

        ret_5 = mid_hist[-1] - mid_hist[-6] if len(mid_hist) >= 6 else 0.0
        mid_ma_20 = sum(mid_hist) / len(mid_hist) if mid_hist else market["mid"]
        imb_rolling_5 = sum(imb_hist) / len(imb_hist) if imb_hist else market["imbalance"]

        return {
            "micro_dev": market["micro_dev"],
            "ret_5": ret_5,
            "mid_ma_20": mid_ma_20,
            "imb_rolling_5": imb_rolling_5,
        }

    #TODO: Implement these
    def emerald_take(self, state: TradingState):
        return 
    
    def emerald_make(self, state: TradingState):
        return 
    
    def tomatoes_take(self, state: TradingState):
        return 
    
    def tomatoes_make(self, state: TradingState):
        return 
    
    
    def run(self, state: TradingState):
        """Only method required. It takes all buy and sell orders for all
        symbols as an input, and outputs a list of orders to be sent."""

        print("traderData: " + state.traderData)
        print("Observations: " + str(state.observations))

        result = {}

        time = state.timestamp

        cache = self.load_cache_from_state(state)

        for product, order_depth in state.order_depths.items():
            orders: List[Order] = []

            market = self.load_data_from_state(state, product, order_depth)

            if market is None:
                result[product] = orders
                continue

            self.update_cache(cache, product, time, market)

            features = self.compute_features(cache, product, market)

            #TODO: stradegy

        traderData = self.dump_cache(cache)

        conversions = 0

        return result, conversions, traderData