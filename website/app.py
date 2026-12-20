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


@app.route('/shop', methods=['GET'])
def shop():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('shop.html')


if __name__ == '__main__':
    app.run(debug=True)
