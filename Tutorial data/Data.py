import pandas as pd 
from sklearn.linear_model import LinearRegression
from pathlib import Path

###==================== read files and extract features====================
base = Path(__file__).resolve().parent
book = pd.read_csv(base / "prices_round_0_day_-1.csv", sep=";")
trades = pd.read_csv(base / "trades_round_0_day_-1.csv", sep=";")

if "symbol" in trades.columns and "product" not in trades.columns:
    trades = trades.rename(columns={"symbol": "product"})

#feature 1: spread
book["spread"] = book["ask_price_1"] - book["bid_price_1"]

#feature 2: imbalance (higher suggests order flow -> buy)
book["imbalance"] = (
    (book["bid_volume_1"] - book["ask_volume_1"]) /
    (book["bid_volume_1"] + book["ask_volume_1"])
)

#feature 3: microprice (weighted price, higher suggests order flow -> buy)
book["microprice"] = (
    book["ask_price_1"] * book["bid_volume_1"] +
    book["bid_price_1"] * book["ask_volume_1"]
) / (book["bid_volume_1"] + book["ask_volume_1"])

#feature 3: micro_dev (dev of weighted price from mid, higher suggests order flow -> buy)
book["micro_dev"] = book["microprice"] - book["mid_price"]

top_book = book[[
    "timestamp", "product",
    "bid_price_1", "ask_price_1", "mid_price"
]].copy()

trades = trades.merge(
    top_book,
    on=["timestamp", "product"],
    how="left"
)

trades["trade_sign"] = 0
trades.loc[trades["price"] == trades["ask_price_1"], "trade_sign"] = 1
trades.loc[trades["price"] == trades["bid_price_1"], "trade_sign"] = -1

#feature 4: signed_quantity (from trades, higher suggests trade flow -> buy)
trades["signed_quantity"] = trades["trade_sign"] * trades["quantity"]

book = book.merge(
    trades[["timestamp", "product", "signed_quantity"]],
    on=["timestamp", "product"],
    how="left"
)

book["signed_quantity"] = book["signed_quantity"].fillna(0)

#features: slow features
g = book.groupby("product")
book["imb_rolling_5"] = g["imbalance"].transform(lambda s: s.rolling(5).mean())
book["sq_rolling_5"] = g["signed_quantity"].transform(lambda s: s.rolling(5).sum())
book["ret_5"] = g["mid_price"].diff(5)
book["mid_ma_20"] = g["mid_price"].transform(lambda s: s.rolling(20).mean())
book["mid_minus_ma20"] = book["mid_price"] - book["mid_ma_20"]


#target: 
book["future_mid_change"] = (
    book.groupby("product")["mid_price"].shift(-1) - book["mid_price"]
)

def future_mean(s, h):
    return sum(s.shift(-i) for i in range(1, h + 1)) / h

#target: 5-step mean
book["fair_5"] = book.groupby("product")["mid_price"].transform(lambda s: future_mean(s, 5))
book["fair_5_minus_mid"] = book["fair_5"] - book["mid_price"]

###==================== statistics of features====================
cols = ["spread", "mid_price", "micro_dev", "imbalance", "signed_quantity", "future_mid_change", "ret_5", "mid_ma_20", "imb_rolling_5"]

for p in book["product"].unique():
    print("\n====", p, "====")
    tmp = book[book["product"] == p]
    print(tmp[cols].describe())

###==================== statistics of slow features ====================
slow_cols = ["ret_5", "mid_ma_20", "imb_rolling_5"]

for p in book["product"].unique():
    print("\n====", p, "slow features statistics ====")
    tmp = book[book["product"] == p]
    print(tmp[slow_cols].describe())

###==================== corr of features and target====================
features = ["spread", "micro_dev", "imbalance", "signed_quantity", "ret_5", "mid_ma_20", "imb_rolling_5"]

for p in book["product"].unique():
    print("\n====", p, "feature vs future_mid_change ====")
    tmp = book[book["product"] == p]
    print(tmp[features + ["future_mid_change"]].corr()["future_mid_change"].drop("future_mid_change"))

