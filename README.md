# E-Commerce 

## Team Members & Contributions
* **Takla Hany Shaker Said** (ID: `2304033`) — Database Design, Shopping Cart, Cart Operations, Checkout & promo code verification, Supplier order confirmation.
* **Seif El-Din Tarek** (ID: `2304080`) — Database Design, Sign up & Login pages, Profile Page, Admin Promo Codes Management Page, Admin reports Page.
* **Omar Sherif Mahmoud** (ID: `2304021`) — Database Design, Shop Page & filters,Past Orders Page, Admin add product page.
* **Mohamed Osama** (ID: `2304071`) — Database Design, Admin add category and supplier, Admin edit product Page, Admin Stock & Supplier Orders Page.

## Technology Stack
* **Back End:** Python (Flask)
* **Front End:** HTML, CSS, JavaScript
* **Database:** MySQL 8.0+ (PyMySQL)
* **Security:** `bcrypt` salted password hashing & parameterized SQL (`%s`)

## Deliverables Structure
* `report.pdf`: Project report Contain ERD, relational schema, 3NF normalization, constraints, transactions, and every website screen.
* `database_DDL.sql`: MySQL 8.0 schema creation script (9 tables in 3NF, constraints, 2 views, and 3 triggers).
* `database_DML.sql`: data covering admins, customers, categories, suppliers, products (in-stock, low-stock, and out-of-stock), supplier orders, promo codes, orders, and cart items.
* `requirements.txt`: Python package dependencies.
* `website/`: Flask web application connected to MySQL.

## How to Run the Website
1. Open a terminal in the project folder.
2. Create and activate a Python / Conda environment :
   ```bash
   conda create -n ecommerce-flask python=3.11
   conda activate ecommerce-flask
   ```
3. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Create `ecommerce` MySQL database:
   ```bash
   mysql -u root -p < database_DDL.sql
   mysql -u root -p < database_DML.sql
   ```
5. Move into the `website/` folder and configure `.env`:
   ```bash
   cd website
   copy .env.example .env
   ```
   Update `DB_PASSWORD` in `.env` with your MySQL password.
6. Start the Flask server:
   ```bash
   flask run
   ```
7. Open `http://127.0.0.1:5000` in your browser.

## Demo Accounts (from `database_DML.sql`)
* **Admin:** `admin@electrostore.com` / `admin123`
* **Customer:** `customer1@electrostore.com` / `customer123`
* **Other Customers:** `customer2@electrostore.com`, `customer3@electrostore.com`, `customer4@electrostore.com`, `customer5@electrostore.com` (password: `customer123`)

## Sample Promo Codes
* `Promo 1` — 10% off (Active)
* `Promo 2` — 20% off (Active)
* `Promo 3` — 25% off (Max uses reached — tests trigger rejection)
* `Promo 4` — 15% off (Expired — tests trigger rejection)
* `Promo 5` — 30% off (Inactive — tests trigger rejection)
