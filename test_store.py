import unittest
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory


class Database(unittest.TestCase):
    def test_schema(self):
        conn = sqlite3.connect(":memory:")
        conn.execute("PRAGMA foreign_keys=ON")
        for name in ["schema.sql", "demo.sql"]:
            conn.executescript(Path(__file__).with_name(name).read_text(encoding="utf8"))
        self.assertEqual(conn.execute("SELECT count(*) FROM products").fetchone()[0], 12)
        from update_catalog import extend
        conn.execute("DELETE FROM products WHERE id>4")
        extend(conn)
        extend(conn)
        self.assertEqual([r[0] for r in conn.execute("SELECT count(*) FROM products GROUP BY category")], [3]*4)
        conn.execute("INSERT INTO users(name,email,password_hash) VALUES('A','a@test.local','test')")
        conn.execute("INSERT INTO reviews(user_id,product_id,rating,comment) VALUES(1,1,5,'ok')")
        with self.assertRaises(sqlite3.IntegrityError):
            conn.execute("INSERT INTO reviews(user_id,product_id,rating,comment) VALUES(1,1,6,'err')")
        conn.execute("DELETE FROM products WHERE id=1")
        self.assertFalse(conn.execute("SELECT * FROM reviews").fetchall())
        conn.close()


class Site(unittest.TestCase):
    def test_scenarios(self):
        from app import app
        with TemporaryDirectory() as tmp:
            app.config.update(TESTING=True, DATABASE=Path(tmp)/"test.db")
            client = app.test_client()
            runner = app.test_cli_runner()
            self.assertEqual(runner.invoke(args=["demo"]).exit_code, 0)

            import re
            photos = re.findall(r'/static/photos/[^"]+png', client.get('/catalog').get_data(as_text=True))
            self.assertEqual(len(set(photos)), 12)
            for photo in photos:
                self.assertTrue(Path(__file__).with_name("static").joinpath("photos", Path(photo).name).is_file())

            def post(path, **data):
                with client.session_transaction() as s:
                    data["csrf"] = s["csrf"]
                return client.post(path, data=data, follow_redirects=True)

            for path in ["/", "/catalog", "/login", "/register", "/reviews", "/product/2"]:
                self.assertEqual(client.get(path).status_code, 200)
            self.assertNotIn(b"Fender", client.get("/catalog?q=yamaha").data)
            self.assertEqual(client.post("/admin").status_code, 400)
            email = "demo@example.org"
            pw = "Test-pass123"
            post("/register", name="Test", email=email, password=pw, confirm=pw)
            self.assertEqual(client.get("/admin").status_code, 403)
            self.assertIn(b"&lt;b&gt;", post("/reviews", pid=2, rating=5, comment="<b>").data)
            post("/logout")
            self.assertEqual(runner.invoke(args=["promote", email]).exit_code, 0)
            post("/login", email=email, password=pw)
            fields = dict(category="Гітари", description="Demo", specs="Demo", price=100)
            self.assertIn(b"TestItem", post("/admin", name="TestItem", **fields).data)
            self.assertIn(b"Changed", post("/admin", id=13, name="Changed", **fields).data)
            self.assertNotIn(b"Changed", post("/admin", id=13, action="delete").data)

