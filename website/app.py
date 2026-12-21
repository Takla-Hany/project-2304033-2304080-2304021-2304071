import os
from decimal import Decimal
from datetime import date
from flask import Flask, render_template, request, redirect, url_for, session
import bcrypt
import pymysql
from werkzeug.utils import secure_filename
from db import get_db_connection

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "fallback_dev_key")

app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'uploads')
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

ALLOWED_EXTENSIONS = {'png', 'jpeg', 'jpg', 'webp'}


def save_uploaded_image(image):
    if image and image.filename and '.' in image.filename:
        ext = image.filename.rsplit('.', 1)[1].lower()
        if ext in ALLOWED_EXTENSIONS:
            filename = secure_filename(image.filename)
            image.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            return filename
    return None


@app.context_processor
def inject_cart_count():
    cart_count = 0
    if session.get('user_id') and session.get('user_role') == 'customer':
        try:
            connection = get_db_connection()
            try:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT COALESCE(SUM(quantity), 0) AS total_qty FROM CART_ITEM WHERE user_id = %s",
                        (session['user_id'],)
                    )
                    row = cursor.fetchone()
                    cart_count = int(row['total_qty']) if row else 0
            finally:
                connection.close()
        except Exception:
            cart_count = 0
    return {'cart_count': cart_count}


@app.route('/')
def home():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return redirect(url_for('shop'))


# C1) Sign up
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        address = request.form.get('address', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        if not name:
            return render_template('register.html', error="Name is required")
        if not email:
            return render_template('register.html', error="Email is required")
        if not password:
            return render_template('register.html', error="Password is required")
        if password != confirm_password:
            return render_template('register.html', error="Passwords do not match")

        hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
        connection = get_db_connection()
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO USERS (name, email, password_hash, phone, address, role)
                    VALUES (%s, %s, %s, %s, %s, 'customer')
                    """,
                    (name, email, hashed.decode('utf-8'), phone or None, address or None)
                )
                user_id = cursor.lastrowid
            connection.commit()

            session['user_id'] = user_id
            session['user_name'] = name
            session['user_role'] = 'customer'
            return redirect(url_for('shop'))
        except pymysql.IntegrityError:
            connection.rollback()
            return render_template('register.html', error="Email already exists")
        finally:
            connection.close()

    return render_template('register.html')


# C1) Log in
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        if not email:
            return render_template('login.html', error="Email is required")
        if not password:
            return render_template('login.html', error="Password is required")

        connection = get_db_connection()
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT user_id, name, password_hash, role FROM USERS WHERE email = %s",
                    (email,)
                )
                user = cursor.fetchone()

                if user and bcrypt.checkpw(password.encode('utf-8'), user['password_hash'].encode('utf-8')):
                    session['user_id'] = user['user_id']
                    session['user_name'] = user['name']
                    session['user_role'] = user['role']
                    return redirect(url_for('shop'))
                return render_template('login.html', error="Invalid email or password")
        finally:
            connection.close()

    return render_template('login.html')


# C1) Log out
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


# C1) Update user information
@app.route('/account', methods=['GET', 'POST'])
def account():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    error = None
    success = None
    connection = get_db_connection()
    try:
        if request.method == 'POST':
            name = request.form.get('name', '').strip()
            email = request.form.get('email', '').strip()
            phone = request.form.get('phone', '').strip()
            address = request.form.get('address', '').strip()
            new_password = request.form.get('new_password', '')
            confirm_password = request.form.get('confirm_password', '')

            if not name or not email:
                error = "Name and email are required"
            elif new_password and new_password != confirm_password:
                error = "New passwords do not match"
            else:
                try:
                    with connection.cursor() as cursor:
                        if new_password:
                            hashed = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                            cursor.execute(
                                """
                                UPDATE USERS
                                SET name = %s, email = %s, phone = %s, address = %s, password_hash = %s
                                WHERE user_id = %s
                                """,
                                (name, email, phone or None, address or None, hashed, session['user_id'])
                            )
                        else:
                            cursor.execute(
                                """
                                UPDATE USERS
                                SET name = %s, email = %s, phone = %s, address = %s
                                WHERE user_id = %s
                                """,
                                (name, email, phone or None, address or None, session['user_id'])
                            )
                    connection.commit()
                    session['user_name'] = name
                    success = "Account information updated"
                except pymysql.IntegrityError:
                    connection.rollback()
                    error = "Email is already used by another account"

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT user_id, name, email, phone, address, role, created_at FROM USERS WHERE user_id = %s",
                (session['user_id'],)
            )
            user = cursor.fetchone()
    finally:
        connection.close()

    return render_template('account.html', user=user, error=error, success=success)


# C2) Search and browse products
@app.route('/shop', methods=['GET'])
def shop():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    keyword = request.args.get('keyword', '').strip()
    min_price = request.args.get('min_price', '').strip()
    max_price = request.args.get('max_price', '').strip()
    category_id = request.args.get('category_id', '').strip()
    available_only = request.args.get('available_only', '').strip()
    msg = request.args.get('msg', '').strip()
    err = request.args.get('err', '').strip()

    min_val = float(min_price) if min_price != '' else 0.0
    max_val = float(max_price) if max_price != '' else 999999.99

    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT * FROM CATEGORY ORDER BY name ASC")
            categories = cursor.fetchall()

            sql = """
                SELECT *
                FROM product_details
                WHERE (name LIKE %s OR COALESCE(description, '') LIKE %s)
                AND price BETWEEN %s AND %s
            """
            params = [f"%{keyword}%", f"%{keyword}%", min_val, max_val]

            if category_id:
                sql += " AND category_id = %s"
                params.append(int(category_id))

            if available_only == '1':
                sql += " AND stock_quantity > 0"

            sql += " ORDER BY product_id ASC"
            cursor.execute(sql, tuple(params))
            products = cursor.fetchall()
    finally:
        connection.close()

    return render_template(
        'shop.html',
        products=products,
        categories=categories,
        keyword=keyword,
        min_price=min_price,
        max_price=max_price,
        selected_category=category_id,
        available_only=available_only,
        msg=msg,
        err=err
    )


# C3) View and manage shopping cart
@app.route('/cart')
def cart():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    if session.get('user_role') != 'customer':
        return redirect(url_for('shop'))

    msg = request.args.get('msg', '').strip()
    err = request.args.get('err', '').strip()

    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT ci.product_id,
                       ci.quantity,
                       p.name,
                       p.price,
                       p.stock_quantity,
                       p.image_filename,
                       ROUND(ci.quantity * p.price, 2) AS line_total
                FROM CART_ITEM ci
                JOIN PRODUCT p ON ci.product_id = p.product_id
                WHERE ci.user_id = %s
                ORDER BY ci.added_at ASC
                """,
                (session['user_id'],)
            )
            items = cursor.fetchall()
    finally:
        connection.close()

    cart_total = sum((item['line_total'] for item in items), Decimal('0.00'))
    return render_template('cart.html', items=items, cart_total=cart_total, msg=msg, err=err)


