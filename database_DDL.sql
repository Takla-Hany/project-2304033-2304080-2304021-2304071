DROP DATABASE IF EXISTS ecommerce;
CREATE DATABASE ecommerce;
USE ecommerce;

CREATE TABLE USERS (
    user_id INT NOT NULL AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    phone VARCHAR(30),
    address VARCHAR(255),
    role VARCHAR(20) NOT NULL DEFAULT 'customer' CHECK (role IN ('admin', 'customer')),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id),
    UNIQUE (email),
    CHECK (CHAR_LENGTH(TRIM(name)) > 0),
    CHECK (CHAR_LENGTH(TRIM(email)) > 0)
);

CREATE TABLE CATEGORY (
    category_id INT NOT NULL AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    PRIMARY KEY (category_id),
    UNIQUE (name),
    CHECK (CHAR_LENGTH(TRIM(name)) > 0)
);

CREATE TABLE SUPPLIER (
    supplier_id INT NOT NULL AUTO_INCREMENT,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(255) NOT NULL,
    phone VARCHAR(30) NOT NULL,
    country VARCHAR(50) NOT NULL,
    PRIMARY KEY (supplier_id),
    UNIQUE (email),
    CHECK (CHAR_LENGTH(TRIM(name)) > 0)
);

CREATE TABLE PRODUCT (
    product_id INT NOT NULL AUTO_INCREMENT,
    name VARCHAR(150) NOT NULL,
    description VARCHAR(500),
    price DECIMAL(10,2) NOT NULL CHECK (price >= 0),
    stock_quantity INT NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
    low_stock_threshold INT NOT NULL DEFAULT 5 CHECK (low_stock_threshold >= 0),
    category_id INT NOT NULL,
    supplier_id INT NOT NULL,
    image_filename VARCHAR(255),
    PRIMARY KEY (product_id),
    CHECK (CHAR_LENGTH(TRIM(name)) > 0),
    FOREIGN KEY (category_id) REFERENCES CATEGORY(category_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (supplier_id) REFERENCES SUPPLIER(supplier_id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE SUPPLIER_ORDER (
    supplier_order_id INT NOT NULL AUTO_INCREMENT,
    product_id INT NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    status VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'received', 'cancelled')),
    order_date DATE NOT NULL DEFAULT (CURRENT_DATE),
    received_date DATE,
    PRIMARY KEY (supplier_order_id),
    FOREIGN KEY (product_id) REFERENCES PRODUCT(product_id) ON UPDATE CASCADE ON DELETE RESTRICT
);

CREATE TABLE PROMO_CODE (
    promo_id INT NOT NULL AUTO_INCREMENT,
    code VARCHAR(50) NOT NULL,
    discount_percent DECIMAL(5,2) NOT NULL CHECK (discount_percent > 0 AND discount_percent <= 100),
    max_uses INT NOT NULL CHECK (max_uses > 0),
    expiry_date DATE NOT NULL,
    is_active TINYINT(1) NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    PRIMARY KEY (promo_id),
    UNIQUE (code),
    CHECK (CHAR_LENGTH(TRIM(code)) > 0)
);

CREATE TABLE CART_ITEM (
    user_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    added_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, product_id),
    FOREIGN KEY (user_id) REFERENCES USERS(user_id) ON UPDATE CASCADE ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES PRODUCT(product_id) ON UPDATE CASCADE ON DELETE CASCADE
);

