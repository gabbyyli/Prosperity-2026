from datamodel import OrderDepth, UserId, TradingState, Order
from typing import List, Dict
import string
import json


class Trader:
    # ==================== Parameters ====================

    PARAMS = {
    "EMERALDS": {
        "take_threshold": 1.5, #edit
        "inv_lambda": 0.1, #edit
        "position_limit": 80,
        "fair": 10000, #given
        },
    "TOMATOES": {
        "take_threshold": 2.5, #edit
        "inv_lambda": 0.08, #edit
        "position_limit": 80, #given
        },
    }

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

    def update_cache(self, cache:dict, product:str, timestamp:int, prod_market: dict):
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
        
        prod_cache["mid_history"].append(prod_market["mid"])
        prod_cache["imb_history"].append(prod_market["imbalance"])

        prod_cache["mid_history"] = prod_cache["mid_history"][-20:]
        prod_cache["imb_history"] = prod_cache["imb_history"][-5:]

        prod_cache["timestamp"] = timestamp

    def dump_cache(self, cache: dict) -> str:
        return json.dumps(cache)

    # ==================== Load prod_market data from state ====================

    def load_data_from_state(self, state: TradingState, product: str, order_depth: OrderDepth) -> dict:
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
        } #prod_market

    # ==================== Compute features ====================
    def compute_features(self, cache: dict, product: str, prod_market: dict) -> dict:
        prod_cache = cache[product]
        mid_hist = prod_cache["mid_history"]
        imb_hist = prod_cache["imb_history"]

        ret_5 = mid_hist[-1] - mid_hist[-6] if len(mid_hist) >= 6 else 0.0
        mid_ma_20 = sum(mid_hist) / len(mid_hist) if mid_hist else prod_market["mid"]
        imb_rolling_5 = sum(imb_hist) / len(imb_hist) if imb_hist else prod_market["imbalance"]

        return {
            "micro_dev": prod_market["micro_dev"],
            "ret_5": ret_5,
            "mid_ma_20": mid_ma_20,
            "imb_rolling_5": imb_rolling_5,
        }
    
    # ==================== Compute reservation price ====================
    def compute_alpha(self, product: str, features: dict) -> float:
        if product == "EMERALDS":
            return 0.0
        elif product == "TOMATOES": #Edit this
            return (
                -0.0138
                + 1.1289 * features["micro_dev"]
                - 0.2123 * features["ret_5"]
                + 0.1902 * features["imb_rolling_5"]
            )
        return 0.0
    
    def compute_res_price(self, product: str, prod_market: dict, features: dict) -> float:
        position = prod_market["position"]
        inv_lambda = 0.0
        alpha = self.compute_alpha(product, features)

        if product == "EMERALDS":
            fair = 10000
            return fair + alpha - inv_lambda * position

        elif product == "TOMATOES":
            return prod_market["mid"] + alpha - inv_lambda * position

        return prod_market["mid"]
    #TODO: Implement these
    
    def take_orders(self, product: str, prod_market: dict, res_price: float):
        params = self.PARAMS[product]
        thres = params["take_threshold"]
        pos_limit = params["position_limit"]

        orders = []

        position = prod_market["position"]
        best_bid = prod_market["best_bid"]
        best_ask = prod_market["best_ask"]
        bid_vol = prod_market["bid_vol"]
        ask_vol = prod_market["ask_vol"]

        if best_bid > res_price + thres:
            sell_qty = min(bid_vol, position + pos_limit)
            if sell_qty > 0:
                orders.append(Order(product, best_bid, -sell_qty))

        if best_ask < res_price - thres:
            buy_qty = min(ask_vol, pos_limit - position)
            if buy_qty > 0:
                orders.append(Order(product, best_ask, buy_qty))

        return orders
    
    def make_orders(self, product: str, prod_market: dict, res_price: float):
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

            prod_market = self.load_data_from_state(state, product, order_depth)

            if prod_market is None:
                result[product] = orders
                continue

            self.update_cache(cache, product, time, prod_market)

            features = self.compute_features(cache, product, prod_market)

            #TODO: stradegy here
            alpha = self.compute_alpha(product, features)
            res_price = self.compute_res_price(product, prod_market, features)
            orders += self.take_orders(product, prod_market, res_price)


        traderData = self.dump_cache(cache)

        conversions = 0

        return result, conversions, traderData