# C3) Add product to cart
@app.route('/cart/add', methods=['POST'])
def add_to_cart():
    if 'user_id' not in session or session.get('user_role') != 'customer':
        return redirect(url_for('login'))

    product_id = int(request.form.get('product_id', 0))
    quantity = int(request.form.get('quantity', 1))

    if quantity <= 0:
        return redirect(url_for('shop', err="Quantity must be at least 1"))

    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO CART_ITEM (user_id, product_id, quantity)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE quantity = quantity + VALUES(quantity)
                """,
                (session['user_id'], product_id, quantity)
            )
        connection.commit()
        return redirect(url_for('shop', msg="Product added to cart"))
    finally:
        connection.close()


# C3) Update quantity
@app.route('/cart/update/<int:product_id>', methods=['POST'])
def update_cart(product_id):
    if 'user_id' not in session or session.get('user_role') != 'customer':
        return redirect(url_for('login'))

    quantity = int(request.form.get('quantity', 1))
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            if quantity <= 0:
                cursor.execute(
                    "DELETE FROM CART_ITEM WHERE user_id = %s AND product_id = %s",
                    (session['user_id'], product_id)
                )
            else:
                cursor.execute(
                    "UPDATE CART_ITEM SET quantity = %s WHERE user_id = %s AND product_id = %s",
                    (quantity, session['user_id'], product_id)
                )
        connection.commit()
        return redirect(url_for('cart', msg="Cart updated"))
    finally:
        connection.close()


# C3) Remove item
@app.route('/cart/remove/<int:product_id>', methods=['POST'])
def remove_from_cart(product_id):
    if 'user_id' not in session or session.get('user_role') != 'customer':
        return redirect(url_for('login'))

    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM CART_ITEM WHERE user_id = %s AND product_id = %s",
                (session['user_id'], product_id)
            )
        connection.commit()
    finally:
        connection.close()
    return redirect(url_for('cart', msg="Item removed from cart"))


# C3) Clear cart
@app.route('/cart/clear', methods=['POST'])
def clear_cart():
    if 'user_id' not in session or session.get('user_role') != 'customer':
        return redirect(url_for('login'))

    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM CART_ITEM WHERE user_id = %s", (session['user_id'],))
        connection.commit()
    finally:
        connection.close()
    return redirect(url_for('cart', msg="Cart cleared"))


# C4 & D3) Checkout with optional promo code
@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if 'user_id' not in session or session.get('user_role') != 'customer':
        return redirect(url_for('login'))

    error = None
    promo_preview = None
    entered_promo = request.args.get('promo_code', '').strip().upper()

    if request.method == 'POST':
        shipping_address = request.form.get('shipping_address', '').strip()
        payment_method = request.form.get('payment_method', 'credit_card').strip()
        entered_promo = request.form.get('promo_code', '').strip().upper()

        if not shipping_address:
            error = "Shipping address is required"
        elif payment_method not in ('credit_card', 'debit_card', 'cash_on_delivery'):
            error = "Invalid payment method"
        else:
            connection = get_db_connection()
            try:
                # checkout transaction (D3)
                connection.begin()
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        SELECT ci.product_id,
                               ci.quantity,
                               p.name,
                               p.price,
                               p.stock_quantity
                        FROM CART_ITEM ci
                        JOIN PRODUCT p ON ci.product_id = p.product_id
                        WHERE ci.user_id = %s
                        FOR UPDATE
                        """,
                        (session['user_id'],)
                    )
                    cart_items = cursor.fetchall()

                    if not cart_items:
                        raise ValueError("Your cart is empty")

                    promo_id = None
                    discount_percent = Decimal('0.00')
                    if entered_promo:
                        cursor.execute(
                            "SELECT * FROM PROMO_CODE WHERE code = %s FOR UPDATE",
                            (entered_promo,)
                        )
                        promo = cursor.fetchone()
                        if not promo:
                            raise ValueError("Invalid promo code")
                        promo_id = promo['promo_id']
                        discount_percent = promo['discount_percent']

                    subtotal = sum((item['price'] * item['quantity'] for item in cart_items), Decimal('0.00'))
                    discount_amount = (subtotal * discount_percent / Decimal('100.00')).quantize(Decimal('0.01'))
                    total_amount = (subtotal - discount_amount).quantize(Decimal('0.01'))

                    # Insert order header (trg_order_validate_promo)
                    cursor.execute(
                        """
                        INSERT INTO ORDERS (user_id, promo_id, shipping_address, payment_method, total_amount)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (session['user_id'], promo_id, shipping_address, payment_method, total_amount)
                    )
                    order_id = cursor.lastrowid

                    # Insert each item (trg_order_item_deduct_stock)
                    for item in cart_items:
                        cursor.execute(
                            """
                            INSERT INTO ORDER_ITEM (order_id, product_id, quantity, unit_price)
                            VALUES (%s, %s, %s, %s)
                            """,
                            (order_id, item['product_id'], item['quantity'], item['price'])
                        )

                    # Empty customer cart
                    cursor.execute("DELETE FROM CART_ITEM WHERE user_id = %s", (session['user_id'],))

                connection.commit()
                return redirect(url_for('orders', msg=f"Order #{order_id} placed successfully"))
            except ValueError as val_err:
                connection.rollback()
                error = str(val_err)
            finally:
                connection.close()

    # Load cart display and optional promo preview
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT ci.product_id,
                       ci.quantity,
                       p.name,
                       p.price,
                       ROUND(ci.quantity * p.price, 2) AS line_total
                FROM CART_ITEM ci
                JOIN PRODUCT p ON ci.product_id = p.product_id
                WHERE ci.user_id = %s
                """,
                (session['user_id'],)
            )
            items = cursor.fetchall()

            cursor.execute("SELECT address FROM USERS WHERE user_id = %s", (session['user_id'],))
            user_row = cursor.fetchone()
            default_address = (user_row['address'] or '') if user_row else ''

            subtotal = sum((item['line_total'] for item in items), Decimal('0.00'))
            discount_amount = Decimal('0.00')

            if entered_promo and request.method == 'GET':
                cursor.execute(
                    """
                    SELECT pc.*,
                           (SELECT COUNT(*) FROM ORDERS o WHERE o.promo_id = pc.promo_id) AS used_count
                    FROM PROMO_CODE pc
                    WHERE pc.code = %s
                    """,
                    (entered_promo,)
                )
                promo = cursor.fetchone()
                if not promo:
                    error = "Invalid promo code"
                elif promo['is_active'] == 0:
                    error = "Promo code is inactive"
                elif promo['expiry_date'] < date.today():
                    error = "Promo code has expired"
                elif promo['used_count'] >= promo['max_uses']:
                    error = "Promo code maximum usage limit reached"
                else:
                    promo_preview = promo
                    discount_amount = (subtotal * promo['discount_percent'] / Decimal('100.00')).quantize(Decimal('0.01'))
    finally:
        connection.close()

    if not items:
        return redirect(url_for('cart'))

    final_total = (subtotal - discount_amount).quantize(Decimal('0.01'))
    return render_template(
        'checkout.html',
        items=items,
        subtotal=subtotal,
        discount_amount=discount_amount,
        final_total=final_total,
        default_address=default_address,
        entered_promo=entered_promo,
        promo_preview=promo_preview,
        error=error
    )


