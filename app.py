
from flask import Flask, render_template, request, redirect, session, url_for
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "finance_assistant_secret_key"

def connect_db():
    return sqlite3.connect("finance.db")

def create_tables():
    con = connect_db()
    cur = con.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS transactions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        description TEXT,
        amount REAL,
        type TEXT,
        category TEXT,
        date TEXT DEFAULT CURRENT_DATE
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS budgets(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        category TEXT,
        amount REAL
    )
    """)

    con.commit()
    con.close()

def predict_category(description):
    text = description.lower()

    categories = {
        "Food": ["food", "restaurant", "lunch", "dinner"],
        "Travel": ["bus", "train", "taxi", "petrol"],
        "Shopping": ["shop", "clothes", "amazon"],
        "Education": ["book", "college", "course"],
        "Health": ["hospital", "medicine", "doctor"]
    }

    for category, words in categories.items():
        if any(word in text for word in words):
            return category

    return "Other"

@app.route("/")
def home():
    if "user_id" not in session:
        return redirect(url_for("login"))

    con = connect_db()
    cur = con.cursor()

    cur.execute(
        "SELECT * FROM transactions WHERE user_id=?",
        (session["user_id"],)
    )
    transactions = cur.fetchall()

    cur.execute(
        "SELECT SUM(amount) FROM transactions WHERE user_id=? AND type='Income'",
        (session["user_id"],)
    )
    income = cur.fetchone()[0] or 0

    cur.execute(
        "SELECT SUM(amount) FROM transactions WHERE user_id=? AND type='Expense'",
        (session["user_id"],)
    )
    expense = cur.fetchone()[0] or 0

    con.close()

    return render_template(
        "index.html",
        transactions=transactions,
        income=income,
        expense=expense,
        balance=income-expense
    )

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = generate_password_hash(request.form["password"])

        try:
            con = connect_db()
            con.execute(
                "INSERT INTO users(username,password) VALUES(?,?)",
                (username, password)
            )
            con.commit()
            con.close()
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            return "Username already exists"

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        con = connect_db()
        user = con.execute(
            "SELECT id, username, password FROM users WHERE username=?",
            (username,)
        ).fetchone()
        con.close()

        if user and check_password_hash(user[2], password):
            session["user_id"] = user[0]
            return redirect(url_for("home"))

        return "Invalid username or password"

    return render_template("login.html")
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        con = connect_db()
        user = con.execute(
            "SELECT id, username, password FROM users WHERE username=?",
            (username,)
        ).fetchone()
        con.close()

        if user and check_password_hash(user[2], password):
            session["user_id"] = user[0]
            return redirect(url_for("home"))

        return "Invalid username or password. Please register again."

    return render_template("login.html")
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        con = connect_db()
        user = con.execute(
            "SELECT * FROM users WHERE username=?",
            (username,)
        ).fetchone()
        con.close()

        if user and check_password_hash(user[2], password):
            session["user_id"] = user[0]
            return redirect(url_for("home"))

        return "Invalid username or password"

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/add", methods=["POST"])
def add_transaction():
    if "user_id" not in session:
        return redirect(url_for("login"))

    description = request.form["description"]
    amount = float(request.form["amount"])
    transaction_type = request.form["type"]

    if amount <= 0 or transaction_type not in ["Income", "Expense"]:
        return "Invalid transaction"

    category = predict_category(description)

    con = connect_db()
    con.execute("""
        INSERT INTO transactions
        (user_id, description, amount, type, category)
        VALUES (?, ?, ?, ?, ?)
    """, (
        session["user_id"],
        description,
        amount,
        transaction_type,
        category
    ))
    con.commit()
    con.close()

    return redirect(url_for("home"))

@app.route("/budgets", methods=["GET", "POST"])
def budgets():
    if "user_id" not in session:
        return redirect(url_for("login"))

    con = connect_db()

    if request.method == "POST":
        category = request.form["category"]
        amount = float(request.form["amount"])

        if amount <= 0:
            con.close()
            return "Invalid budget amount"

        con.execute(
            "INSERT INTO budgets(user_id,category,amount) VALUES(?,?,?)",
            (session["user_id"], category, amount)
        )
        con.commit()

    data = con.execute(
        "SELECT category,amount FROM budgets WHERE user_id=?",
        (session["user_id"],)
    ).fetchall()

    con.close()
    return render_template("budgets.html", budgets=data)

@app.route("/insights")
def insights():
    if "user_id" not in session:
        return redirect(url_for("login"))

    con = connect_db()

    rows = con.execute("""
        SELECT category, SUM(amount)
        FROM transactions
        WHERE user_id=? AND type='Expense'
        GROUP BY category
    """, (session["user_id"],)).fetchall()

    con.close()

    total_expense = sum(row[1] for row in rows)

    if rows:
        highest = max(rows, key=lambda x: x[1])
        message = "Your highest spending category is " + highest[0]
    else:
        highest = ("None", 0)
        message = "Add transactions to receive spending insights."

    return render_template(
        "insights.html",
        message=message,
        rows=rows,
        total_expense=total_expense,
        highest=highest
    )
