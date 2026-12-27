# 🛒 Supermarket Database

This repository is about storing supermarket receipts into a relational database, and is split into two parts:
- Exporting supermarket receipts from the Epsilon Digital e-invoicing provider into a **JSON file**, which gets stored into **MongoDB**

- Preprocessing the JSON file, organizing its information and storing it into a **MySQL** database for future use

It was created for **personal use between 2023 and 2025** while I was a student in the University of Patras to organize my purchases and satisfy my data hoarding tendencies. For most of that time, there was no online platform with your receipt information, so I had to write the JSON file entirely by hand. I wrote a lot of receipts this way, and even applied the script retroactively to my purchases from 2021 to 2023 too.

The goal was to automatically insert this information into a relational database, allowing me to query it easily, and perhaps integrate it to other applications. The scraping part came later, once I realized I no longer had to do this fully manually. Nowadays even this is obsolete, as the site allows you to export data in XML. Oh well...


> [!NOTE]
> The only supported supermarket is **ΣΚΛΑΒΕΝΙΤΗΣ** 🧡

> [!WARNING]
> This is not a receipt scanner, nor a proper web scraper

# Database

<p align="center">
  <img src="SQL/supermarket.drawio.png" alt="Database schema" width="90%" />
</p>

- 🛒 There are multiple branches that can be visited (`supermarket`), which are uniquely identified by their phone number

- 🍅 A product (`product`) is uniquely identified by a 13-digit EAN-13 code. It has a name and measurement unit. Most products are measured in units, but some, like tomatoes, are measured in kilograms.

- 💸 A product's price is not static, but changes over time (`price_history`). For products measured in kilograms, this shows the value per kilo.

- 💳 A purchase (`purchase`) represents a visit to the supermarket, uniquely identified by the date and time. It occurs at a specific branch and checkout and is handled by a cashier. The total cost can be covered by any combination of cash, card and 6€ vouchers. You can additionally redeem money from your bank's reward program. Finally, a purchase can return change, if you paid with cash, as well as 1% of the total value back for the reward program

- 🛍 A purchase contains one or more purchased products (`purchased_product`)

- 🎁 For certain products, buying more than one unit gives you one for free (`gift`). These do not count towards a purchase's total, but still get tracked.

- 🤑 For some purchases, fixed discounts can be applied to all appearances of a product. This is not reflected in the price history, and is instead a separate table (`discount`)

# 📈 Notable Features

- Normalization of products that are measured in kilograms, by keeping only the first 7 digits. The remaining ones represent quantity and are zeroed-out

- Automatically track changes in price, creating a price history over time

- The preprocessing script can detect discrepancies between the reported total and the sum of purchased products, also taking gifts and discounts into account. It informs you about the extra or missing amount.

- Discrepancies in units are also reported. This was particularly important when I wrote the JSON manually, where I would often forget to go from UNITS to KILOGRAMS, despite having a decimal quantity

- The preprocessing script detects when a product's name changes, and updates all previous records
    - This is especially useful now that the product names come from the website, as receipts originally had a character limit and would cut-off names:

        ```
        {
            "_id": "5201314104094",
            "data": [
                "ΣΑΚ. ΑΠΟΡ. SAN. ΛΑΒΗ ΜΙΚΡ. ΑΡ. 46X5",
                "ΣΑΚ.ΑΠ SANITAS ΧΕΡ ΜΙΚΡ.ΑΡ30Τ4",
                "ΣΑΚ.ΑΠ SANITAS ΧΕΡ ΜΙΚΡ.ΑΡ30Τ46Χ50"
            ]
        }
        ```

- If a product's code happens to change at some point, this can be automatically detected from the product name by checking older records. There is no need to modify older receipts manually! The change is applied retroactively to all previous appearances of the product.

    - Products with multiple codes are stored at the MongoDB `multiple_codes` collection for debugging purposes

        ```
        {
            "_id": "ΜΑΛΑΚΤ.LENOR ΣΥΜΠ.GOLD ORCHID5",
            "data": [
                "8006540896709",
                "8700216316866"
            ]
        }
        ```
    - There is also a `code_mapping` collection, showing how older codes get replaced by newer ones. 

# JSON schema
Here we show the data that is stored in the MongoDB database, which later gets processes and stored in MySQL:
```
{
    "checkout": Checkout ID on the receipt e.g. 4,
    "handler": Cashier ID on the receipt e.g. 28,
    "date": Purchase date and time e.g. "2022-10-19 16:39:30",
    "card": Amount paid with card e.g. "44.08",
    "cash": Amount paid with cash e.g. "0.00",
    "cash_change": Amount of change e.g. "0.00",
    "redeem": Amount redeemed e.g. "0.00",
    "reward": Amount rewarded e.g. "0.44",
    "vouchers": Number of vouchers used e.g. 3
    "bag_fee": Additional fee for getting a bag e.g. "0.07",
    "qr_code": Text after the fixed part of the scanned QR URL,
    "purchased": [
        {
            "product": The product code e.g. "5202576282322",
            "name": Product name e.g. "ΓΑΤΟΤΡΟΦΗ BARRON ΜΠΟΥΚ ΚΟΤΟΠ 400ΓΡ",
            "quantity": Units/Kilograms purchased e.g. "1",
            "price": Price per unit/kilogram e.g. "1.78",
            "measured_in": Measurement unit e.g. "units"
        }
    ],
    "gifts": [
        {
            "product": Gifted product code e.g. "8717163434062",
            "quantity": Number of gifts e.g. "1"
        }
    ],
    "discounts": [
        {
            "product": Discounted product code e.g. "5202576282339",
            "amount": Discount amount per appearance e.g. "0.19"
        }
    ]
}
```
# Setup