CREATE TABLE ORDERS (
    order_id INT NOT NULL AUTO_INCREMENT,
    user_id INT NOT NULL,
    promo_id INT,
    shipping_address VARCHAR(255) NOT NULL,
    payment_method VARCHAR(30) NOT NULL CHECK (payment_method IN ('credit_card', 'debit_card', 'cash_on_delivery')),
    total_amount DECIMAL(10,2) NOT NULL CHECK (total_amount >= 0),
    order_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (order_id),
    CHECK (CHAR_LENGTH(TRIM(shipping_address)) > 0),
    FOREIGN KEY (user_id) REFERENCES USERS(user_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    FOREIGN KEY (promo_id) REFERENCES PROMO_CODE(promo_id) ON UPDATE CASCADE ON DELETE SET NULL
);

CREATE TABLE ORDER_ITEM (
    order_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(10,2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, product_id),
    FOREIGN KEY (order_id) REFERENCES ORDERS(order_id) ON UPDATE CASCADE ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES PRODUCT(product_id) ON UPDATE CASCADE ON DELETE RESTRICT
);

-- Views
CREATE VIEW product_details AS
SELECT p.product_id,
       p.name,
       p.description,
       p.price,
       p.stock_quantity,
       p.low_stock_threshold,
       p.image_filename,
       p.category_id,
       c.name AS category_name,
       p.supplier_id,
       s.name AS supplier_name,
       s.email AS supplier_email,
       s.country AS supplier_country
FROM PRODUCT p
JOIN CATEGORY c ON p.category_id = c.category_id
JOIN SUPPLIER s ON p.supplier_id = s.supplier_id;

CREATE VIEW order_summary AS
SELECT o.order_id,
       o.user_id,
       u.name AS customer_name,
       u.email AS customer_email,
       o.promo_id,
       pc.code AS promo_code,
       COALESCE(pc.discount_percent, 0.00) AS discount_percent,
       ROUND(COALESCE(SUM(oi.quantity * oi.unit_price), 0.00), 2) AS subtotal_amount,
       ROUND(COALESCE(SUM(oi.quantity * oi.unit_price), 0.00) - o.total_amount, 2) AS discount_amount,
       o.total_amount,
       o.payment_method,
       o.shipping_address,
       o.order_date
FROM ORDERS o
JOIN USERS u ON o.user_id = u.user_id
LEFT JOIN PROMO_CODE pc ON o.promo_id = pc.promo_id
LEFT JOIN ORDER_ITEM oi ON o.order_id = oi.order_id
GROUP BY o.order_id, o.user_id, u.name, u.email, o.promo_id, pc.code, pc.discount_percent,
         o.total_amount, o.payment_method, o.shipping_address, o.order_date;

-- Triggers
DELIMITER $$

CREATE TRIGGER trg_order_validate_promo
BEFORE INSERT ON ORDERS
FOR EACH ROW
BEGIN
    DECLARE v_active TINYINT(1);
    DECLARE v_expiry DATE;
    DECLARE v_max_uses INT;
    DECLARE v_used_count INT;
    DECLARE v_order_day DATE;

    IF NEW.promo_id IS NOT NULL THEN
        SELECT is_active, expiry_date, max_uses
        INTO v_active, v_expiry, v_max_uses
        FROM PROMO_CODE
        WHERE promo_id = NEW.promo_id;

        SET v_order_day = DATE(COALESCE(NEW.order_date, CURRENT_TIMESTAMP));

        IF v_active = 0 THEN
            SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Promo code is inactive';
        END IF;

        IF v_order_day > v_expiry THEN
            SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Promo code has expired';
        END IF;

        SELECT COUNT(*) INTO v_used_count
        FROM ORDERS
        WHERE promo_id = NEW.promo_id;

        IF v_used_count >= v_max_uses THEN
            SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Promo code maximum usage limit reached';
        END IF;
    END IF;
END$$

CREATE TRIGGER trg_order_item_deduct_stock
BEFORE INSERT ON ORDER_ITEM
FOR EACH ROW
BEGIN
    DECLARE v_stock INT;
    SELECT stock_quantity INTO v_stock
    FROM PRODUCT
    WHERE product_id = NEW.product_id;

    IF v_stock IS NULL OR v_stock < NEW.quantity THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Insufficient product stock for order item';
    END IF;

    UPDATE PRODUCT
    SET stock_quantity = stock_quantity - NEW.quantity
    WHERE product_id = NEW.product_id;
END$$

CREATE TRIGGER trg_supplier_order_confirm_stock
BEFORE UPDATE ON SUPPLIER_ORDER
FOR EACH ROW
BEGIN
    IF OLD.status <> 'pending' AND NEW.status <> OLD.status THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Processed supplier order status cannot be changed';
    END IF;

    IF OLD.status = 'pending' AND NEW.status = 'received' THEN
        SET NEW.received_date = COALESCE(NEW.received_date, CURDATE());
        UPDATE PRODUCT
        SET stock_quantity = stock_quantity + NEW.quantity
        WHERE product_id = NEW.product_id;
    END IF;
END$$

DELIMITER ;
