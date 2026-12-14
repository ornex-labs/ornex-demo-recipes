import pytest
from app import app

def test_add_and_list_recipes(client, shows):
    client.post("/", data={"name": "Pasta", "ingredients": "flour, eggs", "prep_time": "20"}, follow_redirects=True)
    response = client.get("/")
    shows(response, "Pasta", "20 mins", "flour, eggs")

def test_search_recipes_case_insensitive(client, shows, hides):
    client.post("/", data={"name": "Salad", "ingredients": "Lettuce, Tomato", "prep_time": "10"}, follow_redirects=True)
    response = client.get("/?q=lettuce")
    shows(response, "Salad")
    response = client.get("/?q=TOMATO")
    shows(response, "Salad")
    response = client.get("/?q=nonexistent")
    hides(response, "Salad")

def test_quick_recipes_filtering(client, shows, hides):
    client.post("/", data={"name": "Quick", "ingredients": "salt", "prep_time": "30"}, follow_redirects=True)
    client.post("/", data={"name": "Slow", "ingredients": "salt", "prep_time": "45"}, follow_redirects=True)
    response = client.get("/")
    shows(response, "Quick", "Slow")
    page_text = response.get_data(as_text=True)
    quick_section = page_text.split("Quick Recipes (<= 30m)")[1]
    assert "Quick" in quick_section
    assert "Slow" not in quick_section

def test_validation_errors(client):
    # Empty name
    response = client.post("/", data={"name": "", "ingredients": "salt", "prep_time": "10"}, follow_redirects=True)
    assert response.status_code == 400
    # Non-positive time
    response = client.post("/", data={"name": "Bad Time", "ingredients": "salt", "prep_time": "0"}, follow_redirects=True)
    assert response.status_code == 400
