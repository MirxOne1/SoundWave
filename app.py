import os
import re
import secrets
import sqlite3
from pathlib import Path

import click
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
root = Path(__file__).resolve().parent
app.config.update(SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
                  DATABASE=root / "instance" / "store.db", SESSION_COOKIE_SAMESITE="Lax",
                  MAX_CONTENT_LENGTH=65536)
categories = ["Гітари", "Клавішні", "Ударні", "Студійне обладнання"]


def db():
    if "db" not in g:
        path = Path(app.config["DATABASE"])
        path.parent.mkdir(exist_ok=True, parents=True)
        g.db = sqlite3.connect(path)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys=ON")
        g.db.executescript((root / "schema.sql").read_text(encoding="utf8"))
        g.db.create_function("fold", 1, str.casefold)
    return g.db


@app.teardown_appcontext
def close(error):
    if "db" in g:
        g.db.close()


def rows(sql, args=()):
    return db().execute(sql, args).fetchall()


def save(sql, args):
    with db() as conn:
        conn.execute(sql, args)


@app.cli.command("demo")
def demo():
    if not rows("SELECT 1 FROM products LIMIT 1"):
        db().executescript((root / "demo.sql").read_text(encoding="utf8"))
    click.echo("Products: " + str(len(rows("SELECT id FROM products"))))


@app.cli.command("promote")
@click.argument("email")
def promote(email):
    if not rows("SELECT id FROM users WHERE email=?", (email.lower(),)):
        raise click.ClickException("Register this account first")
    save("UPDATE users SET is_admin=1 WHERE email=?", (email.lower(),))
    click.echo("Admin enabled")


@app.before_request
def identify():
    if request.endpoint == "static":
        return
    if request.method == "POST" and (not session.get("csrf") or
            request.form.get("csrf") != session["csrf"]):
        abort(400)
    session.setdefault("csrf", secrets.token_hex(24))
    g.user = db().execute("SELECT * FROM users WHERE id=?", (session.get("uid"),)).fetchone()


def product(pid):
    item = db().execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    return item or abort(404)


@app.route("/")
@app.route("/catalog")
def catalog():
    q = request.args.get("q", "").strip()[:100]
    cat = request.args.get("cat", "")
    items = rows("""SELECT * FROM products WHERE instr(fold(name),?)
                    AND (?='' OR category=?) ORDER BY id""", (q.casefold(), cat, cat))
    return render_template("catalog.html", items=items, cats=categories, cat=cat, q=q)


review_sql = """SELECT users.name, products.name AS title, rating, comment
                FROM reviews JOIN users ON users.id=user_id JOIN products ON products.id=product_id """


@app.get("/product/<int:pid>")
def detail(pid):
    return render_template("detail.html", p=product(pid),
                           reviews=rows(review_sql+"WHERE product_id=? ORDER BY reviews.id DESC", (pid,)))


@app.route("/reviews", methods=["GET", "POST"])
def reviews():
    if request.method == "POST":
        if not g.user:
            abort(403)
        pid = request.form.get("pid", type=int)
        rating = request.form.get("rating", type=int)
        comment = request.form.get("comment", "").strip()
        if rating not in range(1, 6) or not 1 <= len(comment) <= 1000:
            abort(400)
        product(pid)
        save("INSERT INTO reviews(user_id,product_id,rating,comment) VALUES(?,?,?,?)",
             (g.user["id"], pid, rating, comment))
        return redirect(url_for("detail", pid=pid))
    return render_template("reviews.html", items=rows("SELECT * FROM products"),
                           reviews=rows(review_sql+"ORDER BY reviews.id DESC"))


@app.route("/login", methods=["GET", "POST"])
@app.route("/register", methods=["GET", "POST"])
def account():
    new = request.path == "/register"
    if request.method == "POST":
        data = request.form
        email = data.get("email", "").strip().lower()
        name = data.get("name", "").strip()
        password = data.get("password", "")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or not 8 <= len(password) <= 128:
            flash("Перевірте пошту та пароль (8–128 символів).")
        elif new and (not 1 <= len(name) <= 60 or password != data.get("confirm")):
            flash("Перевірте ім’я та збіг паролів.")
        else:
            if new:
                try:
                    save("INSERT INTO users(name,email,password_hash) VALUES(?,?,?)",
                         (name, email, generate_password_hash(password, method="pbkdf2:sha256")))
                except sqlite3.IntegrityError:
                    flash("Цю адресу вже зареєстровано.")
                    return redirect("/login")
            user = db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
            if user and check_password_hash(user["password_hash"], password):
                session.clear()
                session["uid"] = user["id"]
                return redirect("/")
            flash("Хибна пошта або пароль.")
    return render_template("account.html", new=new)


@app.post("/logout")
def logout():
    session.clear()
    return redirect("/")


@app.route("/admin", methods=["GET", "POST"])
def admin():
    if not g.user or not g.user["is_admin"]:
        abort(403)
    data = request.form
    pid = request.values.get("id", type=int)
    item = product(pid) if pid is not None else None
    if request.method == "POST":
        if data.get("action") == "delete" and item:
            save("DELETE FROM products WHERE id=?", (pid,))
        else:
            fields = [data.get(k, "").strip() for k in ("name", "category", "description", "specs")]
            price = data.get("price", type=int)
            if (not price or not 1 <= price <= 10000000 or fields[1] not in categories
                    or not all(fields) or len(fields[0]) > 100 or max(map(len, fields)) > 2000):
                abort(400)
            if item:
                save("UPDATE products SET name=?,category=?,description=?,specs=?,price=? WHERE id=?",
                     fields+[price, pid])
            else:
                save("INSERT INTO products(name,category,description,specs,price) VALUES(?,?,?,?,?)",
                     fields+[price])
        return redirect("/admin")
    return render_template("admin.html", p=item, items=rows("SELECT * FROM products"), cats=categories)


if __name__ == "__main__":
    app.run()

