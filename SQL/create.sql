DROP TABLE IF EXISTS discount;
DROP TABLE IF EXISTS gift;
DROP TABLE IF EXISTS purchased_product;
DROP TABLE IF EXISTS purchase;
DROP TABLE IF EXISTS price_history;
DROP TABLE IF EXISTS product;
DROP TABLE IF EXISTS supermarket;

CREATE TABLE IF NOT EXISTS supermarket
(
	phone VARCHAR(10) NOT NULL,
    city VARCHAR(128) NOT NULL,
    street VARCHAR(128) NOT NULL,
    number VARCHAR(10) NOT NULL,
    
    PRIMARY KEY(phone)
);

CREATE TABLE product
(
	code VARCHAR(13) NOT NULL,
	name VARCHAR(256) NOT NULL,
    measured_in ENUM('UNITS', 'KILOGRAMS') DEFAULT 'UNITS' NOT NULL,
    
    PRIMARY KEY(code)
);

CREATE TABLE price_history
(
    product_code VARCHAR(13) NOT NULL,
    date DATE NOT NULL,
    price DECIMAL(5, 2) NOT NULL,
    
    PRIMARY KEY(product_code, date),
    
    CONSTRAINT price_history_product
    FOREIGN KEY(product_code) REFERENCES product(code)
    ON UPDATE CASCADE
    ON DELETE CASCADE
);

CREATE TABLE purchase
(
	date DATETIME NOT NULL,
	supermarket_phone VARCHAR(10) NOT NULL,
    checkout TINYINT UNSIGNED NOT NULL,
    handler TINYINT UNSIGNED NOT NULL,
    card DECIMAL(5, 2) NOT NULL,
    cash DECIMAL(5, 2) NOT NULL,
    cash_change DECIMAL(5, 2) NOT NULL,
    redeem DECIMAL(5, 2) DEFAULT 0 NOT NULL,
    reward DECIMAL(5, 2) DEFAULT 0 NOT NULL,
    vouchers TINYINT UNSIGNED DEFAULT 0 NOT NULL,
    bag_fee DECIMAL(5, 2) NOT NULL,
    qr_code VARCHAR(256),    
    
    PRIMARY KEY(date),
    
	CONSTRAINT purchase_supermarket
    FOREIGN KEY(supermarket_phone) REFERENCES supermarket(phone)
    ON UPDATE CASCADE
    ON DELETE CASCADE
);

CREATE TABLE purchased_product
(
	product_code VARCHAR(13) NOT NULL,
    purchase_date DATETIME NOT NULL,
    quantity DECIMAL(5, 3) DEFAULT 1 NOT NULL,
    
    PRIMARY KEY(product_code, purchase_date),
    
    CONSTRAINT purchased_product_product
    FOREIGN KEY(product_code) REFERENCES product(code)
    ON UPDATE CASCADE
    ON DELETE CASCADE,
    
    CONSTRAINT purchased_product_purchase
    FOREIGN KEY(purchase_date) REFERENCES purchase(date)
    ON UPDATE CASCADE
    ON DELETE CASCADE
);

CREATE TABLE gift
(
    product_code VARCHAR(13) NOT NULL,
    gift_date DATETIME NOT NULL,
    quantity DECIMAL(5,3) NOT NULL,

    PRIMARY KEY(product_code, gift_date),

    CONSTRAINT gift_product
    FOREIGN KEY(product_code) REFERENCES product(code)
    ON UPDATE CASCADE
    ON DELETE CASCADE,
    
    CONSTRAINT gift_purchase
    FOREIGN KEY(gift_date) REFERENCES purchase(date)
    ON UPDATE CASCADE
    ON DELETE CASCADE
);

CREATE TABLE discount
(
    product_code VARCHAR(13) NOT NULL,
    discount_date DATETIME NOT NULL,
    amount DECIMAL(5,2) NOT NULL,

    PRIMARY KEY(product_code, discount_date),

    CONSTRAINT discount_product
    FOREIGN KEY(product_code) REFERENCES product(code)
    ON UPDATE CASCADE
    ON DELETE CASCADE,
    
    CONSTRAINT discount_purchase
    FOREIGN KEY(discount_date) REFERENCES purchase(date)
    ON UPDATE CASCADE
    ON DELETE CASCADE
);
