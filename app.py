import hmac
import math
import os
import re
import secrets
import sqlite3
from datetime import date, datetime

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from database import DB_PATH, get_db_connection, init_db

MAX_NAME_LENGTH = 100
MAX_STOCK = 1_000_000
MAX_PRICE = 10_000_000

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["DATABASE"] = DB_PATH


def get_csrf_token():
    """Return the session CSRF token, creating one if absent."""
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_hex(32)
        session["csrf_token"] = token
    return token


def is_valid_csrf(submitted_token):
    """Validate a submitted CSRF token against the session token."""
    expected_token = session.get("csrf_token")
    if not expected_token or not isinstance(submitted_token, str):
        return False
    return hmac.compare_digest(expected_token, submitted_token)


@app.context_processor
def inject_csrf_token():
    return {"csrf_token": get_csrf_token()}


@app.after_request
def add_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    return response


@app.template_filter("format_price")
def format_price(value):
    """Render whole prices without decimals and fractional prices with 2 decimals."""
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return value
    if numeric.is_integer():
        return str(int(numeric))
    return f"{numeric:.2f}"


def classify_expiry(expiry_date_str, today=None):
    """Calculate days remaining and risk category for a YYYY-MM-DD expiry date."""
    current_date = today or date.today()
    try:
        expiry = datetime.strptime(expiry_date_str, "%Y-%m-%d").date()
        if expiry.strftime("%Y-%m-%d") != expiry_date_str:
            raise ValueError("Non-canonical date format")
    except (TypeError, ValueError):
        return None, "Unknown"

    days_left = (expiry - current_date).days

    if days_left < 0:
        risk = "Expired"
    elif days_left <= 2:
        risk = "High"
    elif days_left <= 7:
        risk = "Medium"
    else:
        risk = "Low"

    return days_left, risk


def validate_product_form(form):
    """Validate and normalize product form fields."""
    name = form.get("name", "").strip()
    stock_raw = form.get("stock", "").strip()
    price_raw = form.get("price", "").strip()
    expiry_date = form.get("expiry_date", "").strip()

    form_data = {
        "name": name,
        "stock": stock_raw,
        "price": price_raw,
        "expiry_date": expiry_date,
    }
    errors = []

    if not name:
        errors.append("Product name is required.")
    elif len(name) > MAX_NAME_LENGTH:
        errors.append(f"Product name must be {MAX_NAME_LENGTH} characters or fewer.")

    stock = None
    if not stock_raw:
        errors.append("Stock quantity is required.")
    elif not re.fullmatch(r"-?[0-9]+", stock_raw):
        errors.append("Stock must be a whole number.")
    else:
        stock = int(stock_raw)
        if stock < 0:
            errors.append("Stock cannot be negative.")
        elif stock > MAX_STOCK:
            errors.append(f"Stock must be {MAX_STOCK:,} or less.")

    price = None
    if not price_raw:
        errors.append("Price is required.")
    else:
        try:
            parsed_price = float(price_raw)
        except ValueError:
            errors.append("Price must be a valid number.")
        else:
            if not math.isfinite(parsed_price):
                errors.append("Price must be a finite number.")
            elif parsed_price <= 0:
                errors.append("Price must be greater than 0.")
            elif parsed_price > MAX_PRICE:
                errors.append(f"Price must be {MAX_PRICE:,} or less.")
            else:
                rounded_price = round(parsed_price, 2)
                if rounded_price <= 0:
                    errors.append("Price must be at least 0.01.")
                else:
                    price = (
                        int(rounded_price)
                        if rounded_price.is_integer()
                        else rounded_price
                    )

    if not expiry_date:
        errors.append("Expiry date is required.")
    else:
        try:
            parsed_date = datetime.strptime(expiry_date, "%Y-%m-%d").date()
            if parsed_date.strftime("%Y-%m-%d") != expiry_date:
                raise ValueError("Non-canonical date format")
        except ValueError:
            errors.append("Expiry date must be a valid date in YYYY-MM-DD format.")

    if errors:
        return None, errors, form_data

    return (
        {
            "name": name,
            "stock": stock,
            "price": price,
            "expiry_date": expiry_date,
        },
        [],
        form_data,
    )


def ensure_database():
    """Initialize the database schema on startup if the file or table is missing."""
    init_db(app.config["DATABASE"])


