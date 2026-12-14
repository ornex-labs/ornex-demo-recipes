def test_the_start_page_opens(client):
    assert client.get("/").status_code == 200
