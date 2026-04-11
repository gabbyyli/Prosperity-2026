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
        
        mid = prod_market["mid"]
        imbalance = prod_market["imbalance"]
        
        if mid is not None:
            prod_cache["mid_history"].append(mid)
            prod_cache["mid_history"] = prod_cache["mid_history"][-20:]

            prod_cache["imb_history"].append(imbalance)
            prod_cache["imb_history"] = prod_cache["imb_history"][-5:]

        prod_cache["last_timestamp"] = timestamp

    def dump_cache(self, cache: dict) -> str:
        return json.dumps(cache)

    # ==================== Load prod_market data from state ====================

    def load_data_from_state(self, state: TradingState, product: str, order_depth: OrderDepth) -> dict:
        buy_orders = order_depth.buy_orders
        sell_orders = order_depth.sell_orders

        best_bid = max(buy_orders.keys()) if buy_orders else None
        best_ask = min(sell_orders.keys()) if sell_orders else None

        bid_vol = buy_orders[best_bid] if best_bid is not None else 0
        ask_vol = -sell_orders[best_ask] if best_ask is not None else 0   # keep positive

        position = state.position.get(product, 0)

        # mid
        if best_bid is not None and best_ask is not None:
            mid = (best_bid + best_ask) / 2
        elif best_bid is not None:
            mid = best_bid
        elif best_ask is not None:
            mid = best_ask
        else:
            mid = None

        # imbalance / micro
        total_best_vol = bid_vol + ask_vol

        if total_best_vol > 0 and best_bid is not None and best_ask is not None:
            imbalance = (bid_vol - ask_vol) / total_best_vol
            micro = (bid_vol * best_ask + ask_vol * best_bid) / total_best_vol
            micro_dev = micro - mid
        else:
            imbalance = 0.0
            micro = mid
            micro_dev = 0.0

        return {
            "best_bid": best_bid,
            "best_ask": best_ask,
            "bid_vol": bid_vol,
            "ask_vol": ask_vol,
            "mid": mid,
            "micro": micro,
            "imbalance": imbalance,
            "micro_dev": micro_dev,
            "position": position,
            "has_bid": best_bid is not None,
            "has_ask": best_ask is not None,  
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
        alpha = self.compute_alpha(product, features)

        params = self.PARAMS[product]
        inv_lambda = params.get("inv_lambda", 0.0)

        if product == "EMERALDS":
            fair = params.get("fair_value", 10000)
            return fair + alpha - inv_lambda * position

        if product == "TOMATOES":
            mid = prod_market["mid"]
            if mid is None:
                return None
            return mid + alpha - inv_lambda * position

        mid = prod_market["mid"]
        if mid is None:
            return None
        return mid + alpha - inv_lambda * position
    #TODO: Implement these
    
    def take_orders(self, product: str, prod_market: dict, res_price: float) -> (list, int):
        params = self.PARAMS[product]
        thres = params["take_threshold"]
        pos_limit = params["position_limit"]

        orders = []

        position = prod_market["position"]
        best_bid = prod_market["best_bid"]
        best_ask = prod_market["best_ask"]
        bid_vol = prod_market["bid_vol"]
        ask_vol = prod_market["ask_vol"]
        curr_pos = position

        if best_bid > res_price + thres:
            sell_qty = min(bid_vol, position + pos_limit)
            if sell_qty > 0:
                orders.append(Order(product, best_bid, -sell_qty))
                curr_pos -= sell_qty

        if best_ask < res_price - thres:
            buy_qty = min(ask_vol, pos_limit - position)
            if buy_qty > 0:
                orders.append(Order(product, best_ask, buy_qty))
                curr_pos += buy_qty

        return orders, curr_pos
    
    def make_orders(self, product: str, prod_market: dict, res_price: float) -> (list, int):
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


            self.update_cache(cache, product, time, prod_market)

            features = self.compute_features(cache, product, prod_market)

            #TODO: stradegy here
            alpha = self.compute_alpha(product, features)
            res_price = self.compute_res_price(product, prod_market, features)
            if res_price is not None:
                orders += self.take_orders(product, prod_market, res_price)

            result[product] = orders


        traderData = self.dump_cache(cache)

        conversions = 0

        return result, conversions, traderData