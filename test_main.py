from fastapi.testclient import TestClient
from main import app 

client=TestClient(app) 

# Test Home api 
def test_home():
    response=client.get("/")
    # Status code check 
    assert response.status_code == 200 
    # Response data check 
    assert response.json() == {
        "message":"Hello Mohit"
    }

# Test add api 
def test_add():
    response=client.get("/add?a=5&b=6")
    assert response.status_code==200
    assert response.json() == {
        "result":11
    }