First, clone this repository and enter the directory:
```shell
git clone https://github.com/PKalozoumis/supermarket-receipts.git

cd supermarket-receipts
```

## Python 
This project uses uv for Python dependencies. It is highly recommended that you install it first by following the [official instructions](https://docs.astral.sh/uv/getting-started/installation/#__tabbed_1_1).

Once installed, create the virtual environment. This will download Python 3.12, if you don't have it already, and install all the required packages:
```shell
uv sync
```

Remember to activate the environment:
```shell
source .venv/bin/activate
```

## MongoDB compass
For displaying and editing the stored JSON data, it is highly recommended that you install [**MongoDB Compass**](https://www.mongodb.com/docs/compass/install/?operating-system=linux&package-type=.deb#download-and-install-compass-3).

Unfortunately, there are cases where you may have to modify some fields manually, so this is definitely required. See `How to Run`  for more info on this.

## Editing the .env file
Make sure to rename the `.env.example` into `.env` and check its contents for any values you might want to change. The most important values are the `SUPERMARKET_MYSQL_PORT` and  `SUPERMARKET_MONGO_PORT`.

## Setting up supermarkets
In the `data` directory, there are two files:
- `supermarkets.json`: List of branches to insert into the `supermarket` table
- `default_values`: Supermarket to use for new purchases. In reality, only the phone is used, for the value that new `purchase` entries point to

At this point in time, only one branch is supported

## Setting up the Databases (with Docker, recommended)
The easiest way to setup the required databases is through Docker, as it creates a self-contained and reproducible setup. Make sure to look at the [official Docker installation instructions](https://docs.docker.com/engine/install/) if you don't have it already.

Before proceeding, make sure you've made any modifications you want to the `.env` file

Then, simply start the Docker Compose project by running this command. Make sure you're in the same directory as the `docker-compose.yml` and `.env` files:
```shell
docker compose up -d
```

## Setting up MySQL (manually)

First, go to the data directory:
```shell
cd SQL
```

Here, the SQL source files are located. To load them, first make sure you have access to your ```mysql``` server:
```shell
sudo mysql
```
Then, create and enter the database:

```sql
CREATE DATABASE sklavenitis;
USE sklavenitis;
```

Now source the files. This will create the tables, functions and stored procedures:
```sql
SOURCE create.sql;
SOURCE functions.sql;
SOURCE stored.sql;
```

While in the server, create a new user who will be used by the scripts to connect the database. This step is optional, as you can use an already existing user. The following ```mysql``` command will create a user named ```sklavenitis_enjoyer``` with a high-security password:
```sql
CREATE USER 'sklavenitis_enjoyer'@'localhost' IDENTIFIED BY 'password';
```
Grant the user permissions to the new database:
```sql
GRANT ALL PRIVILEGES ON sklavenitis.* TO 'sklavenitis_enjoyer'@'localhost' WITH GRANT OPTION;

FLUSH PRIVILEGES;
```

Now you can exit the server with `exit;`. 

## Connecting to MySQL
If you're using Docker, you can just use the MySQL client inside the container. This works across all platforms:
```shell
docker exec -it supermarket_mysql mysql -u sklavenitis_enjoyer -p
```

For Windows, you can also connect normally. Just make sure to use the correct host/port, depending on your values in `.env`:

```shell
mysql -h localhost -P 3306 -u sklavenitis_enjoyer -p
```

Keep in mind you can just skip the host information if you kept the defaults:

```shell
mysql -u sklavenitis_enjoyer -p
```

On Linux, the MySQL client typically tries to connect to the server through a socket, but this is not accessible from Docker, so we need to connect through TCP instead:
```shell
mysql --protocol=TCP -h localhost -P 3306 -u sklavenitis_enjoyer -p
``` 

All three options should show Greek characters without issue. If they appear as question marks, simply run the client with this command-line option:
```
--default-character-set=utf8mb4
```

# How to Run
First, scan your QR code and download the resulting webpage with Ctrl + S. This should give you a file named `Epsilon Digital.mhtml`. Place it in the repository root.

To parse the receipt from the webpage, run:
```shell
python parse.py
```

Now your MongoDB database should have a collection named `receipts`. The data here is collected over time and, unlike the MySQL database, is never deleted by our script.

These receipts only have the data they could extract from the website. Some information, like product codes and handler/checkout IDs is missing and must be inserted manually. It is recommended that you use MongoDB compass for this step.

After you're done, run the following script to store the data to MySQL:
```shell
python preprocess.py
```

Now you're free to enjoy your data

# 📉 Limitations
- I am not a Sklavenitis insider. The edge cases I've covered are only the ones I happened to come across in my purchases. I didn't even know there were discounts until like three years in

- You have to scan the QR code and download the webpage manually. This can be easily solved by adding support for the site's new XML format

- There is no dedicated interface for conveniently inserting information that only appears on the physical receipt (e.g. checkout code). You have to do this through MongoDB compass
    - I would actually love to make a full-blown web-based frontend for this project at some point!

- Multiple supermarkets are not supported in the preprocessing

- Vouchers have a constant value of 6€

- With every new purchase, the entire database is cleared and re-initialized. This is because it's the easiest way to consider the current state of the receipt collection when adding a new purchase (e.g. the most recent product codes, which for some reason have changed in the past, even though they are used as IDs, so they need to retroactively change in the entire database)

- Sklavenitis is the only supported chain