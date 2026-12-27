from bs4 import BeautifulSoup
import re
import quopri
from collections import namedtuple
from decimal import Decimal, getcontext
from datetime import datetime
import json
import mysql.connector as mysql
import sys
import dotenv
from pymongo import MongoClient
import os

dotenv.load_dotenv()

#We will use MongoDB to write the new receipt
client = MongoClient(f'mongodb://{os.getenv('SUPERMARKET_MONGO_HOST')}:{os.getenv('SUPERMARKET_MONGO_PORT')}/')
db = client['sklavenitis']

#Set decimal precision
getcontext().prec = 4

Item = namedtuple('Item', ['count', 'name', 'cost', 'measured_in'])

item_counts = {}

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

cur.execute("SELECT code, name from product")

name_to_code = {}

#print(name_to_code)

for row in cur:
    name_to_code[row.name] = row.code

#===================================================================================
    
def update_count(item: Item):

    if item.name not in item_counts:
        return None

    #new_item = Item(item_counts[item.name], item.name, item.cost)
    new_item = item._replace(count=item_counts[item.name])
    del item_counts[item.name]
    return new_item

#===================================================================================

def translated_key(key, lang="en"):
    data = {
        'description': {'gr': 'Περιγραφή Είδους','en': 'Item Description'},
        'unit': {'gr': 'Μονάδα Μέτρησης' ,'en': 'Measurement Unit'},
        'vat': {'gr': 'Αξία ΦΠΑ' ,'en': 'Vat Amount'},
        'net': {'gr': 'Καθαρή αξία' ,'en': 'Net Value'},
    }

    return data[key][lang]

def row_to_item(row, column):
    td = row.find_all("td")

    name = quopri.decodestring(td[column[translated_key('description')]].text).decode("utf-8").upper()

    if name not in item_counts:
        item_counts[name] = 1
    else:
        item_counts[name] += 1

    if translated_key('unit') in column:
        txt = quopri.decodestring(td[column[translated_key('unit')]].text).decode('utf-8')
        measured_in = "units" if txt == "Τεμάχια" else "kilograms"
    else: #Default value
        measured_in = "units"

    return Item(
        1,
        name,
        str((Decimal(float(td[column[translated_key('vat')]].text.replace(",", "."))) + Decimal(float(td[column[translated_key('net')]].text.replace(",", ".")))).quantize(Decimal("0.01"))),
        measured_in
    )


#MAIN
#===============================================================================================

with open("Epsilon Digital.mhtml", "r") as f:
    file_contents = f.read()
    boundary = "--" + re.search(r"boundary=\"(.*)\"", file_contents).group(1)
    html = re.match(fr"^.*boundary=\"{boundary[2:]}\"\s\s\s{boundary}.*?\s\s(?P<html>.+?){boundary}", file_contents, re.DOTALL).group("html").replace('3D',"").replace('=20', ' ').replace("=\n", "")
    url = re.search(r"Snapshot-Content-Location: (.*)", file_contents).group(1)

soup = BeautifulSoup(html, "html.parser")
tables = soup.select("table.mt-1")
#Assign the column names to their index, to know which td element in each row corresponds to what
column_names = {quopri.decodestring(x.text).decode("utf-8"): i for i, x in enumerate(tables[0].select("thead th"))}
item_list = tables[0].select("tbody > tr")
item_list = [row_to_item(it, column_names) for it in item_list]

#Remove duplicates
item_list = list(filter(lambda x: x is not None, map(update_count, item_list)))

#for item in item_list:
    #print(item)

total = tables[1].select_one("td:last-child").text.replace(",", ".")

date = soup.select_one("span.doc-date").text.replace("(", "").replace(")", "")
date = datetime.strptime(date, "%d/%m/%Y %H:%M")
date = datetime.strftime(date, "%Y-%m-%d ::")

#Convert to json
#===================================================================================

purchased = []

for item in item_list:
    #print(f"For {item.name}: {code_list}")

    #Sometimes the item name is English, but it contains Greek letters
    #Because why the fuck not
    #Substitute Greek letters with the equivalent Greek ones

    mapping = str.maketrans('ΑΒΕΗΙΚΜΝΟΡΧΥΖ', 'ABEHIKMNOPXYZ')
    new_name = ""
    words = re.split(r"([\s.\d%,])", item.name)

    #Replace Greek X with English X when it's a multiplier
    re.sub(r"(\d+)(Χ)(\d+)(G|ΓΡ|ML|L|KG)", r"\1X\3\4", "11Χ23G")

    for word in words:
        if re.search(r'[A-Za-z]', word):
            new_name += word.translate(mapping)
        else:
            new_name += word

    new_name = new_name.strip()
    #print(new_name)

    #Deduce code from name using the database
    code_list = [(n,c) for n, c in name_to_code.items() if new_name.startswith(n)]

    purchased.append({
        "product": code_list[0][1] if len(code_list) > 0 else "",
        "name": new_name,
        "quantity": str(item.count),
        "price": item.cost,
        "measured_in": item.measured_in
    })

json_data = {
    "checkout": 1,
    "handler": 28,
    "date": date,
    "card": str(total),
    "cash": "0.00",
    "cash_change": "0.00",
    "redeem": "0.00",
    "reward": "0.00",
    "vouchers": 0,
    "bag_fee": "0.00",
    "qr_code": url,
    "purchased": purchased
}

db['receipts'].insert_one(json_data)
