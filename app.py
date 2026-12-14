import os
import secrets
from flask import Flask, render_template, request, redirect, url_for, flash
import db
import forms
import show

app = Flask(__name__)
app.config["DATABASE"] = os.environ.get("DATABASE", "app.db")
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["NAME"] = "Recipe Book"
app.config["ICON"] = "🍳"
app.config["THEME"] = "forest"
app.config["LANGUAGE"] = "en"
db.init_app(app)
forms.init_app(app)
show.init_app(app)

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        try:
            name = forms.text("name", "Name", required=True)
            ingredients = forms.text("ingredients", "Ingredients", required=True)
            prep_time = forms.whole("prep_time", "Preparation Time (minutes)", least=1)
            db.run("INSERT INTO recipes (name, ingredients, prep_time) VALUES (?, ?, ?)", name, ingredients, prep_time)
            flash("Recipe added successfully!", "ok")
            return redirect(url_for("index"))
        except forms.Invalid as e:
            return str(e), 400

    query = request.args.get("q", "").strip()
    if query:
        recipes = db.rows("SELECT * FROM recipes WHERE ingredients LIKE ?", f"%{query}%")
    else:
        recipes = db.rows("SELECT * FROM recipes")

    quick_recipes = [r for r in recipes if r["prep_time"] <= 30]
    return render_template("index.html", recipes=recipes, quick_recipes=quick_recipes, q=query)
