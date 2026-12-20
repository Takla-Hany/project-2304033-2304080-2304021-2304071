import os
from flask import Flask, render_template, request, redirect, url_for, session
import bcrypt
import pymysql
from db import get_db_connection

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "fallback_dev_key")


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


if __name__ == '__main__':
    app.run(debug=True)