for p in book["product"].unique():
    print("\n====", p, "micro_dev sign bins ====")
    tmp = book[book["product"] == p].dropna(subset=["micro_dev", "future_mid_change"]).copy()

    tmp["micro_sign"] = "zero"
    tmp.loc[tmp["micro_dev"] > 0, "micro_sign"] = "positive"
    tmp.loc[tmp["micro_dev"] < 0, "micro_sign"] = "negative"

    print(tmp.groupby("micro_sign", observed=False)["future_mid_change"].mean())
    print(tmp["micro_sign"].value_counts())

###==================== corr of slow features vs future_mid_change ====================
slow_features = ["ret_5", "mid_ma_20", "imb_rolling_5"]

for p in book["product"].unique():
    print("\n====", p, "slow features vs future_mid_change ====")
    tmp = book[book["product"] == p]
    print(
        tmp[slow_features + ["future_mid_change"]]
        .corr()["future_mid_change"]
        .drop("future_mid_change")
    )

###==================== LR predict target ====================
#X = mircro_dev
for p in book["product"].unique():
    tmp = book[book["product"] == p].dropna(subset=["micro_dev", "future_mid_change"]).copy()

    X = tmp[["micro_dev"]]
    y = tmp["future_mid_change"]

    model = LinearRegression()
    model.fit(X, y)

    tmp["pred_future_mid_change"] = model.predict(X)

    print("\n====", p, "====")
    print("intercept:", model.intercept_)
    print("coef:", model.coef_[0])
    print("R^2:", model.score(X, y))

#X = mircro_dev, spread
for p in book["product"].unique():
    tmp = book[book["product"] == p].dropna(subset=["micro_dev", "spread", "future_mid_change"]).copy()

    X = tmp[["micro_dev", "spread"]]
    y = tmp["future_mid_change"]

    model = LinearRegression()
    model.fit(X, y)

    tmp["pred_future_mid_change"] = model.predict(X)

    print("\n====", p, "====")
    print("intercept:", model.intercept_)
    print("coef:", dict(zip(X.columns, model.coef_)))
    print("R^2:", model.score(X, y))

#X = mircro_dev, imbalance
for p in book["product"].unique():
    tmp = book[book["product"] == p].dropna(subset=["micro_dev", "imbalance", "future_mid_change"]).copy()

    X = tmp[["micro_dev", "imbalance"]]
    y = tmp["future_mid_change"]

    model = LinearRegression()
    model.fit(X, y)

    tmp["pred_future_mid_change"] = model.predict(X)

    print("\n====", p, "====")
    print("intercept:", model.intercept_)
    print("coef:", dict(zip(X.columns, model.coef_)))
    print("R^2:", model.score(X, y))


###==================== LR predict future_mid_change ====================
for p in book["product"].unique():
    tmp = book[book["product"] == p].dropna(
        subset=["micro_dev", "ret_5", "imb_rolling_5", "future_mid_change"]
    ).copy()

    X = tmp[["micro_dev", "ret_5", "imb_rolling_5"]]
    y = tmp["future_mid_change"]

    model = LinearRegression()
    model.fit(X, y)

    print("\n====", p, "micro_dev + ret_5 + imb_rolling_5 ==== future_mid_change")
    print("intercept:", model.intercept_)
    print("coef:", dict(zip(X.columns, model.coef_)))
    print("R^2:", model.score(X, y))

###==================== LR predict fair_5_minus_mid ====================
for p in book["product"].unique():
    tmp = book[book["product"] == p].dropna(
        subset=["micro_dev", "ret_5", "imb_rolling_5", "fair_5_minus_mid"]
    ).copy()

    X = tmp[["micro_dev", "ret_5", "imb_rolling_5"]]
    y = tmp["fair_5_minus_mid"]

    model = LinearRegression()
    model.fit(X, y)

    print("\n====", p, "micro_dev + ret_5 + imb_rolling_5 ==== fair_5_minus_mid")
    print("intercept:", model.intercept_)
    print("coef:", dict(zip(X.columns, model.coef_)))
    print("R^2:", model.score(X, y))