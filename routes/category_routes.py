from flask import Blueprint, jsonify, request
from database.db import mysql
import MySQLdb.cursors

category_bp = Blueprint("category", __name__)


def _clean(row):
    item = dict(row)
    if item.get("created_at") is not None:
        item["created_at"] = str(item["created_at"])
    return item


# GET /api/categories   (with number of products in each category)
@category_bp.route("/categories", methods=["GET"])
def get_categories():
    cursor = None
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("""
            SELECT c.id, c.parent_id, c.name, c.image, c.description,
                   c.created_at, COUNT(p.id) AS product_count
            FROM categories c
            LEFT JOIN products p ON p.category_id = c.id
            GROUP BY c.id
            ORDER BY c.id
        """)
        return jsonify([_clean(r) for r in cursor.fetchall()]), 200
    except Exception as e:
        print("GET CATEGORIES ERROR:", str(e))
        return jsonify({"status": "error",
                        "message": "Could not fetch categories",
                        "error": str(e)}), 500
    finally:
        if cursor:
            cursor.close()


# POST /api/categories   { name, description?, image? }
@category_bp.route("/categories", methods=["POST"])
def add_category():
    cursor = None
    try:
        data = request.get_json(silent=True) or request.form
        name = (data.get("name") or "").strip()
        if not name:
            return jsonify({"status": "error",
                            "message": "Category name is required"}), 400

        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

        # block duplicates (case-insensitive)
        cursor.execute("SELECT id FROM categories WHERE LOWER(name)=LOWER(%s)", (name,))
        if cursor.fetchone():
            return jsonify({"status": "error",
                            "message": "Category already exists"}), 409

        cursor.execute(
            "INSERT INTO categories (name, description, image) VALUES (%s,%s,%s)",
            (name, (data.get("description") or None), (data.get("image") or None)))
        mysql.connection.commit()
        return jsonify({"status": "success", "message": "Category added",
                        "category_id": cursor.lastrowid}), 201
    except Exception as e:
        mysql.connection.rollback()
        print("ADD CATEGORY ERROR:", str(e))
        return jsonify({"status": "error", "message": "Could not add category",
                        "error": str(e)}), 500
    finally:
        if cursor:
            cursor.close()


# PUT /api/categories/<id>   { name, description?, image? }
@category_bp.route("/categories/<int:id>", methods=["PUT"])
def update_category(id):
    cursor = None
    try:
        data = request.get_json(silent=True) or request.form
        name = (data.get("name") or "").strip()
        if not name:
            return jsonify({"status": "error",
                            "message": "Category name is required"}), 400

        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute(
            "SELECT id FROM categories WHERE LOWER(name)=LOWER(%s) AND id<>%s",
            (name, id))
        if cursor.fetchone():
            return jsonify({"status": "error",
                            "message": "Another category has this name"}), 409

        cursor.execute(
            "UPDATE categories SET name=%s, description=%s, image=%s WHERE id=%s",
            (name, data.get("description") or None, data.get("image") or None, id))
        mysql.connection.commit()
        return jsonify({"status": "success", "message": "Category updated"}), 200
    except Exception as e:
        mysql.connection.rollback()
        print("UPDATE CATEGORY ERROR:", str(e))
        return jsonify({"status": "error", "message": "Could not update category",
                        "error": str(e)}), 500
    finally:
        if cursor:
            cursor.close()


# DELETE /api/categories/<id>   (refused while products still use it)
@category_bp.route("/categories/<int:id>", methods=["DELETE"])
def delete_category(id):
    cursor = None
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

        cursor.execute("SELECT id FROM categories WHERE id = %s", (id,))
        if not cursor.fetchone():
            return jsonify({"status": "error",
                            "message": "Category not found"}), 404

        cursor.execute("SELECT COUNT(*) AS n FROM products WHERE category_id = %s", (id,))
        count = cursor.fetchone()["n"]
        if count:
            return jsonify({
                "status": "error",
                "message": f"Cannot delete: {count} product(s) still use this category. "
                           "Move them to another category first."
            }), 409

        cursor.execute("DELETE FROM categories WHERE id = %s", (id,))
        mysql.connection.commit()
        return jsonify({"status": "success",
                        "message": "Category deleted successfully"}), 200
    except Exception as e:
        mysql.connection.rollback()
        print("DELETE CATEGORY ERROR:", str(e))
        return jsonify({"status": "error", "message": "Could not delete category",
                        "error": str(e)}), 500
    finally:
        if cursor:
            cursor.close()