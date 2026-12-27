import json
import sys
import pandas as pd
import re
from decimal import Decimal, getcontext, ROUND_HALF_UP
import os
import shutil
import dotenv
import mysql.connector as mysql
from mysql.connector import FieldFlag, FieldType
from pymongo import MongoClient

import warnings

warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", category=FutureWarning)

dotenv.load_dotenv()

#We will use MongoDB to read the receipts
client = MongoClient(f'mongodb://{os.getenv('SUPERMARKET_MONGO_HOST')}:{os.getenv('SUPERMARKET_MONGO_PORT')}/')
db = client['sklavenitis']

#=================================================================================================

def source_sql(cur, filename):
    with open(filename, "r") as f:
        queries = f.read().split(";")

        for query in queries:
            if query.strip():
                cur.execute(query)

#=================================================================================================

def verify_prices(df: pd.DataFrame):
    for row in df.iterrows():
        data = row[1]

        #Get the total amount spent
        total = Decimal(data["cash"]) + Decimal(data["card"]) + Decimal(data["redeem"]) - Decimal(data["cash_change"])

        #Sum up the cost of all the items
        items = data["purchased"]

        if items.empty: #Unknown purchase data
            continue

        sum_of_prices = Decimal()

        for item in items.iterrows():
            local_value = Decimal(item[1]["price"]) * Decimal(item[1]["quantity"])
            sum_of_prices += local_value.quantize(Decimal("0.01"), ROUND_HALF_UP)

        #Subtract vouchers
        sum_of_prices -= (0 if pd.isna(data["vouchers"]) else Decimal(data["vouchers"]*6))

        #Subtract gift
        gifts = data["gifts"] if "gifts" in data.index else None

        if isinstance(gifts, pd.DataFrame):
            for gift in gifts.iterrows():
                sum_of_prices -= Decimal(gift[1]["quantity"]) * Decimal(items.loc[items["product"] == gift[1]["product"], "price"].item())

        #Subtract discounts
        discounts = data["discounts"] if "discounts" in data.index else None

        if isinstance(discounts, pd.DataFrame):
            for discount in discounts.iterrows():
                sum_of_prices -= Decimal(discount[1]["amount"])  * Decimal(items.loc[items["product"] == discount[1]["product"], "quantity"].item())

        #Compare
        if str(total) != str(sum_of_prices):
            print(f"ERROR at {data['date']}\nSum: {sum_of_prices}\nWritten Value: {total}\nMissing: {total - sum_of_prices}\n")

#=================================================================================================

def verify_units(df: pd.DataFrame):
    for row in df.iterrows():
        row = row[1]

        items = row["purchased"]

        for item in items.iterrows():
            item = item[1]

            if re.match(r"^\d+\.\d+$", item["quantity"]):
                if item["measured_in"] != "kilograms":
                    print(f"UNIT ERROR at purchase {row['date']}, item {item['product']}")
            else:
                if item["measured_in"] != "units":
                    print(f"UNIT ERROR at purchase {row['date']}, item {item['product']}")

#=================================================================================================
                    
def set_value(my_dict, key, val):
    my_dict[key] = val


