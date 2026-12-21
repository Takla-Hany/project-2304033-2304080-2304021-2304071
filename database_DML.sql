USE ecommerce;

-- 1 Admin and 5 Customers (Admin password: admin123, Customer password: customer123)
INSERT INTO USERS (name, email, password_hash, phone, address, role) VALUES
('Store Admin', 'admin@electrostore.com', '$2b$12$x3tLWmHBcU.mkt.wJ3Yes.wmZsHCQxTDQsEWsSn6uKNerA/UjcVi.', 'phone 1', 'street 1', 'admin'),
('Store Customer 1', 'customer1@electrostore.com', '$2b$12$Lv8HKUYSQXJPh72FyH1cKOhnMwhOgpAJBdGKF8AbkTHJuqkql..fS', 'phone 2', 'street 2', 'customer'),
('Store Customer 2', 'customer2@electrostore.com', '$2b$12$Lv8HKUYSQXJPh72FyH1cKOhnMwhOgpAJBdGKF8AbkTHJuqkql..fS', 'phone 3', 'street 3', 'customer'),
('Store Customer 3', 'customer3@electrostore.com', '$2b$12$Lv8HKUYSQXJPh72FyH1cKOhnMwhOgpAJBdGKF8AbkTHJuqkql..fS', 'phone 4', 'street 4', 'customer'),
('Store Customer 4', 'customer4@electrostore.com', '$2b$12$Lv8HKUYSQXJPh72FyH1cKOhnMwhOgpAJBdGKF8AbkTHJuqkql..fS', 'phone 5', 'street 5', 'customer'),
('Store Customer 5', 'customer5@electrostore.com', '$2b$12$Lv8HKUYSQXJPh72FyH1cKOhnMwhOgpAJBdGKF8AbkTHJuqkql..fS', 'phone 6', 'street 6', 'customer');

-- 5 Electronics Categories
INSERT INTO CATEGORY (name) VALUES
('CATEGORY 1'),
('CATEGORY 2'),
('CATEGORY 3'),
('CATEGORY 4'),
('CATEGORY 5');

-- 4 Suppliers
INSERT INTO SUPPLIER (name, email, phone, country) VALUES
('SUPPLIER 1', 'supplier1@electrostore.com', 'supplier 1 phone', 'supplier 1 country'),
('SUPPLIER 2', 'supplier2@electrostore.com', 'supplier 2 phone', 'supplier 2 country'),
('SUPPLIER 3', 'supplier3@electrostore.com', 'supplier 3 phone', 'supplier 3 country'),
('SUPPLIER 4', 'supplier4@electrostore.com', 'supplier 4 phone', 'supplier 4 country');

-- 12 Electronics Products
-- Products 2, 4, 9 in Low Stock, Product 6 Out of Stock (0), and all others In Stock.
INSERT INTO PRODUCT (name, description, price, stock_quantity, low_stock_threshold, category_id, supplier_id, image_filename) VALUES
('PRODUCT 1', 'description 1', 950.00, 15, 5, 1, 2, ''),
('PRODUCT 2', 'description 2', 1200.00, 5, 4, 1, 2, ''),
('PRODUCT 3', 'description 3', 650.00, 18, 5, 2, 1, ''),
('PRODUCT 4', 'description 4', 780.00, 4, 5, 2, 4, ''),
('PRODUCT 5', 'description 5', 220.00, 20, 6, 3, 4, ''),
('PRODUCT 6', 'description 6', 85.00, 6, 8, 3, 1, ''),
('PRODUCT 7', 'description 7', 130.00, 12, 5, 3, 3, ''),
('PRODUCT 8', 'description 8', 380.00, 11, 4, 4, 3, ''),
('PRODUCT 9', 'description 9', 540.00, 3, 3, 4, 4, ''),
('PRODUCT 10', 'description 10', 95.00, 21, 6, 5, 1, ''),
('PRODUCT 11', 'description 11', 45.00, 25, 8, 5, 1, ''),
('PRODUCT 12', 'description 12', 60.00, 14, 5, 5, 3, '');

-- 5 Supplier Orders (2 received, 3 pending)
INSERT INTO SUPPLIER_ORDER (product_id, quantity, status, order_date, received_date) VALUES
(1, 10, 'received', '2026-10-05', '2026-10-09'),
(5, 15, 'received', '2026-10-18', '2026-10-22'),
(6, 20, 'pending',  '2026-12-10', NULL),
(4, 10, 'pending',  '2026-12-12', NULL),
(2, 8,  'pending',  '2026-12-14', NULL);

-- 5 Promo Codes (active, maxed-out, expired, and inactive cases)
INSERT INTO PROMO_CODE (code, discount_percent, max_uses, expiry_date, is_active) VALUES
('Promo 1', 10.00, 50, '2027-12-31', 1),
('Promo 2', 20.00, 25, '2027-06-30', 1),
('Promo 3', 25.00, 2,  '2027-06-30', 1),
('Promo 4', 15.00, 20, '2026-11-01', 1),
('Promo 5', 30.00, 10, '2027-12-31', 0);

-- 7 Customer Orders
INSERT INTO ORDERS (user_id, promo_id, shipping_address, payment_method, total_amount, order_date) VALUES
(2, 1, 'street 2', 'credit_card', 936.00,  '2026-10-12 11:15:00'),
(3, 4, 'street 3', 'debit_card', 1249.50, '2026-10-20 15:40:00'),
(4, NULL, 'street 4', 'cash_on_delivery', 1770.00, '2026-11-05 18:05:00'),
(2, 2, 'street 2', 'credit_card', 960.00,  '2026-11-18 13:20:00'),
(5, 3, 'street 5', 'credit_card', 1398.75, '2026-11-25 10:10:00'),
(3, 3, 'street 3', 'debit_card', 1830.00, '2026-12-03 16:50:00'),
(4, 1, 'street 4', 'credit_card', 3568.50, '2026-12-10 20:00:00');

-- 21 Order Items across the 7 Orders
INSERT INTO ORDER_ITEM (order_id, product_id, quantity, unit_price) VALUES
(1, 1,  1, 950.00),
(1, 11, 2, 45.00),
(2, 3,  2, 650.00),
(2, 6,  2, 85.00),
(3, 2,  1, 1200.00),
(3, 8,  1, 380.00),
(3, 10, 2, 95.00),
(4, 5,  2, 220.00),
(4, 8,  2, 380.00),
(5, 4,  2, 780.00),
(5, 6,  2, 85.00),
(5, 11, 3, 45.00),
(6, 1,  2, 950.00),
(6, 9,  1, 540.00),
(7, 2,  1, 1200.00),
(7, 3,  2, 650.00),
(7, 5,  3, 220.00),
(7, 6,  2, 85.00),
(7, 7,  2, 130.00),
(7, 10, 3, 95.00),
(7, 11, 2, 45.00);

-- Sample Shopping Cart Items for Customer (user_id = 2)
INSERT INTO CART_ITEM (user_id, product_id, quantity) VALUES
(2, 7,  1),
(2, 12, 2);