# C5) View past orders
@app.route('/orders')
def orders():
    if 'user_id' not in session or session.get('user_role') != 'customer':
        return redirect(url_for('login'))

    msg = request.args.get('msg', '').strip()
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT *
                FROM order_summary
                WHERE user_id = %s
                ORDER BY order_date DESC, order_id DESC
                """,
                (session['user_id'],)
            )
            past_orders = cursor.fetchall()

            cursor.execute(
                """
                SELECT oi.order_id,
                       oi.product_id,
                       p.name AS product_name,
                       oi.quantity,
                       oi.unit_price,
                       ROUND(oi.quantity * oi.unit_price, 2) AS line_total
                FROM ORDER_ITEM oi
                JOIN ORDERS o ON oi.order_id = o.order_id
                JOIN PRODUCT p ON oi.product_id = p.product_id
                WHERE o.user_id = %s
                ORDER BY oi.order_id DESC, oi.product_id ASC
                """,
                (session['user_id'],)
            )
            all_items = cursor.fetchall()
    finally:
        connection.close()

    items_by_order = {}
    for row in all_items:
        items_by_order.setdefault(row['order_id'], []).append(row)

    return render_template('orders.html', orders=past_orders, items_by_order=items_by_order, msg=msg)


# A1) List, add new products, and add categories/suppliers
@app.route('/admin/products')
def admin_products():
    if session.get('user_role') != 'admin':
        return redirect(url_for('shop'))

    msg = request.args.get('msg', '').strip()
    err = request.args.get('err', '').strip()

    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT * FROM product_details ORDER BY product_id ASC")
            products = cursor.fetchall()
            cursor.execute("SELECT * FROM CATEGORY ORDER BY category_id ASC")
            categories = cursor.fetchall()
            cursor.execute("SELECT * FROM SUPPLIER ORDER BY supplier_id ASC")
            suppliers = cursor.fetchall()
    finally:
        connection.close()

    return render_template(
        'admin_products.html',
        products=products,
        categories=categories,
        suppliers=suppliers,
        msg=msg,
        err=err
    )


# A1) Add a new product
@app.route('/admin/add_product', methods=['POST'])
def add_product():
    if session.get('user_role') != 'admin':
        return redirect(url_for('shop'))

    name = request.form.get('name', '').strip()
    description = request.form.get('description', '').strip()
    price = request.form.get('price', '0')
    stock_quantity = request.form.get('stock_quantity', '0')
    low_stock_threshold = request.form.get('low_stock_threshold', '5')
    category_id = request.form.get('category_id')
    supplier_id = request.form.get('supplier_id')
    filename = save_uploaded_image(request.files.get('image'))

    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO PRODUCT
                    (name, description, price, stock_quantity, low_stock_threshold, category_id, supplier_id, image_filename)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (name, description or None, price, stock_quantity, low_stock_threshold, category_id, supplier_id, filename)
            )
        connection.commit()
        return redirect(url_for('admin_products', msg="Product added"))
    finally:
        connection.close()


# A1) Edit an existing product
@app.route('/admin/edit_product/<int:id>', methods=['GET', 'POST'])
def edit_product(id):
    if session.get('user_role') != 'admin':
        return redirect(url_for('shop'))

    error = None
    connection = get_db_connection()
    try:
        if request.method == 'POST':
            name = request.form.get('name', '').strip()
            description = request.form.get('description', '').strip()
            price = request.form.get('price', '0')
            stock_quantity = request.form.get('stock_quantity', '0')
            low_stock_threshold = request.form.get('low_stock_threshold', '5')
            category_id = request.form.get('category_id')
            supplier_id = request.form.get('supplier_id')
            filename = save_uploaded_image(request.files.get('image'))


            with connection.cursor() as cursor:
                if filename:
                    cursor.execute(
                        """
                        UPDATE PRODUCT
                        SET name=%s, description=%s, price=%s, stock_quantity=%s,
                            low_stock_threshold=%s, category_id=%s, supplier_id=%s, image_filename=%s
                        WHERE product_id=%s
                        """,
                        (name, description or None, price, stock_quantity,
                            low_stock_threshold, category_id, supplier_id, filename, id)
                    )
                else:
                    cursor.execute(
                        """
                        UPDATE PRODUCT
                        SET name=%s, description=%s, price=%s, stock_quantity=%s,
                            low_stock_threshold=%s, category_id=%s, supplier_id=%s
                        WHERE product_id=%s
                        """,
                        (name, description or None, price, stock_quantity,
                            low_stock_threshold, category_id, supplier_id, id)
                    )
                connection.commit()
                return redirect(url_for('admin_products', msg="Product updated"))

        with connection.cursor() as cursor:
            cursor.execute("SELECT * FROM PRODUCT WHERE product_id = %s", (id,))
            product = cursor.fetchone()
            cursor.execute("SELECT * FROM CATEGORY ORDER BY name ASC")
            categories = cursor.fetchall()
            cursor.execute("SELECT * FROM SUPPLIER ORDER BY name ASC")
            suppliers = cursor.fetchall()
    finally:
        connection.close()

    return render_template(
        'edit_product.html',
        product=product,
        categories=categories,
        suppliers=suppliers,
        error=error
    )


@app.route('/admin/add_category', methods=['POST'])
def add_category():
    if session.get('user_role') != 'admin':
        return redirect(url_for('shop'))

    name = request.form.get('name', '').strip()
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute("INSERT INTO CATEGORY (name) VALUES (%s)", (name,))
        connection.commit()
        return redirect(url_for('admin_products', msg="Category added"))
    finally:
        connection.close()


@app.route('/admin/add_supplier', methods=['POST'])
def add_supplier():
    if session.get('user_role') != 'admin':
        return redirect(url_for('shop'))

    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip()
    phone = request.form.get('phone', '').strip()
    country = request.form.get('country', '').strip()

    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO SUPPLIER (name, email, phone, country) VALUES (%s, %s, %s, %s)",
                (name, email, phone, country)
            )
        connection.commit()
        return redirect(url_for('admin_products', msg="Supplier added"))
    finally:
        connection.close()


# A2 & A3) Stock tracking, supplier reorders, and arrival confirmation
@app.route('/admin/stock')
def admin_stock():
    if session.get('user_role') != 'admin':
        return redirect(url_for('shop'))

    msg = request.args.get('msg', '').strip()
    err = request.args.get('err', '').strip()

    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT *
                FROM product_details
                ORDER BY (stock_quantity <= low_stock_threshold) DESC,
                         stock_quantity ASC,
                         product_id ASC
                """
            )
            products = cursor.fetchall()

            cursor.execute(
                """
                SELECT so.supplier_order_id,
                       so.product_id,
                       p.name AS product_name,
                       s.name AS supplier_name,
                       s.country AS supplier_country,
                       so.quantity,
                       so.status,
                       so.order_date,
                       so.received_date
                FROM SUPPLIER_ORDER so
                JOIN PRODUCT p ON so.product_id = p.product_id
                JOIN SUPPLIER s ON p.supplier_id = s.supplier_id
                ORDER BY (so.status = 'pending') DESC, so.supplier_order_id DESC
                """
            )
            supplier_orders = cursor.fetchall()
    finally:
        connection.close()

    return render_template(
        'admin_stock.html',
        products=products,
        supplier_orders=supplier_orders,
        msg=msg,
        err=err
    )


