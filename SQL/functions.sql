/*============================================================================*/

DELIMITER $

DROP FUNCTION IF EXISTS price_on$

CREATE FUNCTION price_on(in_code VARCHAR(13), in_date DATETIME)
RETURNS DECIMAL(5,2)
DETERMINISTIC
BEGIN

    DECLARE res DECIMAL(5,2);

    SELECT price
    INTO res
    FROM price_history
    WHERE product_code = in_code AND date <= in_date
    ORDER BY date DESC
    LIMIT 1;

    IF res IS NULL THEN
        SELECT price
        INTO res
        FROM price_history
        WHERE product_code = in_code
        ORDER BY date ASC
        LIMIT 1;
    END IF;

    RETURN res;
END$

DELIMITER ;

/*============================================================================*/

DELIMITER $

DROP FUNCTION IF EXISTS price$

CREATE FUNCTION price(in_code VARCHAR(13))
RETURNS DECIMAL(5,2)
DETERMINISTIC
BEGIN

    DECLARE res DECIMAL(5,2);

    SELECT price
    INTO res
    FROM price_history
    WHERE product_code = in_code AND date <= NOW()
    ORDER BY date DESC
    LIMIT 1;

    IF res IS NULL THEN
        SELECT price
        INTO res
        FROM price_history
        WHERE product_code = in_code
        ORDER BY date ASC
        LIMIT 1;
    END IF;

    RETURN res;
END$

DELIMITER ;

/*============================================================================*/

DELIMITER $

DROP FUNCTION IF EXISTS total$

CREATE FUNCTION total(in_date DATETIME)
RETURNS DECIMAL(5,2)
DETERMINISTIC
BEGIN
    DECLARE res DECIMAL(5,2) DEFAULT 0.00;

    SELECT card + cash - cash_change + redeem + vouchers*6
    INTO res
    FROM purchase
    WHERE date = in_date;

    RETURN res;
END$

DELIMITER ;