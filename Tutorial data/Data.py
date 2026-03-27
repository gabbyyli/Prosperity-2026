import pandas as pd 
from sklearn.linear_model import LinearRegression
###====================1. read files and extract features====================
book = pd.read_csv("prices_round_0_day_-1.csv", sep=";")
trades = pd.read_csv("trades_round_0_day_-1.csv", sep=";")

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

#target: 
book["future_mid_change"] = (
    book.groupby("product")["mid_price"].shift(-1) - book["mid_price"]
)

###====================2. statistics of features====================
cols = ["spread", "mid_price", "micro_dev", "imbalance", "signed_quantity", "future_mid_change"]

for p in book["product"].unique():
    print("\n====", p, "====")
    tmp = book[book["product"] == p]
    print(tmp[cols].describe())

###====================3. correlations of features and target====================
features = ["spread", "micro_dev", "imbalance", "signed_quantity"]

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

###====================4. LR predict target ====================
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