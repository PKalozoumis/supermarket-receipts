DELIMITER $

DROP PROCEDURE IF EXISTS bought_items$

CREATE PROCEDURE bought_items(IN in_purchase_date DATETIME)
BEGIN
    DECLARE price DECIMAL(5, 2);

    SELECT product.code AS "code", product.name AS "name", purchased_product.quantity AS "quantity" , price_on(product.code, in_purchase_date) AS "price", ROUND(price_on(product.code, in_purchase_date)*purchased_product.quantity, 2) AS "total"
    FROM purchased_product
    INNER JOIN product ON purchased_product.product_code = product.code
    WHERE purchased_product.purchase_date = in_purchase_date;
END$

DELIMITER ;