# A2) Reorder low-stock product from its supplier
@app.route('/admin/reorder', methods=['POST'])
def reorder_product():
    if session.get('user_role') != 'admin':
        return redirect(url_for('shop'))

    product_id = request.form.get('product_id')
    quantity = request.form.get('quantity', '10')

    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO SUPPLIER_ORDER (product_id, quantity, status) VALUES (%s, %s, 'pending')",
                (product_id, quantity)
            )
        connection.commit()
        return redirect(url_for('admin_stock', msg="Supplier reorder created"))
    finally:
        connection.close()


# A3 & D3) Confirm supplier order arrival inside a transaction (trg_supplier_order_confirm_stock)
@app.route('/admin/confirm_supplier_order/<int:id>', methods=['POST'])
def confirm_supplier_order(id):
    if session.get('user_role') != 'admin':
        return redirect(url_for('shop'))

    connection = get_db_connection()
    try:
        connection.begin()
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT supplier_order_id FROM SUPPLIER_ORDER WHERE supplier_order_id = %s FOR UPDATE",
                (id,)
            )
            cursor.execute(
                "UPDATE SUPPLIER_ORDER SET status = 'received' WHERE supplier_order_id = %s",
                (id,)
            )
        connection.commit()
        return redirect(url_for('admin_stock', msg=f"Supplier order #{id} confirmed and stock updated"))
    finally:
        connection.close()


