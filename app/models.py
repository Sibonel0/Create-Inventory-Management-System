
"""
Inventory database access and business logic.

Uses Flask application contexts and the Python
standard-library SQLite interface.
"""

import math
import sqlite3

from flask import current_app, g


# ============================================================
# DATABASE CONNECTION
# ============================================================

def get_db():

    if "db" not in g:

        g.db = sqlite3.connect(
            current_app.config["DATABASE"],
            timeout=10
        )

        g.db.row_factory = sqlite3.Row

        g.db.execute(
            "PRAGMA foreign_keys = ON"
        )

    return g.db


def close_db(error=None):

    db = g.pop("db", None)

    if db is not None:
        db.close()


def init_db():

    db = get_db()

    db.executescript("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL CHECK (price >= 0),
            initial_stock INTEGER NOT NULL
                CHECK (
                    typeof(initial_stock) = 'integer'
                    AND initial_stock >= 0
                ),
            created_at TEXT NOT NULL
                DEFAULT CURRENT_TIMESTAMP,
            archived INTEGER NOT NULL DEFAULT 0
                CHECK (archived IN (0, 1))
        );

        CREATE TABLE IF NOT EXISTS stock_movements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            movement_type TEXT NOT NULL
                CHECK (movement_type IN ('in', 'out')),
            quantity INTEGER NOT NULL
                CHECK (
                    typeof(quantity) = 'integer'
                    AND quantity > 0
                ),
            timestamp TEXT NOT NULL
                DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id)
                REFERENCES products(id)
                ON DELETE RESTRICT
        );

        CREATE INDEX IF NOT EXISTS idx_products_name
            ON products(name);

        CREATE INDEX IF NOT EXISTS idx_products_category
            ON products(category);

        CREATE INDEX IF NOT EXISTS idx_movements_product
            ON stock_movements(product_id);

        CREATE TRIGGER IF NOT EXISTS
            prevent_initial_stock_change
        BEFORE UPDATE OF initial_stock ON products
        WHEN NEW.initial_stock != OLD.initial_stock
        BEGIN
            SELECT RAISE(
                ABORT,
                'Initial stock cannot be changed'
            );
        END;
    """)

    db.commit()


def init_app(app):

    app.teardown_appcontext(close_db)

    with app.app_context():
        init_db()


# ============================================================
# INPUT VALIDATION
# ============================================================

def _validate_product_fields(name, category, price):

    if not isinstance(name, str) or not name.strip():
        raise ValueError("Product name is required.")

    if (
        not isinstance(category, str)
        or not category.strip()
    ):
        raise ValueError("Product category is required.")

    if (
        isinstance(price, bool)
        or not isinstance(price, (int, float))
    ):
        raise ValueError("Price must be numeric.")

    if not math.isfinite(price) or price < 0:
        raise ValueError(
            "Price must be finite and non-negative."
        )

    return (
        name.strip(),
        category.strip(),
        float(price)
    )


def _validate_initial_stock(initial_stock):

    if type(initial_stock) is not int:

        raise ValueError(
            "Initial stock must be an integer."
        )

    if initial_stock < 0:

        raise ValueError(
            "Initial stock cannot be negative."
        )


# ============================================================
# SHARED STOCK CALCULATION
# ============================================================

_PRODUCT_SELECT = """
    SELECT
        p.id,
        p.name,
        p.category,
        p.price,
        p.initial_stock,
        p.created_at,
        p.archived,
        p.initial_stock + COALESCE(
            (
                SELECT SUM(
                    CASE
                        WHEN sm.movement_type = 'in'
                            THEN sm.quantity
                        WHEN sm.movement_type = 'out'
                            THEN -sm.quantity
                        ELSE 0
                    END
                )
                FROM stock_movements AS sm
                WHERE sm.product_id = p.id
            ),
            0
        ) AS current_stock
    FROM products AS p
