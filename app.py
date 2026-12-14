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
app.config["ICON"] = "🍲"
app.config["THEME"] = "sunset"
app.config["LANGUAGE"] = "en"
db.init_app(app)
forms.init_app(app)
show.init_app(app)


@app.get("/")
def index():
    q = request.args.get("q", "").strip()
    show_only_quick = request.args.get("filter") == "quick"
    
    if q:
        like_str = f"%{q}%"
        recipes = db.rows(
            "SELECT * FROM recipes WHERE ingredients LIKE ? ORDER BY id DESC",
            like_str,
        )
    else:
        recipes = db.rows("SELECT * FROM recipes ORDER BY id DESC")

    quick_recipes = [r for r in recipes if r["prep_time"] <= 30]
    
    if show_only_quick:
        display_recipes = quick_recipes
    else:
        display_recipes = recipes

    return render_template(
        "index.html", 
        recipes=display_recipes, 
        quick_recipes=quick_recipes, 
        q=q, 
        show_only_quick=show_only_quick
    )


@app.post("/recipes")
def add_recipe():
    try:
        name = forms.text("name", "Recipe name", required=True, longest=200)
        ingredients = forms.text("ingredients", "Ingredients", required=True, longest=500)
        prep_time = forms.whole("prep_time", "Preparation time (minutes)", least=1)
    except forms.Invalid as e:
        return str(e), 400

    db.run(
        "INSERT INTO recipes (name, ingredients, prep_time) VALUES (?, ?, ?)",
        name,
        ingredients,
        prep_time,
    )
    flash("Recipe added successfully.", "ok")
    return redirect(url_for("index"))