#MAIN
#=================================================================================================
if __name__ == "__main__":

    #Connect to the database
    conn = mysql.connect(
        host = os.getenv('SUPERMARKET_MYSQL_HOST'),
        port = os.getenv('SUPERMARKET_MYSQL_PORT'),
        user = os.getenv('SUPERMARKET_DB_USER'),
        password = os.getenv('SUPERMARKET_DB_PASSWORD'),
        database = os.getenv('SUPERMARKET_DB_NAME'),
        charset="utf8mb4",
        use_unicode=True
    )

    cur = conn.cursor(named_tuple=True)

    #Recreate tables
    source_sql(cur, "SQL/create.sql")

    #Load data
    #~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    json_data = None
    default_values = None
    supermarkets = None

    with open("data/default_values.json", "r", encoding="utf-8") as f:
        default_values = json.load(f)

    with open("data/supermarkets.json", "r", encoding="utf-8") as f:
        supermarkets = json.load(f)

    '''
    with open("json_data/receipts.json", "r", encoding="utf-8") as f:
        json_data = json.load(f)
    '''

    json_data = list(db['receipts'].find())

    #Create the supermarkets
    #~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

    supermarket_data = []

    for super in supermarkets:
        supermarket_data.append((super["phone"], super["city"], super["street"], super["number"]))

    cur.executemany("INSERT INTO supermarket VALUES (%s, %s, %s, %s)", supermarket_data)

    #Initialize the DataFrame:
    #~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    df = pd.DataFrame(json_data)

    df["purchased"] = df["purchased"].apply(lambda x: pd.DataFrame(x))

    if "gifts" in df.columns:
        gift_mask = ~df["gifts"].isna()
        df.loc[gift_mask, "gifts"] = df.loc[gift_mask, "gifts"].apply(lambda x: pd.DataFrame(x))

    if "discounts" in df.columns:
        discount_mask = ~df["discounts"].isna()
        df.loc[discount_mask, "discounts"] = df.loc[discount_mask, "discounts"].apply(lambda x: pd.DataFrame(x))
    
    reg = re.compile(r".*(?:SIG=|DocViewer/)([.\d\w-]*)$")

    
    df["qr_code"] = df["qr_code"].map(lambda x: re.search(reg, x).group(1) if x and pd.notna(x) else None)

    #Check data integrity
   #~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
    verify_prices(df)
    verify_units(df)

    df.drop(columns=["purchased", "gifts", "discounts"], inplace=True, errors="ignore")

    #~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

    items_df = pd.json_normalize(json_data, record_path="purchased", meta="date")

    price_history_table = []
    purchased_product_table = pd.DataFrame(columns=["product", "date", "quantity"])
    product_table = []

    multiple_names = {}
    multiple_codes = {}

    #For products that are measures in kilograms, only keep the first 7 digits
    #Digits 8 to 13 must all be zero

    items_df.loc[items_df["measured_in"] == "kilograms", "product"] = items_df.loc[items_df["measured_in"] == "kilograms", "product"].apply(lambda x: x[:7] + "000000")

    code_mapping = {}

    #For some reason, there are items with same name but different codes
    #Keep the most recent code
    #===================================================================================================

    for name, data in items_df.groupby("name"):

        code_list = data["product"].drop_duplicates().to_list()

        if len(code_list) > 1:
            multiple_codes[name] = code_list

        recent_code = data[["product", "date"]].sort_values(by="date", ascending=False).reset_index(drop=True).iloc[0]["product"]
        items_df.loc[items_df["name"] == name, "product"] = data["product"].apply(lambda x: (set_value(code_mapping, x, recent_code) if x != recent_code else None, recent_code)[1])   

    #Create table data for product, price_history, purchased_product
    #Also keep most recent name for given code
    #======================================================================================================
        
    num_purchased_products = 0
        
    for product, data in items_df.groupby("product"):

        data.sort_values(by="date", inplace=True, ascending=True)

        #See which products have multiple names
        #Keep most recent name

        name_list = data["name"].drop_duplicates().to_list()

        if len(name_list) > 1:
            multiple_names[product] = name_list
        
        recent_name = data[["name", "date"]].sort_values(by="date", ascending=False).reset_index(drop=True).iloc[0]["name"]
        data["name"] = data["name"].apply(lambda x: recent_name)

        #Product list
        product_table.append([product, recent_name, data.iloc[0]["measured_in"]])
        
        previous_price = None

        #Purchased product list
        for row in data.iterrows():
            row = row[1]

            #Check if product already exists for this date

            query = purchased_product_table.loc[(purchased_product_table["date"] == row["date"]) & (purchased_product_table["product"] == product)]

            if query.empty: #Haven't purchased this item during the current session
                purchased_product_table.loc[num_purchased_products] = [product, row["date"], row["quantity"]]
                num_purchased_products += 1

            else: #You need to add quantity
                existing_quantity = Decimal(purchased_product_table.loc[(purchased_product_table["date"] == row["date"]) & (purchased_product_table["product"] == product), "quantity"].item())

                new_quantity = existing_quantity + Decimal(row["quantity"])

                purchased_product_table.loc[(purchased_product_table["date"] == row["date"]) & (purchased_product_table["product"] == product), "quantity"] = str(new_quantity)

            #Extract price history
            
            if (previous_price is None) or (row["price"] != previous_price):
                previous_price = row["price"]
                price_history_table.append([product, row["date"], row["price"]])

    purchased_product_table = purchased_product_table.values.tolist()

    #Purchase data
    #====================================================================================================
    purchase_data = []

    for purchase in json_data:
        date = purchase["date"]

        #Purchase
        purchase_data.append([
            purchase["date"],
            (purchase["supermarket"] if "supermarket" in purchase else default_values["supermarket_phone"]),
            purchase["checkout"],
            purchase["handler"],
            purchase["card"],
            purchase["cash"],
            purchase["cash_change"],
            purchase["redeem"],
            purchase["reward"],
            (purchase["vouchers"] if "vouchers" in purchase else 0),
            purchase["bag_fee"],
            (re.search(reg, purchase["qr_code"]).group(1) if purchase["qr_code"] else None)
        ])

    #Gifts
    #========================================================================================
        
    gifts_table = []
    gift_data = [{"date": item["date"], "gifts": item.get("gifts", None)} for item in json_data]

    gifts_df = pd.json_normalize(gift_data, record_path="gifts", meta="date")

    if not gifts_df.empty:
        #There is a chance these product codes were changed
        #Consult the mapping
        gifts_df["product"] = gifts_df["product"].apply(lambda x: x if code_mapping.get(x, None) is None else code_mapping[x])

        #Reorder
        gifts_df = gifts_df[["product", "date", "quantity"]]
        
        gifts_table = gifts_df.values.tolist()

    #Discounts
    #========================================================================================
        
    discount_table = []
    discount_data = [{"date": item["date"], "discounts": item.get("discounts", None)} for item in json_data]
    discount_df = pd.json_normalize(discount_data, record_path="discounts", meta="date")

    if not discount_df.empty:
        #There is a chance these product codes were changed
        #Consult the mapping
        discount_df["product"] = discount_df["product"].apply(lambda x: x if code_mapping.get(x, None) is None else code_mapping[x])

        #Reorder
        discount_df = discount_df[["product", "date", "amount"]]
        
        discount_table = discount_df.values.tolist()

    #Create debug files
    #=========================================================================================
    def list_to_dict(l) -> dict:
        ret = {}

        for i, item in enumerate(l):
            ret[str(i)] = item

        return ret

    db.drop_collection("multiple_names")
    if multiple_names:
        db["multiple_names"].insert_many(list(map(lambda x: {"_id": x[0], "data": x[1]}, multiple_names.items())))

    db.drop_collection("multiple_codes")
    if multiple_codes:
        db["multiple_codes"].insert_many(list(map(lambda x: {"_id": x[0], "data": x[1]}, multiple_codes.items())))

    db.drop_collection("code_mapping")
    db["code_mapping"].insert_one(code_mapping)

    #Insert into database
    #================================================================================================

    cur.executemany("INSERT INTO product VALUES (%s, %s, %s)", product_table)
    cur.executemany("INSERT INTO price_history VALUES (%s, %s, %s)", price_history_table)
    cur.executemany("INSERT INTO purchase VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)", purchase_data)
    cur.executemany("INSERT INTO purchased_product VALUES (%s, %s, %s)", purchased_product_table)
    cur.executemany("INSERT INTO gift VALUES (%s, %s, %s)", gifts_table)
    cur.executemany("INSERT INTO discount VALUES (%s, %s, %s)", discount_table)

    conn.commit()

    cur.close()
    conn.close()
