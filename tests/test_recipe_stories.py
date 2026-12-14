def test_full_recipe_lifecycle(client, shows):
    # US-1: Add recipe
    response = client.post("/recipes", data={"name": "Pizza", "ingredients": "Dough, Cheese", "prep_time": "25"}, follow_redirects=True)
    shows(response, "Pizza", "Dough, Cheese", "25")

    # US-2: List all recipes
    response = client.get("/")
    shows(response, "Pizza")

    # US-5: Validation
    response = client.post("/recipes", data={"name": "", "ingredients": "Salt", "prep_time": "10"})
    assert response.status_code == 400
    
    response = client.post("/recipes", data={"name": "Bad Time", "ingredients": "Salt", "prep_time": "-5"})
    assert response.status_code == 400
