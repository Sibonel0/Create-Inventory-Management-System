
import secrets
import hmac

from flask import (
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for
)

from app import models


def register_routes(app):

    # ========================================
    # CSRF PROTECTION
    # ========================================

    def csrf_token():

        if "csrf_token" not in session:

            session["csrf_token"] = (
                secrets.token_hex(32)
            )

        return session["csrf_token"]

    app.jinja_env.globals["csrf_token"] = csrf_token

    @app.before_request
    def csrf_protect():

        if request.method in {
            "POST", "PUT", "PATCH", "DELETE"
        }:

            expected = session.get("csrf_token")
            submitted = request.form.get("csrf_token")

            if (
                not expected
                or not submitted
                or not hmac.compare_digest(
                    expected.encode("utf-8"),
                    submitted.encode("utf-8")
                )
            ):

                abort(400, "Invalid CSRF token.")

    # ========================================
    # SHARED HELPERS
    # ========================================

    def get_filters():

        search_term = (
            request.args.get("search", "").strip()
            or None
        )

        category = (
            request.args.get("category", "").strip()
            or None
        )

        return search_term, category

    def require_product(product_id):

        product = models.get_product_by_id(
            product_id
        )

        if product is None:
            abort(404)

        return product

    def product_fields():

        name = request.form.get("name", "").strip()

        category = request.form.get(
            "category", ""
        ).strip()

        price = float(
            request.form.get("price", "")
        )

        return name, category, price

    def parse_integer(field, minimum=0):

        value = int(
            request.form.get(field, "")
        )

        if not minimum <= value <= 2**63 - 1:

            raise ValueError(
                f"Invalid {field}."
            )

        return value

    def render_dashboard():

        search_term, category = get_filters()

        return render_template(
            "index.html",
            products=models.get_products(
                search_term=search_term,
                category=category
            ),
            alerts=models.get_low_stock_alerts(),
            movements=models.get_stock_movements(),
            search_term=search_term or "",
            category=category or ""
        )

    # ========================================
    # DASHBOARD
    # ========================================

    @app.route("/")
    def index():

        return render_dashboard()

    # ========================================
    # PRODUCT CREATION
    # ========================================

    @app.route("/add", methods=["GET", "POST"])
    def add_product():

        if request.method == "POST":

            try:

                name, category, price = (
                    product_fields()
                )

                initial_stock = parse_integer(
                    "initial_stock"
                )

                models.add_product(
                    name,
                    category,
                    price,
                    initial_stock
                )

            except (
                ValueError,
                TypeError,
                OverflowError
            ):

                flash(
                    "Enter valid product details. "
                    "Price and stock cannot be negative.",
                    "error"
                )

                return render_template(
                    "add_product.html"
                ), 400

            flash(
                "Product added successfully.",
                "success"
            )

            return redirect(url_for("index"))

        return render_template("add_product.html")

    # ========================================
    # PRODUCT EDITING
    # ========================================

    @app.route(
        "/edit/<int:product_id>",
        methods=["GET", "POST"]
    )
    def edit_product(product_id):

        product = require_product(product_id)

        if request.method == "POST":

            try:

                name, category, price = (
                    product_fields()
                )

                updated = models.update_product(
                    product_id,
                    name,
                    category,
                    price
                )

            except (
                ValueError,
                TypeError,
                OverflowError
            ):

                flash(
                    "Enter valid product details.",
                    "error"
                )

                return render_template(
                    "edit_product.html",
                    product=product
                ), 400

            if not updated:
                abort(404)

            flash(
                "Product updated successfully.",
                "success"
            )

            return redirect(url_for("index"))

        return render_template(
            "edit_product.html",
            product=product
        )

    # ========================================
    # PRODUCT ARCHIVING
    # ========================================

    @app.route(
        "/delete/<int:product_id>",
        methods=["POST"]
    )
    def delete_product(product_id):

        require_product(product_id)

        if not models.delete_product(product_id):
            abort(404)

        flash(
            "Product archived successfully.",
            "success"
        )

        return redirect(url_for("index"))

    # ========================================
    # PRODUCT SEARCH
    # ========================================

    @app.route("/search")
    def search():

        search_term, category = get_filters()

        products = models.get_products(
            search_term=search_term,
            category=category
        )

        return render_template(
            "search.html",
            products=products,
            search_term=search_term or "",
            category=category or ""
        )

    # ========================================
    # STOCK MOVEMENTS
    # ========================================

    @app.route("/stock", methods=["POST"])
    def log_stock_movement():

        try:

            product_id = parse_integer(
                "product_id",
                minimum=1
            )

            quantity = parse_integer(
                "quantity",
                minimum=1
            )

            movement_type = request.form.get(
                "movement_type", ""
            )

            if movement_type not in ("in", "out"):

                raise ValueError(
                    "Invalid movement type."
                )

        except (
            ValueError,
            TypeError,
            OverflowError
        ):

            flash(
                "Invalid stock movement details.",
                "error"
            )

            return redirect(url_for("index"))

        require_product(product_id)

        try:

            models.log_stock_movement(
                product_id,
                movement_type,
                quantity
            )

        except (ValueError, OverflowError):

            require_product(product_id)

            flash(
                "Stock movement rejected. "
                "Check the quantity and available stock.",
                "error"
            )

            return redirect(url_for("index"))

        flash(
            "Stock movement recorded successfully.",
            "success"
        )

        return redirect(url_for("index"))

    # ========================================
    # LOW-STOCK ALERTS
    # ========================================

    @app.route("/alerts")
    def alerts():

        return render_dashboard()
