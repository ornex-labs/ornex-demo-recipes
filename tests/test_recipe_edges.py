def test_ingredient_search_case_insensitive(client, shows, hides):
    client.post("/recipes", data={"name": "Pasta", "ingredients": "Tomato Sauce, Basil", "prep_time": "20"}, follow_redirects=True)
    response = client.get("/?q=TOMATO")
    shows(response, "Pasta")

def test_quick_recipes_boundary(client, shows, hides):
    client.post('/recipes', data={'name': 'Exact Thirty', 'ingredients': 'Salt', 'prep_time': '30'}, follow_redirects=True)
    client.post('/recipes', data={'name': 'Thirty One', 'ingredients': 'Salt', 'prep_time': '31'}, follow_redirects=True)
    response = client.get('/?filter=quick')
    shows(response, 'Exact Thirty')
    hides(response, 'Thirty One')