@app.route("/")
def dashboard():
    conn = None
    try:
        conn = get_db_connection(app.config["DATABASE"])
        products = conn.execute(
            "SELECT id, name, stock, price, expiry_date FROM products"
        ).fetchall()
    except sqlite3.Error:
        app.logger.exception("Failed to read products from database.")
        return (
            render_template(
                "error.html",
                code=500,
                title="Database Error",
                message="Could not load inventory records right now. Please try again later.",
            ),
            500,
        )
    finally:
        if conn is not None:
            conn.close()

    products_list = []
    today = date.today()

    for product in products:
        days_left, risk = classify_expiry(product["expiry_date"], today=today)
        products_list.append(
            {
                "id": product["id"],
                "name": product["name"],
                "stock": product["stock"],
                "price": product["price"],
                "expiry_date": product["expiry_date"],
                "days_left": days_left,
                "risk": risk,
            }
        )

    products_list.sort(
        key=lambda item: (
            item["days_left"] is None,
            item["days_left"] if item["days_left"] is not None else 0,
            item["id"],
        )
    )

    total_products = len(products_list)
    total_stock = sum(product["stock"] for product in products_list)
    expired_count = sum(1 for product in products_list if product["risk"] == "Expired")
    high_risk = sum(1 for product in products_list if product["risk"] == "High")
    medium_risk = sum(1 for product in products_list if product["risk"] == "Medium")
    low_risk = sum(1 for product in products_list if product["risk"] == "Low")

    return render_template(
        "index.html",
        products=products_list,
        total_products=total_products,
        total_stock=total_stock,
        expired_count=expired_count,
        high_risk=high_risk,
        medium_risk=medium_risk,
        low_risk=low_risk,
        today_display=today.strftime("%d %b %Y"),
    )


@app.route("/add", methods=["GET", "POST"])
def add_product():
    if request.method == "POST":
        form_data = {
            "name": request.form.get("name", "").strip(),
            "stock": request.form.get("stock", "").strip(),
            "price": request.form.get("price", "").strip(),
            "expiry_date": request.form.get("expiry_date", "").strip(),
        }

        if not is_valid_csrf(request.form.get("csrf_token")):
            return (
                render_template(
                    "add_product.html",
                    errors=["Invalid or expired form token. Please submit the form again."],
                    form_data=form_data,
                ),
                400,
            )

        cleaned, errors, form_data = validate_product_form(request.form)
        if errors:
            return (
                render_template(
                    "add_product.html",
                    errors=errors,
                    form_data=form_data,
                ),
                400,
            )

        conn = None
        try:
            conn = get_db_connection(app.config["DATABASE"])
            conn.execute(
                """
                INSERT INTO products (name, stock, price, expiry_date)
                VALUES (?, ?, ?, ?)
                """,
                (
                    cleaned["name"],
                    cleaned["stock"],
                    cleaned["price"],
                    cleaned["expiry_date"],
                ),
            )
            conn.commit()
        except sqlite3.Error:
            if conn is not None:
                conn.rollback()
            app.logger.exception("Failed to insert product into database.")
            return (
                render_template(
                    "add_product.html",
                    errors=["Could not save the product due to a database error. Please try again."],
                    form_data=form_data,
                ),
                500,
            )
        finally:
            if conn is not None:
                conn.close()

        _, risk = classify_expiry(cleaned["expiry_date"])
        if risk == "Expired":
            flash(
                f"Added '{cleaned['name']}' (marked as Expired based on its expiry date).",
                "success",
            )
        else:
            flash(f"Added '{cleaned['name']}' successfully.", "success")
        return redirect(url_for("dashboard"))

    return render_template("add_product.html", errors=[], form_data={})


@app.route("/delete/<int:product_id>", methods=["POST"])
def delete_product(product_id):
    if not is_valid_csrf(request.form.get("csrf_token")):
        return (
            render_template(
                "error.html",
                code=400,
                title="Invalid Request",
                message="Invalid or expired form token. Please return to the dashboard and try again.",
            ),
            400,
        )

    if product_id <= 0:
        flash("Invalid product ID.", "error")
        return redirect(url_for("dashboard"))

    conn = None
    try:
        conn = get_db_connection(app.config["DATABASE"])
        product = conn.execute(
            "SELECT name FROM products WHERE id = ?",
            (product_id,),
        ).fetchone()

        if product is None:
            flash(f"Product #{product_id} was not found.", "error")
            return redirect(url_for("dashboard"))

        cursor = conn.execute(
            "DELETE FROM products WHERE id = ?",
            (product_id,),
        )
        if cursor.rowcount == 0:
            conn.rollback()
            flash(f"Product #{product_id} was not found.", "error")
            return redirect(url_for("dashboard"))

        conn.commit()
    except sqlite3.Error:
        if conn is not None:
            conn.rollback()
        app.logger.exception("Failed to delete product %s from database.", product_id)
        flash("Database error while deleting the product. Please try again.", "error")
        return redirect(url_for("dashboard"))
    finally:
        if conn is not None:
            conn.close()

    flash(f"Deleted '{product['name']}' successfully.", "success")
    return redirect(url_for("dashboard"))


@app.errorhandler(404)
def handle_not_found(_error):
    return (
        render_template(
            "error.html",
            code=404,
            title="Page Not Found",
            message="The requested page or product ID could not be found.",
        ),
        404,
    )


@app.errorhandler(405)
def handle_method_not_allowed(_error):
    return (
        render_template(
            "error.html",
            code=405,
            title="Method Not Allowed",
            message="This action cannot be performed with that request method. Please use the buttons on the dashboard.",
        ),
        405,
    )


@app.errorhandler(500)
def handle_server_error(_error):
    return (
        render_template(
            "error.html",
            code=500,
            title="Internal Server Error",
            message="Something went wrong while processing your request.",
        ),
        500,
    )


ensure_database()


if __name__ == "__main__":
    debug_enabled = os.environ.get("FLASK_DEBUG", "0").lower() in ("1", "true", "yes")
    app.run(debug=debug_enabled)