# A4) Create and manage promo codes
@app.route('/admin/promos')
def admin_promos():
    if session.get('user_role') != 'admin':
        return redirect(url_for('shop'))

    msg = request.args.get('msg', '').strip()
    err = request.args.get('err', '').strip()

    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT pc.promo_id,
                       pc.code,
                       pc.discount_percent,
                       pc.max_uses,
                       pc.expiry_date,
                       pc.is_active,
                       COUNT(o.order_id) AS used_count,
                       CASE
                           WHEN pc.is_active = 0 THEN 'Inactive'
                           WHEN pc.expiry_date < CURDATE() THEN 'Expired'
                           WHEN COUNT(o.order_id) >= pc.max_uses THEN 'Limit Reached'
                           ELSE 'Active'
                       END AS status_label
                FROM PROMO_CODE pc
                LEFT JOIN ORDERS o ON pc.promo_id = o.promo_id
                GROUP BY pc.promo_id, pc.code, pc.discount_percent, pc.max_uses, pc.expiry_date, pc.is_active
                ORDER BY pc.promo_id ASC
                """
            )
            promos = cursor.fetchall()
    finally:
        connection.close()

    return render_template('admin_promos.html', promos=promos, msg=msg, err=err)


@app.route('/admin/add_promo', methods=['POST'])
def add_promo():
    if session.get('user_role') != 'admin':
        return redirect(url_for('shop'))

    code = request.form.get('code', '').strip().upper()
    discount_percent = request.form.get('discount_percent')
    max_uses = request.form.get('max_uses')
    expiry_date = request.form.get('expiry_date')

    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO PROMO_CODE (code, discount_percent, max_uses, expiry_date, is_active)
                VALUES (%s, %s, %s, %s, 1)
                """,
                (code, discount_percent, max_uses, expiry_date)
            )
        connection.commit()
        return redirect(url_for('admin_promos', msg=f"Promo code {code} created"))
    finally:
        connection.close()