"""


# ============================================================
# PRODUCT MANAGEMENT
# ============================================================

def get_product_by_id(product_id):

    return get_db().execute(
        _PRODUCT_SELECT + """
            WHERE p.id = ?
              AND p.archived = 0
        """,
        (product_id,)
    ).fetchone()


def get_products(search_term=None, category=None):

    query = (
        _PRODUCT_SELECT
        + " WHERE p.archived = 0"
    )

    parameters = []

    if search_term:

        search_value = f"%{search_term}%"

        query += """
            AND (
                p.name LIKE ?
                OR p.category LIKE ?
            )
        """

        parameters.extend([
            search_value,
            search_value
        ])

    if category:

        query += " AND p.category = ?"

        parameters.append(category)

    query += " ORDER BY p.name, p.id"

    return get_db().execute(
        query,
        parameters
    ).fetchall()


def add_product(
    name,
    category,
    price,
    initial_stock
):

    name, category, price = (
        _validate_product_fields(
            name,
            category,
            price
        )
    )

    _validate_initial_stock(initial_stock)

    db = get_db()

    with db:

        cursor = db.execute("""
            INSERT INTO products (
                name,
                category,
                price,
                initial_stock
            )
            VALUES (?, ?, ?, ?)
        """, (
            name,
            category,
            price,
            initial_stock
        ))

        product_id = cursor.lastrowid

    return product_id


def update_product(
    product_id,
    name,
    category,
    price
):

    name, category, price = (
        _validate_product_fields(
            name,
            category,
            price
        )
    )

    db = get_db()

    with db:

        cursor = db.execute("""
            UPDATE products
            SET
                name = ?,
                category = ?,
                price = ?
            WHERE id = ?
              AND archived = 0
        """, (
            name,
            category,
            price,
            product_id
        ))

        updated = cursor.rowcount > 0

    return updated


def delete_product(product_id):

    """
    Archive a product without deleting its stock history.
    """

    db = get_db()

    with db:

        cursor = db.execute("""
            UPDATE products
            SET archived = 1
            WHERE id = ?
              AND archived = 0
        """, (product_id,))

        archived = cursor.rowcount > 0

    return archived


# ============================================================
# STOCK MANAGEMENT
# ============================================================

def log_stock_movement(
    product_id,
    movement_type,
    quantity
):

    if movement_type not in ("in", "out"):

        raise ValueError(
            "Movement type must be 'in' or 'out'."
        )

    if type(quantity) is not int or quantity <= 0:

        raise ValueError(
            "Quantity must be a positive integer."
        )

    db = get_db()

    # Acquire the write reservation before reading
    # the stock balance. This serializes competing
    # stock movement transactions.

    db.execute("BEGIN IMMEDIATE")

    try:

        product = db.execute(
            _PRODUCT_SELECT + """
                WHERE p.id = ?
                  AND p.archived = 0
            """,
            (product_id,)
        ).fetchone()

        if product is None:

            raise ValueError(
                "Product does not exist or is archived."
            )

        current_stock = product["current_stock"]

        if (
            movement_type == "out"
            and quantity > current_stock
        ):

            raise ValueError(
                "Insufficient stock for outgoing movement."
            )

        cursor = db.execute("""
            INSERT INTO stock_movements (
                product_id,
                movement_type,
                quantity
            )
            VALUES (?, ?, ?)
        """, (
            product_id,
            movement_type,
            quantity
        ))

        movement_id = cursor.lastrowid

        db.commit()

        return movement_id

    except Exception:

        db.rollback()

        raise


def get_stock_movements(product_id=None):

    query = """
        SELECT
            id,
            product_id,
            movement_type,
            quantity,
            timestamp
        FROM stock_movements
    """

    parameters = []

    if product_id is not None:

        query += " WHERE product_id = ?"

        parameters.append(product_id)

    query += " ORDER BY timestamp DESC, id DESC"

    return get_db().execute(
        query,
        parameters
    ).fetchall()


# ============================================================
# LOW-STOCK ALERTS
# ============================================================

def get_low_stock_alerts(threshold=5):

    if type(threshold) is not int or threshold < 0:

        raise ValueError(
            "Threshold must be a non-negative integer."
        )

    query = """
        SELECT *
        FROM (
    """ + _PRODUCT_SELECT + """
            WHERE p.archived = 0
        ) AS inventory
        WHERE current_stock < ?
        ORDER BY current_stock, name, id
    """

    return get_db().execute(
        query,
        (threshold,)
    ).fetchall()
