def test_the_start_page_opens(client, shows):
    response = client.get("/")
    assert response.status_code == 200
    shows(response, "Recipe Book", "Add Recipe")


def test_add_and_list_recipe(client, shows):
    response = client.post(
        "/recipes",
        data={"name": "Pancakes", "ingredients": "Flour, Milk, Eggs", "prep_time": "15"},
        follow_redirects=True,
    )
    shows(response, "Pancakes", "Flour, Milk, Eggs", "15")


def test_validation_empty_name(client):
    response = client.post(
        "/recipes",
        data={"name": "", "ingredients": "Flour, Milk", "prep_time": "15"},
    )
    assert response.status_code == 400


def test_validation_invalid_prep_time(client):
    response = client.post(
        "/recipes",
        data={"name": "Soup", "ingredients": "Water, Salt", "prep_time": "0"},
    )
    assert response.status_code == 400

    response2 = client.post(
        "/recipes",
        data={"name": "Soup", "ingredients": "Water, Salt", "prep_time": "abc"},
    )
    assert response2.status_code == 400


def test_ingredient_search(client, shows, hides):
    client.post(
        "/recipes",
        data={"name": "Omelette", "ingredients": "Eggs, Butter, Cheese", "prep_time": "10"},
        follow_redirects=True,
    )
    client.post(
        "/recipes",
        data={"name": "Salad", "ingredients": "Lettuce, Tomato, Olive Oil", "prep_time": "5"},
        follow_redirects=True,
    )

    response = client.get("/?q=cheese")
    shows(response, "Omelette")
    hides(response, "Salad")


def test_ingredient_search_case_insensitive(client, shows):
    client.post(
        "/recipes",
        data={"name": "Pasta", "ingredients": "Tomato Sauce, Basil", "prep_time": "20"},
        follow_redirects=True,
    )
    response = client.get("/?q=TOMATO")
    shows(response, "Pasta")


def test_quick_recipes(client, shows, hides):
    client.post(
        "/recipes",
        data={"name": "Quick Snack", "ingredients": "Apple", "prep_time": "5"},
        follow_redirects=True,
    )
    client.post(
        "/recipes",
        data={"name": "Slow Roast", "ingredients": "Beef, Potatoes", "prep_time": "120"},
        follow_redirects=True,
    )

    response = client.get("/?filter=quick")
    shows(response, "Quick Snack")
    hides(response, "Slow Roast")


def test_quick_recipes_boundary(client, shows, hides):
    client.post(
        "/recipes",
        data={"name": "Exact Thirty", "ingredients": "Salt", "prep_time": "30"},
        follow_redirects=True,
    )
    client.post(
        "/recipes",
        data={"name": "Thirty One", "ingredients": "Salt", "prep_time": "31"},
        follow_redirects=True,
    )
    response = client.get("/?filter=quick")
    shows(response, "Exact Thirty")
    hides(response, "Thirty One")