@app.route('/admin/toggle_promo/<int:id>', methods=['POST'])
def toggle_promo(id):
    if session.get('user_role') != 'admin':
        return redirect(url_for('shop'))

    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE PROMO_CODE SET is_active = 1 - is_active WHERE promo_id = %s",
                (id,)
            )
        connection.commit()
        return redirect(url_for('admin_promos', msg="Promo code status updated"))
    finally:
        connection.close()


@app.route('/admin/update_promo/<int:id>', methods=['POST'])
def update_promo(id):
    if session.get('user_role') != 'admin':
        return redirect(url_for('shop'))

    max_uses = request.form.get('max_uses')
    expiry_date = request.form.get('expiry_date')

    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE PROMO_CODE SET max_uses = %s, expiry_date = %s WHERE promo_id = %s",
                (max_uses, expiry_date, id)
            )
        connection.commit()
        return redirect(url_for('admin_promos', msg="Promo code updated"))
    finally:
        connection.close()


# A5) Reports: Sales, top customers, best sellers, pending supplier orders, promo usage
@app.route('/admin/reports')
def admin_reports():
    if session.get('user_role') != 'admin':
        return redirect(url_for('shop'))

    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            # 1. Sales Summary & Category Sales
            cursor.execute(
                """
                SELECT COUNT(order_id) AS total_orders,
                       COALESCE(SUM(subtotal_amount), 0) AS gross_sales,
                       COALESCE(SUM(discount_amount), 0) AS total_discounts,
                       COALESCE(SUM(total_amount), 0) AS net_revenue,
                       ROUND(COALESCE(AVG(total_amount), 0), 2) AS avg_order_value
                FROM order_summary
                """
            )
            sales_summary = cursor.fetchone()

            cursor.execute(
                """
                SELECT c.name AS category_name,
                       COALESCE(SUM(oi.quantity), 0) AS units_sold,
                       ROUND(COALESCE(SUM(oi.quantity * oi.unit_price), 0), 2) AS gross_revenue
                FROM CATEGORY c
                LEFT JOIN PRODUCT p ON c.category_id = p.category_id
                LEFT JOIN ORDER_ITEM oi ON p.product_id = oi.product_id
                GROUP BY c.category_id, c.name
                ORDER BY gross_revenue DESC
                """
            )
            category_sales = cursor.fetchall()

            # 2. Top Customers
            cursor.execute(
                """
                SELECT u.user_id,
                       u.name,
                       u.email,
                       COUNT(o.order_id) AS order_count,
                       ROUND(COALESCE(SUM(o.total_amount), 0), 2) AS total_spent
                FROM USERS u
                LEFT JOIN ORDERS o ON u.user_id = o.user_id
                WHERE u.role = 'customer'
                GROUP BY u.user_id, u.name, u.email
                ORDER BY total_spent DESC, order_count DESC
                """
            )
            top_customers = cursor.fetchall()

            # 3. Best Sellers
            cursor.execute(
                """
                SELECT p.product_id,
                       p.name,
                       c.name AS category_name,
                       COALESCE(SUM(oi.quantity), 0) AS units_sold,
                       ROUND(COALESCE(SUM(oi.quantity * oi.unit_price), 0), 2) AS product_revenue
                FROM PRODUCT p
                JOIN CATEGORY c ON p.category_id = c.category_id
                LEFT JOIN ORDER_ITEM oi ON p.product_id = oi.product_id
                GROUP BY p.product_id, p.name, c.name
                ORDER BY units_sold DESC, product_revenue DESC
                """
            )
            best_sellers = cursor.fetchall()

            # 4. Pending Supplier Orders
            cursor.execute(
                """
                SELECT so.supplier_order_id,
                       p.name AS product_name,
                       p.stock_quantity AS current_stock,
                       so.quantity AS ordered_qty,
                       s.name AS supplier_name,
                       s.email AS supplier_email,
                       so.order_date
                FROM SUPPLIER_ORDER so
                JOIN PRODUCT p ON so.product_id = p.product_id
                JOIN SUPPLIER s ON p.supplier_id = s.supplier_id
                WHERE so.status = 'pending'
                ORDER BY so.order_date ASC, so.supplier_order_id ASC
                """
            )
            pending_supplier_orders = cursor.fetchall()

            # 5. Promo Code Usage
            cursor.execute(
                """
                SELECT pc.code,
                       pc.discount_percent,
                       pc.max_uses,
                       COUNT(os.order_id) AS times_used,
                       ROUND(COALESCE(SUM(os.discount_amount), 0), 2) AS total_discount_given,
                       pc.expiry_date,
                       CASE
                           WHEN pc.is_active = 0 THEN 'Inactive'
                           WHEN pc.expiry_date < CURDATE() THEN 'Expired'
                           WHEN COUNT(os.order_id) >= pc.max_uses THEN 'Limit Reached'
                           ELSE 'Active'
                       END AS status_label
                FROM PROMO_CODE pc
                LEFT JOIN order_summary os ON pc.promo_id = os.promo_id
                GROUP BY pc.promo_id, pc.code, pc.discount_percent, pc.max_uses, pc.expiry_date, pc.is_active
                ORDER BY times_used DESC, pc.promo_id ASC
                """
            )
            promo_usage = cursor.fetchall()
    finally:
        connection.close()

    return render_template(
        'admin_reports.html',
        sales_summary=sales_summary,
        category_sales=category_sales,
        top_customers=top_customers,
        best_sellers=best_sellers,
        pending_supplier_orders=pending_supplier_orders,
        promo_usage=promo_usage
    )


if __name__ == '__main__':
    app.run(debug=True)
